#!/usr/bin/env python3
"""Verify the SCI0 input-expander chain against the raw ROM bytes (rule-7 checks).

Re-reads every literal-pool word, instruction word and threshold constant cited by

  * docs/subsystem-logic/input_expander_report.md
  * data/labels/60E15120_N3J1E/input_expander_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/input_expander/rawbin_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_input_expander_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_input_expander_chain.py --write   # refresh the log

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the
low half of a RAM/peripheral address (0xa430 -> 0xffffa430).
"""

from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROM = (ROOT / 'submodules' / 'Mazda_RX8_PCM_ReverseEngineering' / 'Stock_ROMs'
       / '60E15120_N3J1E.bin')
LOG = (ROOT / 'docs' / 'investigations' / '60E15120_N3J1E' / 'reviews'
       / 'input_expander' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address, expected, description); kind: w16/w32/bytes/f32
CHECKS: list[tuple[str, int, object, str]] = [
    # --- 0x70ac sci0_gpio_expander_read pools ---------------------------------
    ('w32', 0x717C, 0x00003920, '0x70ac IRQ-mask raise pool 0x717c = 0x3920'),
    ('w16', 0x715E, 0x00B0, '0x70ac mask level pool 0x715e = 0xb0'),
    ('w16', 0x7160, 0xF002, '0x70ac SCR0 pool 0x7160 = 0xfffff002'),
    ('w16', 0x7162, 0x0080, '0x70ac SMR0 value pool 0x7162 = 0x80 (MP mode)'),
    ('w16', 0x7164, 0xF000, '0x70ac SMR0 pool 0x7164 = 0xfffff000'),
    ('w16', 0x7166, 0xF006, '0x70ac SDCR0 pool 0x7166 = 0xfffff006'),
    ('w16', 0x7168, 0xF001, '0x70ac BRR0 pool 0x7168 = 0xfffff001 (written 4)'),
    ('w16', 0x716A, 0x4000, '0x70ac PH14 mask pool 0x716a = 0x4000'),
    ('w32', 0x7180, 0x00008000, '0x70ac PH15 mask pool 0x7180 = 0x8000'),
    ('w32', 0x7170, 0x00004BBC, '0x70ac bit-RMW helper pool 0x7170 = 0x4bbc'),
    ('w16', 0x716C, 0xF72C, '0x70ac PHDR_W pool 0x716c = 0xfffff72c'),
    ('w16', 0x716E, 0x00FF, '0x70ac command byte pool 0x716e = 0xff'),
    ('w32', 0x7184, 0x00003934, '0x70ac IRQ-mask restore pool 0x7184 = 0x3934'),
    # --- 0x7188 sci0_configure_sync_and_exchange_command pools -----------------
    ('w16', 0x724C, 0x00B0, '0x7188 mask level pool 0x724c = 0xb0'),
    ('w32', 0x7264, 0x00003920, '0x7188 IRQ-mask raise pool 0x7264 = 0x3920'),
    ('w16', 0x724E, 0xF002, '0x7188 SCR0 pool 0x724e'),
    ('w16', 0x7250, 0x0080, '0x7188 SMR0 value pool 0x7250 = 0x80'),
    ('w16', 0x7252, 0xF000, '0x7188 SMR0 pool 0x7252'),
    ('w16', 0x7254, 0xF006, '0x7188 SDCR0 pool 0x7254'),
    ('w16', 0x7256, 0xF001, '0x7188 BRR0 pool 0x7256'),
    ('w16', 0x7258, 0x4000, '0x7188 PH14 set mask pool 0x7258 = 0x4000'),
    ('w16', 0x725A, 0xF72C, '0x7188 PHDR_W pool 0x725a = 0xfffff72c'),
    ('w32', 0x7268, 0x00004BBC, '0x7188 bit-RMW helper pool 0x7268 = 0x4bbc'),
    ('w32', 0x726C, 0x00008000, '0x7188 PH15 set mask pool 0x726c = 0x8000'),
    ('w32', 0x7270, 0xFFFF9F35, '0x7188 config byte B pool 0x7270 = 0xffff9f35'),
    ('w32', 0x7274, 0xFFFF9F34, '0x7188 config byte A pool 0x7274 = 0xffff9f34'),
    ('w32', 0x7278, 0x00003934, '0x7188 IRQ-mask restore pool 0x7278 = 0x3934'),
    ('w32', 0x727C, 0x00004C14, '0x7188 NOP-delay helper pool 0x727c = 0x4c14'),
    # --- 0x71ea sci0_exchange_byte_wait_rdrf pools ------------------------------
    ('w32', 0x727C, 0x00004C14, '0x71ea delay helper pool 0x727c = 0x4c14 (shared)'),
    ('w16', 0x725C, 0xF764, '0x71ea PGDR_W strobe pool 0x725c = 0xfffff764'),
    ('w32', 0x7268, 0x00004BBC, '0x71ea bit-RMW helper pool 0x7268 = 0x4bbc (shared)'),
    ('w16', 0x725E, 0xF004, '0x71ea SSR0 pool 0x725e = 0xfffff004'),
    ('w16', 0x7260, 0xF003, '0x71ea TDR0 pool 0x7260 = 0xfffff003'),
    ('w16', 0x7262, 0xF005, '0x71ea RDR0 pool 0x7262 = 0xfffff005'),
    ('w16', 0x7222, 0x2358, '0x71ea TEND wait loop instr at 0x7222 = tst r5,r3 (0x40)'),
    # --- 0x6744 vehicle_inputs_poll_pfdr_phdr pools -----------------------------
    ('w16', 0x684A, 0xF74E, '0x6744 PFDR_W pool 0x684a = 0xfffff74e'),
    ('w32', 0x6850, 0xFFFF9ED8, '0x6744 PFDR raw pool 0x6850 = 0xffff9ed8'),
    ('w32', 0x6854, 0xFFFF9EC8, '0x6744 PFDR latch pool 0x6854 = 0xffff9ec8'),
    ('w16', 0x684C, 0xF72C, '0x6744 PHDR_W pool 0x684c = 0xfffff72c'),
    ('w32', 0x6858, 0xFFFF9EDA, '0x6744 PHDR raw pool 0x6858 = 0xffff9eda'),
    ('w32', 0x685C, 0xFFFF9ECA, '0x6744 PHDR latch pool 0x685c = 0xffff9eca'),
    ('w32', 0x6860, 0x000070AC, '0x6744 expander-read call pool 0x6860 = 0x70ac'),
    ('w32', 0x6864, 0xFFFF9EDC, '0x6744 ch0 raw pool 0x6864 = 0xffff9edc'),
    ('w32', 0x6868, 0xFFFF9ECC, '0x6744 ch0 latch pool 0x6868 = 0xffff9ecc'),
    ('w32', 0x686C, 0xFFFF9EDD, '0x6744 ch1 raw pool 0x686c = 0xffff9edd'),
    ('w32', 0x6870, 0xFFFF9ECD, '0x6744 ch1 latch pool 0x6870 = 0xffff9ecd'),
    ('w32', 0x6874, 0xFFFF9EDE, '0x6744 ch2 raw pool 0x6874 = 0xffff9ede'),
    ('w32', 0x6878, 0xFFFF9ECE, '0x6744 ch2 latch pool 0x6878 = 0xffff9ece'),
    ('w32', 0x687C, 0xFFFF9ED4, '0x6744 scratch dword A pool 0x687c = 0xffff9ed4'),
    ('w32', 0x6880, 0xFFFF9ED0, '0x6744 scratch dword B pool 0x6880 = 0xffff9ed0'),
    # --- task records (callers of the pollers) ----------------------------------
    ('w32', 0x4AA0, 0x04000400, 'task[17] record word0 at ROM 0x4aa0 = 0x04000400'),
    ('w32', 0x4AA4, 0xFFFF7490, 'task[17] record word1 at ROM 0x4aa4 = 0xffff7490 (stack)'),
    ('w32', 0x4AA8, 0x000060C8, 'task[17] record entry at ROM 0x4aa8 = 0x60c8 (ref_getSensorStuff__)'),
    ('w32', 0x4A10, 0x04000200, 'task[8] record word0 at ROM 0x4a10 = 0x04000200'),
    ('w32', 0x4A18, 0x0000648E, 'task[8] record entry at ROM 0x4a18 = 0x648e (task8_entry)'),
    # --- 0x2bafc oil_pressure_light_debounce_update ------------------------------
    ('w32', 0x2BB68, 0x000070AC, '0x2bafc calls 0x70ac(1) directly, pool 0x2bb68 = 0x70ac'),
    ('w16', 0x2BB12, 0xC880, '0x2bafc tst 0x80 at 0x2bb12 (ch1 bit7, oil pressure switch)'),
    ('w32', 0x2BB60, 0xFFFFBC0E, '0x2bafc rise-counter pool 0x2bb60 = 0xffffbc0e'),
    ('w32', 0x2BB64, 0xFFFFBC10, '0x2bafc fall-counter pool 0x2bb64 = 0xffffbc10'),
    ('w32', 0x2BB6C, 0x000775B8, '0x2bafc threshold pool 0x2bb6c = ROM 0x775b8'),
    ('w16', 0x775B8, 0x0010, 'oil-light debounce threshold word ROM 0x775b8 = 16'),
    ('w16', 0x2BB5E, 0xBC0C, '0x2bafc flag store pool 0x2bb5e = 0xffffbc0c'),
    ('w32', 0x2BB70, 0x00002460, '0x2bafc saturating-add pool 0x2bb70 = 0x2460'),
    # --- 0x2ba88 expander_ch1_bit5_debounce_update -------------------------------
    ('w32', 0x2BAF0, 0x000070AC, '0x2ba88 calls 0x70ac(1), pool 0x2baf0 = 0x70ac'),
    ('w16', 0x2BA9E, 0xC820, '0x2ba88 tst 0x20 at 0x2ba9e (ch1 bit5)'),
    ('w32', 0x2BAE8, 0xFFFFBC06, '0x2ba88 counter pool 0x2bae8 = 0xffffbc06'),
    ('w32', 0x2BAEC, 0xFFFFBC08, '0x2ba88 counter pool 0x2baec = 0xffffbc08'),
    ('w32', 0x2BAF4, 0x000775B4, '0x2ba88 threshold pool 0x2baf4 = ROM 0x775b4'),
    ('w16', 0x775B4, 0x0010, 'ch1-bit5 debounce threshold word ROM 0x775b4 = 16'),
    ('w16', 0x2BAE6, 0xBC04, '0x2ba88 flag store pool 0x2bae6 = 0xffffbc04'),
    # --- 0x2bb7c oil_pressure_gauge_debounce_update ------------------------------
    ('w32', 0x2BC08, 0x000070AC, '0x2bb7c calls 0x70ac(2), pool 0x2bc08 = 0x70ac'),
    ('w16', 0x2BB90, 0x20D8, '0x2bb7c tst r13(1),r0 at 0x2bb90 (ch2 bit0)'),
    ('w16', 0x2BC04, 0xBC14, '0x2bb7c flag pool 0x2bc04 = 0xffffbc14'),
    ('w32', 0x2BC0C, 0xFFFFBC18, '0x2bb7c counter pool 0x2bc0c = 0xffffbc18'),
    ('w32', 0x2BC10, 0xFFFFBC16, '0x2bb7c counter pool 0x2bc10 = 0xffffbc16'),
    ('w16', 0x2BC06, 0xA428, '0x2bb7c engine_running gate pool 0x2bc06 = 0xffffa428'),
    ('w32', 0x2BC14, 0x00007BC78, '0x2bb7c threshold pool 0x2bc14 = ROM 0x7bc78'),
    ('w32', 0x2BC18, 0x00007BC7A, '0x2bb7c threshold pool 0x2bc18 = ROM 0x7bc7a'),
    ('w16', 0x7BC78, 0x0271, 'gauge threshold word ROM 0x7bc78 = 625'),
    ('w16', 0x7BC7A, 0x0002, 'gauge threshold word ROM 0x7bc7a = 2'),
    # --- 0x28c52 oil_pressure_gauge_can_status_update ----------------------------
    ('w32', 0x28CAC, 0xFFFFBAB0, '0x28c52 CAN status byte pool 0x28cac = 0xffffbab0'),
    ('w16', 0x28C8E, 0xBC14, '0x28c52 reads 0xffffbc14, pool 0x28c8e = 0xbc14'),
    ('w16', 0x28C90, 0xB6C8, '0x28c52 reads 0xffffb6c8, pool 0x28c90 = 0xb6c8'),
    ('w32', 0x28C9C, 0xFFFFBAA4, '0x28be4 CAN 0x420 frame buffer pool 0x28c9c = 0xffffbaa4'),
    ('w32', 0x28CB8, 0x000099B0, '0x28be4 TX queue pool 0x28cb8 = 0x99b0'),
    # --- latch consumers ----------------------------------------------------------
    ('w32', 0x2F88C, 0xFFFF9ECD, '0x2f868 get_ac_switch_status reads ch1 latch, pool 0x2f88c'),
    ('w16', 0x2F870, 0xC804, '0x2f868 tst 0x4 at 0x2f870 (ch1 bit2, A/C switch)'),
    ('w16', 0x2F888, 0xBDB8, '0x2f868 output pool 0x2f888 = 0xffffbdb8'),
    ('w32', 0x24C60, 0xFFFF9ECD, '0x24b64 reads ch1 latch, pool 0x24c60'),
    ('w16', 0x24C4A, 0xB53B, '0x24b64 output pool 0x24c4a = 0xffffb53b'),
    ('w32', 0x172A0, 0xFFFF9ECD, '0x1722e reads ch1 latch, pool 0x172a0'),
    ('w16', 0x17268, 0xC802, '0x1722e tst 0x2 at 0x17268 (ch1 bit1)'),
    ('w32', 0x31338, 0xFFFF9ECD, '0x312f8 reads ch1 latch, pool 0x31338'),
    ('w16', 0x31300, 0xC808, '0x312f8 tst 0x8 at 0x31300 (ch1 bit3)'),
    ('w32', 0x31334, 0xFFFFBF3D, '0x312f8 output pool 0x31334 = 0xffffbf3d'),
    ('w32', 0x320B8, 0xFFFF9ECD, '0x32094 reads ch1 latch, pool 0x320b8'),
    ('w16', 0x3209C, 0xC840, '0x32094 tst 0x40 at 0x3209c (ch1 bit6)'),
    ('w16', 0x320B4, 0xBF9C, '0x32094 output pool 0x320b4 = 0xffffbf9c'),
    ('w32', 0x3D8DC, 0xFFFF9ECE, '0x3d7be reads ch2 latch, pool 0x3d8dc'),
    ('w16', 0x3D7C6, 0xC804, '0x3d7be tst 0x4 at 0x3d7c6 (ch2 bit2)'),
    ('w16', 0x3D8B8, 0xC637, '0x3d7be output pool 0x3d8b8 = 0xffffc637'),
    # --- helpers ------------------------------------------------------------------
    ('w32', 0x2474, 0x0000FFFF, '0x2460 saturating-add bound pool 0x2474 = 0x0000ffff'),
    ('bytes', 0x4BBC, '6341666d2668', '0x4bbc body prefix: mov.w @r4,r3; extu.w r6,r6; tst r6,r6'),
]


