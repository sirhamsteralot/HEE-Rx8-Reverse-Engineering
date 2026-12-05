#!/usr/bin/env python3
"""Verify the A/C compressor clutch chain against the raw ROM bytes (rule-7 checks).

Re-reads every literal-pool word, instruction word, ROM threshold/float and
peripheral symbol cited by

  * docs/subsystem-logic/ac_compressor_clutch_report.md
  * data/labels/60E15120_N3J1E/ac_compressor_clutch_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/ac_compressor_clutch/rawbin_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_ac_compressor_clutch_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_ac_compressor_clutch_chain.py --write   # refresh the log

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the
sign-extended low half of a RAM address (0xbd68 -> 0xffffbd68).
"""

from __future__ import annotations

import csv
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROM = (ROOT / 'submodules' / 'Mazda_RX8_PCM_ReverseEngineering' / 'Stock_ROMs'
       / '60E15120_N3J1E.bin')
SYMBOLS = ROOT / 'reverse-engineered' / 'decompiled' / '60E15120_N3J1E' / 'symbols.tsv'
LOG = (ROOT / 'docs' / 'investigations' / '60E15120_N3J1E' / 'reviews'
       / 'ac_compressor_clutch' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address-or-symbol, expected, description); kind f32v compares the float value
CHECKS: list[tuple[str, object, object, str]] = [

    # --- 0x2f122 ac_compressor_control_main: task body + call sites --------
    ('w16', 0x2F128, 0x430B, '0x2f122 jsr @r3 (SR mask) at 0x2f128'),
    ('w16', 0x2F12A, 0xE410, '0x2f122 mov #0x10,r4 (interrupt mask) at 0x2f12a'),
    ('w32', 0x2F164, 0x00003920, '0x2f122 SR-mask helper pool 0x2f164 = 0x3920'),
    ('w32', 0x2F168, 0x0002EB1C, '0x2f122 callee pool 0x2f168 = 0x2eb1c (wot cut)'),
    ('w32', 0x2F16C, 0x0002EBDA, '0x2f122 callee pool 0x2f16c = 0x2ebda (load cut)'),
    ('w32', 0x2F170, 0x0002F04C, '0x2f122 callee pool 0x2f170 = 0x2f04c (overheat toggle)'),
    ('w32', 0x2F174, 0x0002F0C6, '0x2f122 callee pool 0x2f174 = 0x2f0c6 (pressure window)'),
    ('w32', 0x2F178, 0x0002E9A4, '0x2f122 callee pool 0x2f178 = 0x2e9a4 (on gate)'),
    ('w32', 0x2F17C, 0x0002E89C, '0x2f122 callee pool 0x2f17c = 0x2e89c (drive decision)'),
    ('w32', 0x2F180, 0x0002E840, '0x2f122 callee pool 0x2f180 = 0x2e840 (PJ7 diag drive)'),
    ('w32', 0x2F184, 0x00003934, '0x2f122 tail-jmp pool 0x2f184 = 0x3934 (SR restore)'),
    ('w32', 0x11A00, 0x0002F122, '0x117ac callee pool 0x11a00 = 0x2f122'),
    ('w16', 0x11820, 0xD277, '0x117ac mov.l @(0x11a00,pc),r2 at 0x11820'),
    ('w16', 0x11822, 0x420B, '0x117ac jsr @r2 at 0x11822 calls 0x2f122'),

    # --- 0x2e89c ref_calculateACClutchOn__: pools + thresholds -------------
    ('w16', 0x2E968, 0xB548, '0x2e89c rpm pool 0x2e968 = 0xb548 (-> 0xffffb548)'),
    ('w16', 0x2E96A, 0xBD68, '0x2e89c drive-cell pool 0x2e96a = 0xbd68'),
    ('w16', 0x2E96C, 0xBD69, '0x2e89c on-flag pool 0x2e96c = 0xbd69'),
    ('w32', 0x2E970, 0x000774C0, '0x2e89c float pool 0x2e970 = 0x774c0'),
    ('w32', 0x2E974, 0xC3480000, '0x2e89c float pool 0x2e974 = 0xc3480000 (-200.0; inner 400.0 = 600-200)'),
    ('w32', 0x2E978, 0x000774C4, '0x2e89c float pool 0x2e978 = 0x774c4'),
    ('w32', 0x2E97C, 0x000774C8, '0x2e89c float pool 0x2e97c = 0x774c8'),
    ('w32', 0x2E980, 0xFFFFBD94, '0x2e89c bd94 pool 0x2e980 = 0xffffbd94'),
    ('w32', 0x2E984, 0xFFFFBD95, '0x2e89c bd95 pool 0x2e984 = 0xffffbd95'),
    ('w32', 0x2E988, 0xFFFFBD84, '0x2e89c bd84 pool 0x2e988 = 0xffffbd84'),
    ('w32', 0x2E98C, 0xFFFFBD86, '0x2e89c bd86 pool 0x2e98c = 0xffffbd86'),
    ('w32', 0x2E990, 0x000774AA, '0x2e89c bd86 threshold pool 0x2e990 = 0x774aa'),
    ('w32', 0x2E994, 0xFFFFBD72, '0x2e89c bd72 pool 0x2e994 = 0xffffbd72'),
    ('w32', 0x2E998, 0xFFFFBD73, '0x2e89c bd73 pool 0x2e998 = 0xffffbd73'),
    ('w32', 0x2E99C, 0x00002460, '0x2e89c saturating-add pool 0x2e99c = 0x2460'),
    ('w32', 0x2E9A0, 0x000774A8, '0x2e89c bd84 threshold pool 0x2e9a0 = 0x774a8'),
    ('w16', 0x2E8C2, 0xF645, '0x2e89c fcmp/gt fr4,fr6 (rpm vs 600.0) at 0x2e8c2'),
    ('w16', 0x2E8D8, 0xF345, '0x2e89c fcmp/gt fr4,fr3 (rpm vs 7800.0) at 0x2e8d8'),
    ('w16', 0x2E900, 0x3022, '0x2e89c cmp/hs r2,r0 (bd86 >= 0x5) at 0x2e900'),
    ('w16', 0x2E94A, 0x3122, '0x2e89c cmp/hs r2,r1 (bd84 >= 0xe) at 0x2e94a'),
    ('w16', 0x2E934, 0x25E0, '0x2e89c mov.b r14,@r5 (drive = 0) at 0x2e934'),
    ('w16', 0x2E950, 0x2540, '0x2e89c mov.b r4,@r5 (drive = 1) at 0x2e950'),
    ('f32v', 0x774C0, 600.0, 'rpm min threshold ROM 0x774c0 = 600.0'),
    ('f32v', 0x774C4, 7800.0, 'rpm max threshold ROM 0x774c4 = 7800.0'),
    ('f32v', 0x774C8, 500.0, 'rpm inner offset ROM 0x774c8 = 500.0 (7300.0 = 7800-500)'),
    ('w16', 0x774A8, 0x000E, 'on-delay threshold ROM 0x774a8 = 0xe'),
    ('w16', 0x774AA, 0x0005, 'off-delay threshold ROM 0x774aa = 0x5'),

    # --- 0x2e9a4 ac_clutch_on_gate pools -----------------------------------
    ('w16', 0x2EA30, 0xA42C, '0x2e9a4 injectors-off pool 0x2ea30 = 0xa42c'),
    ('w16', 0x2EA32, 0xB548, '0x2e9a4 rpm pool 0x2ea32 = 0xb548'),
    ('w16', 0x2EA34, 0xA98C, '0x2e9a4 coolant pool 0x2ea34 = 0xa98c'),
    ('w32', 0x2EA38, 0xC3480000, '0x2e9a4 float pool 0x2ea38 = -200.0 (inner 400.0 = 600-200)'),
    ('w32', 0x2EA3C, 0x000774C0, '0x2e9a4 float pool 0x2ea3c = 0x774c0 (600.0)'),
    ('w32', 0x2EA40, 0x000774C8, '0x2e9a4 float pool 0x2ea40 = 0x774c8 (500.0)'),
    ('w32', 0x2EA44, 0x000774C4, '0x2e9a4 float pool 0x2ea44 = 0x774c4 (7800.0)'),
    ('w32', 0x2EA48, 0x000774D0, '0x2e9a4 float pool 0x2ea48 = 0x774d0 (2.5)'),
    ('w32', 0x2EA4C, 0x000774CC, '0x2e9a4 float pool 0x2ea4c = 0x774cc (118.0)'),
    ('w32', 0x2EA50, 0x0006A95C, '0x2e9a4 tbl descriptor pool 0x2ea50 = 0x6a95c (engine on time)'),
    ('w32', 0x2EA54, 0x000020C4, '0x2e9a4 lookup helper pool 0x2ea54 = 0x20c4'),
    ('w32', 0x2EA58, 0xFFFFBD88, '0x2e9a4 engine-on-time cell pool 0x2ea58 = 0xffffbd88'),
    ('w32', 0x2EA5C, 0xFFFFBD96, '0x2e9a4 bd96 pool 0x2ea5c = 0xffffbd96'),
    ('w32', 0x2EA60, 0xFFFFBD97, '0x2e9a4 bd97 pool 0x2ea60 = 0xffffbd97'),
    ('w32', 0x2EA64, 0xFFFFBD98, '0x2e9a4 bd98 pool 0x2ea64 = 0xffffbd98'),
    ('w16', 0x2EB58, 0xBD69, '0x2e9a4 ac_clutch_on pool 0x2eb58 = 0xbd69'),
    ('w16', 0x2EB5A, 0xBF3C, '0x2e9a4 engine-running pool 0x2eb5a = 0xbf3c'),
    ('w16', 0x2EB5C, 0xA424, '0x2e9a4 timer pool 0x2eb5c = 0xa424'),
    ('w16', 0x2EB5E, 0xC5E6, '0x2e9a4 flag pool 0x2eb5e = 0xc5e6'),
    ('w32', 0x2EB80, 0xFFFFBD76, '0x2e9a4 bd76 pool 0x2eb80 = 0xffffbd76 (loaded at 0x2eae0)'),
    ('f32v', 0x774CC, 118.0, 'coolant max ROM 0x774cc = 118.0'),
    ('f32v', 0x774D0, 2.5, 'coolant inner offset ROM 0x774d0 = 2.5 (115.5 = 118-2.5)'),

    # --- 0x2eb1c ac_wot_cut_calc pools --------------------------------------
    ('w16', 0x2EB60, 0xAD44, '0x2eb1c TP pool 0x2eb60 = 0xad44'),
    ('w32', 0x2EB78, 0xFFFFBD72, '0x2eb1c bd72 pool 0x2eb78 = 0xffffbd72'),
    ('w32', 0x2EB88, 0xFFFFBD6C, '0x2eb1c counter pool 0x2eb88 = 0xffffbd6c'),
    ('w32', 0x2EB8C, 0x000774AC, '0x2eb1c counter threshold pool 0x2eb8c = 0x774ac'),
    ('w32', 0x2EB90, 0x000774D4, '0x2eb1c TP threshold pool 0x2eb90 = 0x774d4'),
    ('w32', 0x2EB94, 0xFFFFBD78, '0x2eb1c prev-TP pool 0x2eb94 = 0xffffbd78'),
    ('w32', 0x2EB84, 0x00002478, '0x2eb1c u8-add helper pool 0x2eb84 = 0x2478'),
    ('w16', 0x2EC94, 0xBDB8, '0x2eb1c A/C switch pool 0x2ec94 = 0xbdb8'),
    ('w32', 0x2ECAC, 0x000774D8, '0x2eb1c TP threshold pool 0x2ecac = 0x774d8'),
    ('w32', 0x2ECB0, 0x000774AE, '0x2eb1c counter threshold pool 0x2ecb0 = 0x774ae'),
    ('f32v', 0x774D4, 60.060001373291016, 'WOT threshold ROM 0x774d4 = 60.06'),
    ('f32v', 0x774D8, 45.04499816894531, 'part-throttle threshold ROM 0x774d8 = 45.045'),
    ('w16', 0x774AC, 0x009C, 'counter threshold ROM 0x774ac = 0x9c'),
    ('w16', 0x774AE, 0x005E, 'counter threshold ROM 0x774ae = 0x5e'),

    # --- 0x2ebda ac_part_load_cut_calc pools --------------------------------
    ('w32', 0x2ECBC, 0x0006A934, '0x2ebda tbl descriptor pool 0x2ecbc = 0x6a934'),
    ('w32', 0x2ECC4, 0xFFFFBD7C, '0x2ebda bd7c pool 0x2ecc4 = 0xffffbd7c'),
    ('w32', 0x2ECC8, 0x0006A948, '0x2ebda tbl descriptor pool 0x2ecc8 = 0x6a948'),
    ('w32', 0x2ECCC, 0xFFFFBD80, '0x2ebda bd80 pool 0x2eccc = 0xffffbd80'),
    ('w16', 0x2EC90, 0xA03A, '0x2ebda input pool 0x2ec90 = 0xa03a (start of input block)'),
    ('w16', 0x2EC9A, 0xAD44, '0x2ebda TP pool 0x2ec9a = 0xad44'),
    ('w16', 0x2EC9C, 0xA7AC, '0x2ebda target-torque pool 0x2ec9c = 0xa7ac'),
    ('w16', 0x2ECA0, 0xB534, '0x2ebda AT flag pool 0x2eca0 = 0xb534'),

    # --- 0x2f04c ac_overheat_toggle pools -----------------------------------
    ('w16', 0x2F0F0, 0xA98C, '0x2f04c coolant pool 0x2f0f0 = 0xa98c'),
    ('w32', 0x2F0F8, 0xFFFFBD93, '0x2f04c bd93 pool 0x2f0f8 = 0xffffbd93'),
    ('w32', 0x2F0FC, 0x00077500, '0x2f04c float pool 0x2f0fc = 0x77500'),
    ('w32', 0x2F100, 0x00077504, '0x2f04c float pool 0x2f100 = 0x77504'),
    ('w32', 0x2F104, 0xFFFFBD8A, '0x2f04c counter pool 0x2f104 = 0xffffbd8a'),
    ('w32', 0x2F108, 0xFFFFBD76, '0x2f04c bd76 pool 0x2f108 = 0xffffbd76'),
    ('w32', 0x2F10C, 0x000774BE, '0x2f04c reload pool 0x2f10c = 0x774be'),
    ('f32v', 0x77500, 110.0, 'overheat threshold ROM 0x77500 = 110.0'),
    ('f32v', 0x77504, 2.5, 'overheat hysteresis offset ROM 0x77504 = 2.5 (107.5 = 110-2.5)'),
    ('w16', 0x774BE, 0x0138, 'toggle reload ROM 0x774be = 0x138'),

    # --- 0x2f0c6 ac_pressure_window pools -----------------------------------
    ('w16', 0x2F0F2, 0xC6AC, '0x2f0c6 sensor pool 0x2f0f2 = 0xc6ac'),
    ('w16', 0x2F0F4, 0xBD6A, '0x2f0c6 bd6a pool 0x2f0f4 = 0xbd6a'),
    ('w32', 0x2F114, 0x00077508, '0x2f0c6 float pool 0x2f114 = 0x77508'),
    ('w32', 0x2F118, 0x0007750C, '0x2f0c6 float pool 0x2f118 = 0x7750c'),
    ('w16', 0x2F0D2, 0xF455, '0x2f0c6 fcmp/gt fr5,fr4 (c6ac vs 1.94) at 0x2f0d2'),
    ('w16', 0x2F0E2, 0xF465, '0x2f0c6 fcmp/gt fr6,fr4 (c6ac vs 2.085) at 0x2f0e2'),
    ('f32v', 0x77508, 1.940000057220459, 'window low ROM 0x77508 = 1.94'),
    ('f32v', 0x7750C, 0.14499999582767487, 'window width ROM 0x7750c = 0.145 (2.085 = 1.94+0.145)'),

    # --- 0x2f868 get_ac_switch_status ---------------------------------------
    ('w16', 0x2F888, 0xBDB8, '0x2f868 output pool 0x2f888 = 0xbdb8'),
    ('w32', 0x2F88C, 0xFFFF9ECD, '0x2f868 expander latch pool 0x2f88c = 0xffff9ecd'),

    # --- 0x2e800 / 0x2e840 PJ7 output writers + thunk -----------------------
    ('w16', 0x2E882, 0x00E0, '0x2e800 SR-mask pool 0x2e882 = 0xe0'),
    ('w16', 0x2E884, 0xBD68, '0x2e800/0x2e840 cell pool 0x2e884 = 0xbd68'),
    ('w16', 0x2E886, 0xF76C, '0x2e800 PJDR pool 0x2e886 = 0xf76c (-> 0xfffff76c)'),
    ('w16', 0x2E888, 0x0080, '0x2e800 PJ7 mask pool 0x2e888 = 0x0080'),
    ('w32', 0x2E88C, 0x00002054, '0x2e800 setSR_PARAM pool 0x2e88c = 0x2054'),
    ('w32', 0x2E890, 0x00004BBC, '0x2e800 bit-helper pool 0x2e890 = 0x4bbc'),
    ('w32', 0x2E894, 0x00002064, '0x2e800 SR-restore pool 0x2e894 = 0x2064'),
    ('w16', 0x2E812, 0x8801, '0x2e800 cmp/eq 0x1,r0 at 0x2e812'),
    ('w32', 0x2E898, 0x0005C56C, '0x2e840 diag-gate pool 0x2e898 = 0x5c56c'),
    ('w16', 0x2E85A, 0x8801, '0x2e840 cmp/eq 0x1,r0 at 0x2e85a'),
    ('w16', 0x2F11C, 0xD310, '0x2f11c thunk mov.l @(0x2f160,pc),r3 at 0x2f11c'),
    ('w16', 0x2F11E, 0x432B, '0x2f11c thunk jmp @r3 at 0x2f11e'),
    ('w32', 0x2F160, 0x0002E800, '0x2f11c thunk target pool 0x2f160 = 0x2e800'),
    ('w32', 0x11300, 0x0002F11C, 'start-up fan-out 0x1102a callee pool 0x11300 = 0x2f11c'),
    ('w16', 0x11128, 0xD375, '0x1102a mov.l @(0x11300,pc),r3 at 0x11128'),

    # --- peripheral symbols --------------------------------------------------
    ('sym', 'fffff76c', 'PJDR_W', 'symbols.tsv 0xfffff76c = PJDR_W'),
]


