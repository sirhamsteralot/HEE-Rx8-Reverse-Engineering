#!/usr/bin/env python3
"""Self-test-aware RAM write tracking (SH-2E emulator, rule-7 measurement).

The idle-boot free-RAM measurement in
docs/investigations/60E15120_N3J1E/labeling/free_resources_report.md §3 counted
every RAM write during a 2M-cycle boot. The boot RAM self-test
(0xd518..0xd60c + march helper 0xd648..0xd673 + SP-switch helpers
0x4c70..0x4c83, reached via the app entry 0xd204 -> 0x9e68 chain) writes every
byte of 0xffff6000..0xffff7fff (save -> march -> restore, content-preserving)
and zero-fills 0xffff9300..0xffffdffb via DMAC0, so the plain write-tracker
reports 0xffff6000..0xffff7fff as "written at boot" even though the firmware
never allocates 0xffff7690..0xffff7fff.

This script re-runs the same boot but attributes every RAM write to the PC that
issued it and separates:

  * self-test writes  - pc inside the self-test ranges above
  * normal writes     - everything else (os_init, task init, idle operation)

and reports never-written runs under both classifications, plus the post-
self-test (normal) writes landing inside the claimed-free pool
0xffff7690..0xffff7fff.

Writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/free_resources_ram/emulator_write_tracking.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py [--cycles N] [--write]

Default: 2,000,000 cycles on the 60E15120_N3J1E profile (same boot the resource
report used), then the same on 60E0G500_N3ZHEC if that profile boots.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'utilities' / 'scripts' / 'emu'))
import emu  # noqa: E402

LOG = (ROOT / 'docs' / 'investigations' / '60E15120_N3J1E' / 'reviews'
       / 'free_resources_ram' / 'emulator_write_tracking.txt')

RAM_LO, RAM_HI = 0xFFFF6000, 0xFFFFE000
POOL_LO, POOL_HI = 0xFFFF7690, 0xFFFF7FFF
INDEXED_REACH_HI = 0xFFFF772C     # 0x34ac site: EA = 0xffff762c + 2*int8(cell)
# boot RAM self-test PC ranges: routine 0xd518..0xd60c + march helper
# 0xd648..0xd673 (contiguous block 0xd518..0xd673) and the SP-switch helpers
# 0x4c70..0x4c83 called from it (0xd54c / 0xd592).
SELFTEST_RANGES = [(0xD518, 0xD674), (0x4C70, 0x4C84)]

PROFILES = ['60E15120_N3J1E', '60E0G500_N3ZHEC']


def runs(mask: bytearray, lo: int, hi: int, minlen: int = 32, written: bool = False):
    """Maximal runs >= minlen in [lo, hi) from a per-byte mask; written=False
    returns never-written (mask==0) runs, written=True returns written runs."""
    out, start = [], None
    for a in range(lo, hi):
        hit = bool(mask[a - RAM_LO]) == written
        if hit:
            if start is None:
                start = a
        else:
            if start is not None and a - start >= minlen:
                out.append((start, a - 1))
            start = None
    if start is not None and hi - start >= minlen:
        out.append((start, hi - 1))
    return out


def fmt(runs_):
    return ', '.join(f'0x{a:08x}..0x{b:08x} ({b - a + 1} B)' for a, b in runs_) or 'none'


def measure(profile_name: str, cycles: int) -> dict:
    """Boot one profile and return the write-tracking results as a dict."""
    prof, bus, cpu = emu.build(
        str(ROOT / 'utilities' / 'scripts' / 'emu' / 'profiles' / f'{profile_name}.json'))
    n = RAM_HI - RAM_LO
    touched_all = bytearray(n)
    touched_normal = bytearray(n)
    touched_selftest = bytearray(n)
    pool_normal = []
    orig = {k: getattr(bus, k) for k in ('write8', 'write16', 'write32')}

    def make(orig_fn, size):
        def w(a, v):
            if RAM_LO <= a < RAM_HI and a + size <= RAM_HI:
                pc = bus.pc
                st = any(lo <= pc < hi for lo, hi in SELFTEST_RANGES)
                for i in range(size):
                    touched_all[a - RAM_LO + i] = 1
                    (touched_selftest if st else touched_normal)[a - RAM_LO + i] = 1
                if not st and POOL_LO <= a < POOL_HI:
                    pool_normal.append((a, size, pc))
            return orig_fn(a, v)
        return w

    for k, s in (('write8', 1), ('write16', 2), ('write32', 4)):
        setattr(bus, k, make(orig[k], s))

    stop = emu.run(prof, bus, cpu, cycles)
    dmac = next((p for _, _, p in bus.peripherals if type(p).__name__ == 'DMAC'), None)
    return {
        'profile': profile_name,
        'cycles': cycles,
        'stop': stop,
        'final_pc': cpu.pc,
        'touched_all': sum(touched_all),
        'touched_normal': sum(touched_normal),
        'touched_selftest': sum(touched_selftest),
        'never_written_all': runs(touched_all, RAM_LO, RAM_HI),
        'never_written_excl_selftest': runs(touched_normal, RAM_LO, RAM_HI),
        'selftest_written_low': runs(touched_selftest, RAM_LO, 0xFFFF8000,
                                     minlen=1, written=True),
        'selftest_written_volatile': runs(touched_selftest, 0xFFFF9300, RAM_HI,
                                          minlen=1, written=True),
        'normal_written': runs(touched_normal, RAM_LO, RAM_HI, minlen=1, written=True),
        'pool_normal_writes': pool_normal,
        'pool_normal_in_indexed_reach':
            [w for w in pool_normal if w[0] < INDEXED_REACH_HI],
        'dmac_transfers': list(dmac.transfers) if dmac is not None else [],
    }


def render(results: list[dict], cycles: int) -> str:
    lines: list[str] = []

    def emit(s: str = ''):
        lines.append(s)

    emit('# self-test-aware RAM write tracking log')
    emit('# produced by utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py')
    emit(f'# cycles per profile: {cycles}; self-test PC ranges: '
         + ', '.join(f'0x{lo:05x}..0x{hi - 1:05x}' for lo, hi in SELFTEST_RANGES))
    emit('# classification: a RAM write is "self-test" when the issuing pc is inside')
    emit('# those ranges; everything else (os_init, task init, idle loop, interrupts)')
    emit('# is "normal". Interrupts firing mid-self-test with an outside pc would be')
    emit('# misclassified as normal (none observed at boot).')
    emit('')
    for r in results:
        emit(f"== profile {r['profile']} ({r['cycles']} cycles) ==")
        emit(f"stop: {r['stop']}; final pc = 0x{r['final_pc']:08x}")
        emit(f"touched bytes: all={r['touched_all']} normal={r['touched_normal']} "
             f"self-test={r['touched_selftest']} of {RAM_HI - RAM_LO}")
        emit('')
        emit('-- never-written runs >= 32 B, ALL writes counted (original method)')
        emit('   ' + fmt(r['never_written_all']))
        emit('-- never-written runs >= 32 B, EXCLUDING boot self-test writes (new method)')
        emit('   ' + fmt(r['never_written_excl_selftest']))
        emit('   (interpretation: these runs are NOT free space - the task-stack region')
        emit('   0xffff6000..0xffff7407 and the DMAC-zeroed volatile region only appear')
        emit('   unwritten because the emulator scheduler does not fire autonomously;')
        emit('   see the review README for the region-by-region reading)')
        emit('-- self-test WRITTEN coverage, 0xffff6000..0xffff8000 (save/march/restore)')
        emit('   ' + fmt(r['selftest_written_low']))
        emit('-- self-test WRITTEN coverage, 0xffff9300..0xffffe000 (march #1 + DMAC0 zero-fill)')
        emit('   ' + fmt(r['selftest_written_volatile']))
        emit('-- normal (post-self-test) WRITTEN coverage, whole RAM')
        emit('   ' + fmt(r['normal_written']))
        emit(f"-- normal (post-self-test) writes inside pool 0xffff7690..0xffff7fff: "
             f"{len(r['pool_normal_writes'])}")
        for a, s, pc in r['pool_normal_writes'][:20]:
            emit(f'     0x{a:08x} size {s} from pc 0x{pc:08x}')
        emit(f"-- of those, inside the 0x34ac indexed-site static reach "
             f"(..0xffff772c): {len(r['pool_normal_in_indexed_reach'])}")
        if r['dmac_transfers']:
            emit(f"-- DMAC transfers (cycle, ch, sar, dar, count): {r['dmac_transfers']}")
            emit('   (emulator DMAC model copies count BYTES; hardware 32-bit mode with')
            emit('   CHCR 0x1f0128 copies count LONGWORDS - emulator fidelity gap, the')
            emit('   march #1 CPU writes cover the full volatile region in emulation anyway)')
        emit('')
    return '\n'.join(lines) + '\n'


def main() -> int:
    cycles = 2_000_000
    if '--cycles' in sys.argv:
        cycles = int(sys.argv[sys.argv.index('--cycles') + 1])
    results = []
    for name in PROFILES:
        try:
            results.append(measure(name, cycles))
        except Exception as e:  # unknown opcode / profile gap: record and continue
            results.append({'profile': name, 'cycles': cycles, 'error':
                            f'{type(e).__name__}: {e}'})
    text = render([r for r in results if 'error' not in r], cycles)
    for r in results:
        if 'error' in r:
            text += f"== profile {r['profile']}: NOT RUNnable: {r['error']}\n\n"
    print(text)
    if '--write' in sys.argv:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(text)
        print(f'wrote {LOG}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