def main():
    data = ROM.read_bytes()
    assert len(data) == 0x80000, hex(len(data))
    sha = hashlib.sha256(data).hexdigest()
    assert sha == ROM_SHA256, sha

    lines = [f'rawbin reverify — input expander chain — {ROM.name}',
             f'sha256 {sha}  size {len(data)}',
             f'checks {len(CHECKS)}', '']
    fails = 0
    for kind, addr, exp, desc in CHECKS:
        if kind == 'w16':
            got = struct.unpack('>H', data[addr:addr + 2])[0]
        elif kind == 'w32':
            got = struct.unpack('>I', data[addr:addr + 4])[0]
        elif kind == 'f32':
            got = struct.unpack('>f', data[addr:addr + 4])[0]
        else:
            got = data[addr:addr + len(exp) // 2].hex()
        ok = (abs(got - exp) <= max(abs(exp) * 1e-6, 1e-9) if kind == 'f32' else got == exp)
        if not ok:
            fails += 1
        lines.append(f'{"OK " if ok else "FAIL"} 0x{addr:06x} {kind} '
                     f'got {got if kind != "bytes" else "0x" + got} '
                     f'want {exp if kind != "bytes" else "0x" + exp} — {desc}')
    lines.append('')
    lines.append(f'result: {len(CHECKS) - fails}/{len(CHECKS)} checks pass')
    text = '\n'.join(lines) + '\n'
    if '--write' in sys.argv:
        LOG.write_text(text, encoding='utf-8')
        print(text, end='')
    else:
        print(text, end='')
        if fails:
            sys.exit(1)


if __name__ == '__main__':
    main()