def read_rom() -> bytes:
    data = ROM.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    assert digest == ROM_SHA256, f'ROM hash changed: {digest}'
    return data


def read_symbols() -> dict[str, str]:
    with SYMBOLS.open(encoding='utf-8', errors='replace', newline='') as fh:
        return {r['address']: r['name'] for r in csv.DictReader(fh, delimiter='\t')}


def run() -> tuple[list[str], int, int]:
    rom = read_rom()
    symbols = read_symbols()
    lines: list[str] = []
    passed = 0
    for kind, target, expected, desc in CHECKS:
        if kind == 'w16':
            got: object = struct.unpack_from('>H', rom, target)[0]
        elif kind in ('w32', 'f32'):
            got = struct.unpack_from('>I', rom, target)[0]
        elif kind == 'f32v':
            got = struct.unpack_from('>f', rom, target)[0]
        elif kind == 'byte':
            got = rom[target]
        elif kind == 'sym':
            got = symbols.get(target)
        else:  # pragma: no cover - table typo guard
            raise AssertionError(f'unknown check kind {kind}')
        ok = got == expected
        passed += ok
        if kind == 'f32v':
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (want {expected!r}, got {got!r})')
        elif kind == 'sym':
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (got {got!r})')
        else:
            want = f'{expected:#06x}' if kind in ('w16', 'byte') else f'{expected:#010x}'
            have = f'{got:#06x}' if kind in ('w16', 'byte') else f'{got:#010x}'
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (want {want}, got {have})')
    return lines, passed, len(CHECKS)


def render(lines: list[str], passed: int, total: int) -> str:
    header = (f'ROM SHA-256: {ROM_SHA256} size {len(read_rom())}\n')
    return header + '\n'.join(lines) + f'\n{passed}/{total} checks pass\n'


def main(argv: list[str]) -> int:
    lines, passed, total = run()
    text = render(lines, passed, total)
    if '--write' in argv:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(text, encoding='utf-8', newline='\r\n')
        print(f'wrote {LOG.relative_to(ROOT)} ({passed}/{total})')
    else:
        for line in lines:
            if line.startswith('FAIL'):
                print(line)
        print(f'{passed}/{total} checks pass')
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
