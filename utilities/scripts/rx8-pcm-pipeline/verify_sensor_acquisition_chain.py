#!/usr/bin/env python3
"""Verify the sensor-acquisition / ADC front-end chain against the raw ROM bytes (rule-7 checks).

Re-reads every literal-pool word, instruction immediate and peripheral symbol cited by

  * docs/subsystem-logic/sensor_acquisition_report.md
  * data/labels/60E15120_N3J1E/sensor_acquisition_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/sensor_acquisition/rawbin_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_sensor_acquisition_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_sensor_acquisition_chain.py --write   # refresh the log

Check kinds: ``w16``/``w32``/``byte`` read one location; ``sym`` resolves a symbols.tsv
row; ``fnw16`` requires the word to occur inside the body of the named function (range
from ``function_index.tsv``), which is how the group-start immediate values are pinned.

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the low half
of a RAM/peripheral address (0xf818 -> 0xfffff818, 0x9ee4 -> 0xffff9ee4).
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
INDEX = ROOT / 'reverse-engineered' / 'decompiled' / '60E15120_N3J1E' / 'function_index.tsv'
LOG = (ROOT / 'docs' / 'investigations' / '60E15120_N3J1E' / 'reviews'
       / 'sensor_acquisition' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address-or-symbol-or-function, expected, description)
CHECKS: list[tuple[str, object, int | str, str]] = [
    # --- A/D converter block: register map and the one-shot sweep 0x6884 -----------------
    ('sym', 'fffff800', 'ADDR0H_B', 'symbols.tsv ADDR0H_B = 0xfffff800 (result base)'),
    ('sym', 'fffff818', 'ADCSR0_B', 'symbols.tsv ADCSR0_B = 0xfffff818'),
    ('sym', 'fffff819', 'ADCR0_B', 'symbols.tsv ADCR0_B = 0xfffff819'),
    ('sym', 'fffff838', 'ADCSR1_B', 'symbols.tsv ADCSR1_B = 0xfffff838'),
    ('sym', 'fffff839', 'ADCR1_B', 'symbols.tsv ADCR1_B = 0xfffff839'),
    ('sym', 'fffff858', 'ADCSR2_B', 'symbols.tsv ADCSR2_B = 0xfffff858'),
    ('sym', 'fffff859', 'ADCR2_B', 'symbols.tsv ADCR2_B = 0xfffff859'),
    ('sym', 'fffff840', 'ADDR24H_B', 'symbols.tsv ADDR24H_B = 0xfffff840 (bank2 first result)'),
    ('fnw16', 0x6884, 0xE733, '0x6884 mov #0x33,r7 -> ADCSR0 = 0x33 (bank0 full 12-channel scan)'),
    ('fnw16', 0x6884, 0xE22B, '0x6884 mov #0x2b,r7 -> ADCSR2 = 0x2b (bank2 full 8-channel scan)'),
    ('fnw16', 0x6884, 0xC9DF, '0x6884 and #0xdf -> clear ADST (bit 5) before each start'),
    ('fnw16', 0x6884, 0xCB20, '0x6884 or #0x20 -> set ADST (bit 5) after each start'),
    ('w16', 0x6A06, 0x0080, '0x6884 ADF poll mask pool 0x6a06 = 0x0080 (ADCSR bit 7)'),
    ('w32', 0x6A1C, 0xFFFF9EE4, '0x6884 destination base long pool 0x6a1c = 0xffff9ee4'),
    ('w16', 0x6A04, 0x00FF, '0x6884 writes 0xff to the bank-bump cell (pool 0x6a04 high half)'),
    ('w32', 0x6A18, 0xFFFF9F29, '0x6884 group-stuck base long pool 0x6a18 = 0xffff9f29'),
    # --- bank end-of-conversion vectors (vec 190/194/196) --------------------------------
    ('w32', 0xD2C0, 0x0007FC50, 'VBR pool of ldc r3,vbr at 0xd206 = 0x7fc50'),
    ('w32', 0x7FF48, 0x00002F38, 'IVT slot 0x7ff48 (vec 190, A/D bank0 EOC) = 0x2f38'),
    ('w32', 0x7FF58, 0x00002F50, 'IVT slot 0x7ff58 (vec 194, A/D bank1 EOC) = 0x2f50'),
    ('w32', 0x7FF60, 0x00002F68, 'IVT slot 0x7ff60 (vec 196, A/D bank2 EOC) = 0x2f68'),
    ('w32', 0x2F48, 0x00005CE2, 'trampoline 0x2f38 tail target 0x2f48 = 0x5ce2 (bank0 EOC body)'),
    ('w32', 0x2F4C, 0x00003238, 'trampoline 0x2f38 call target 0x2f4c = 0x3238 (context save)'),
    ('w32', 0x2F60, 0x00005CFE, 'trampoline 0x2f50 tail target 0x2f60 = 0x5cfe (bank1 EOC body)'),
    ('w32', 0x2F64, 0x00003238, 'trampoline 0x2f50 call target 0x2f64 = 0x3238'),
    ('w32', 0x2F78, 0x00005D0A, 'trampoline 0x2f68 tail target 0x2f78 = 0x5d0a (bank2 EOC body)'),
    ('w32', 0x2F7C, 0x00003238, 'trampoline 0x2f68 call target 0x2f7c = 0x3238'),
    ('w16', 0x5D4C, 0xF818, '0x5ce2 ADCSR address pool 0x5d4c = 0xf818 (bank0)'),
    ('w16', 0x5D50, 0xF838, '0x5cfe ADCSR address pool 0x5d50 = 0xf838 (bank1)'),
    ('w16', 0x5D52, 0xF858, '0x5d0a ADCSR address pool 0x5d52 = 0xf858 (bank2)'),
    ('w32', 0x5D60, 0x00006B5C, '0x5ce2 tail jump pool 0x5d60 = 0x6b5c'),
    ('w32', 0x5D68, 0x00006B60, '0x5cfe tail jump pool 0x5d68 = 0x6b60'),
    ('w32', 0x5D6C, 0x00006B90, '0x5d0a tail jump pool 0x5d6c = 0x6b90'),
    ('w16', 0x6B5C, 0x000B, '0x6b5c bank0 EOC body = rts (harvest happens in the task pass)'),
    ('w16', 0x6B90, 0x000B, '0x6b90 bank2 EOC body = rts'),
    # --- staged scan: state block, group codes, start routines ----------------------------
    ('w32', 0x6AEC, 0xFFFF9F29, '0x6a4c state base long pool 0x6aec = 0xffff9f29'),
    ('w32', 0x6AFC, 0xFFFF9F25, '0x6a4c ISR-mode cell long pool 0x6afc = 0xffff9f25'),
    ('w32', 0x6B00, 0xFFFF9F26, '0x6a4c superframe sub-counter long pool 0x6b00 = 0xffff9f26'),
    ('w32', 0x6C48, 0xFFFF9EE4, '0x6b94 bank0 harvest base long pool 0x6c48 = 0xffff9ee4'),
    ('w32', 0x6D74, 0xFFFF9EE4, '0x6c4c/0x6cdc harvest base long pool 0x6d74 = 0xffff9ee4'),
    ('w32', 0x6D70, 0xFFFF9F2C, '0x6c4c state base long pool 0x6d70 = 0xffff9f2c'),
    ('w32', 0x6D78, 0xFFFF9F2F, '0x6cdc state base long pool 0x6d78 = 0xffff9f2f'),
    ('w16', 0x6E72, 0xF818, '0x6d7c ADCSR0 address pool 0x6e72 = 0xf818'),
    ('w16', 0x6E74, 0xF838, '0x6de2 ADCSR1 address pool 0x6e74 = 0xf838'),
    ('w16', 0x6E78, 0xFFFF, '0x6d7c group-code base pool 0x6e78 = 0xffff9f29'),
    ('w32', 0x6E78, 0xFFFF9F29, '0x6d7c group-code base long pool 0x6e78 = 0xffff9f29'),
    ('w32', 0x6E7C, 0xFFFF9F2C, '0x6de2 group-code base long pool 0x6e7c = 0xffff9f2c'),
    ('w16', 0x6F9E, 0xF858, '0x6ec4 ADCSR2 address pool 0x6f9e = 0xf858'),
    ('w16', 0x6FA0, 0xF818, '0x6f16 ADCSR0 address pool 0x6fa0 = 0xf818'),
    ('w16', 0x6FA2, 0xF72E, '0x6f16 ADTRG byte address pool 0x6fa2 = 0xf72e'),
    ('w16', 0x6FA4, 0xF839, '0x6f16 ADCR1 address pool 0x6fa4 = 0xf839'),
    ('w32', 0x6FA8, 0xFFFF9F2F, '0x6ec4 group-code base long pool 0x6fa8 = 0xffff9f2f'),
    ('fnw16', 0x6D7C, 0xE233, '0x6d7c ADCSR0 = 0x33 -> 12-channel bank0 group (code 0xC)'),
    ('fnw16', 0x6D7C, 0xE323, '0x6d7c ADCSR0 = 0x23 -> 8-channel bank0 group (code 8)'),
    ('fnw16', 0x6D7C, 0xE213, '0x6d7c ADCSR0 = 0x13 -> 4-channel bank0 group (code 4)'),
    ('fnw16', 0x6D7C, 0xE310, '0x6d7c ADCSR0 = 0x10 -> 1-channel bank0 group (code 1)'),
    ('fnw16', 0x6DE2, 0xE133, '0x6de2 ADCSR1 = 0x33 -> 12-channel bank1 group (code 0xC)'),
    ('fnw16', 0x6DE2, 0xE223, '0x6de2 ADCSR1 = 0x23 -> 8-channel bank1 group (code 8)'),
    ('fnw16', 0x6DE2, 0xE113, '0x6de2 ADCSR1 = 0x13 -> 4-channel bank1 group (code 4)'),
    ('fnw16', 0x6DE2, 0xE173, '0x6de2 ADCSR1 = 0x73 (0x33|0x40) -> 12-channel, ISR mode'),
    ('fnw16', 0x6DE2, 0xE263, '0x6de2 ADCSR1 = 0x63 (0x23|0x40) -> 8-channel, ISR mode'),
    ('fnw16', 0x6DE2, 0xE153, '0x6de2 ADCSR1 = 0x53 (0x13|0x40) -> 4-channel, ISR mode'),
    ('fnw16', 0x6DE2, 0xE250, '0x6de2 ADCSR1 = 0x50 (0x10|0x40) -> 1-channel, ISR mode'),
    ('fnw16', 0x6EC4, 0xE22B, '0x6ec4 ADCSR2 = 0x2b -> 8-channel bank2 group (code 8)'),
    ('fnw16', 0x6EC4, 0xE31B, '0x6ec4 ADCSR2 = 0x1b -> 4-channel bank2 group (code 4)'),
    ('fnw16', 0x6EC4, 0xE218, '0x6ec4 ADCSR2 = 0x18 (0x10|0x08) -> 1-channel bank2 group (code 1)'),
    ('fnw16', 0x6F16, 0xE30B, '0x6f16 ADCSR0 = 0x0b (trigger mode, argument != 0)'),
    ('fnw16', 0x6F16, 0xE20A, '0x6f16 ADCSR0 = 0x0a (trigger mode, argument == 0)'),
    ('fnw16', 0x6F16, 0xE34B, '0x6f16 ADCSR1 = 0x4b (bank1, argument != 0)'),
    ('fnw16', 0x6F16, 0xE24A, '0x6f16 ADCSR1 = 0x4a (bank1, argument == 0)'),
    ('fnw16', 0x6F16, 0xCB80, '0x6f16 or #0x80 -> ADCR bit 7 external-trigger enable'),
    ('w16', 0x6C16, 0xF816, '0x6b94 copy pool 0x6c16 = 0xf816 (ADDR11H, top of the 12-channel group)'),
    ('w16', 0x6C28, 0xF800, '0x6b94 copy pool 0x6c28 = 0xf800 (ADDR0H, 1-channel group)'),
    ('w16', 0x6D4E, 0xF836, '0x6c4c copy pool 0x6d4e = 0xf836 (ADDR23H, top of the 12-channel group)'),
    ('w16', 0x6D6C, 0xF840, '0x6cdc copy pool 0x6d6c = 0xf840 (ADDR24H, 1-channel group)'),
    ('w16', 0x6D66, 0xF848, '0x6cdc copy pool 0x6d66 = 0xf848 (ADDR28H = coolant, at 0xfffff848)'),
    ('w16', 0x6D62, 0xF84E, '0x6cdc copy pool 0x6d62 = 0xf84e (ADDR31H, top of the bank-2 group)'),
    # --- per-sensor scaling constants -----------------------------------------------------
    ('w32', 0x7490, 0x38A00000, '0x7438 MAF scale long pool 0x7490 = 0x38a00000 (5/65536 = 7.6294e-05)'),
    ('w32', 0x7494, 0x00069788, '0x7438 MAF descriptor long pool 0x7494 = 0x69788 (MAF Scaling)'),
    ('w32', 0x7498, 0x00002068, '0x7438 lookup helper long pool 0x7498 = 0x2068'),
    ('w32', 0x749C, 0xFFFF9F78, '0x7438 output long pool 0x749c = 0xffff9f78 (scaled MAF)'),
    ('w32', 0x74A0, 0xFFFF9F7C, '0x7438 status long pool 0x74a0 = 0xffff9f7c (MAF fault status)'),
    ('w16', 0x6C102, 0xFAE1, '0x7438 MAF upper bound pool 0x6c102 = 0xfae1 (fault when >= 0xfae2)'),
    ('w16', 0x6C104, 0x0AC0, '0x7438 MAF lower bound pool 0x6c104 = 0x0ac0'),
    ('w32', 0x9610, 0x38A00000, '0x94f0 pedal scale long pool 0x9610 = 0x38a00000 (5/65536)'),
    ('w16', 0x6EEB0, 0xF5C3, '0x94f0 pedal upper bound pool 0x6eeb0 = 0xf5c3 (4.804 V)'),
    ('w16', 0x6EEB4, 0x11EC, '0x94f0 pedal lower bound pool 0x6eeb4 = 0x11ec (0.350 V)'),
    ('w32', 0x6EEB8, 0x40CAE979, '0x94f0 pedal gain long pool 0x6eeb8 = 0x40cae979 (6.341)'),
    ('w32', 0x6EEC4, 0x405F3B64, '0x94f0 pedal APP2 offset long pool 0x6eec4 = 0x405f3b64 (3.488 V)'),
    ('byte', 0x6C144, 0x03, '0x94f0 pedal out-of-band hold limit pool 0x6c144 = 3 samples'),
    ('w32', 0x18F20, 0x38A00000, '0x18e62 coolant volts scale long pool 0x18f20 = 0x38a00000'),
    ('w32', 0x1BF04, 0x38A00000, '0x1be32 intake-air volts scale long pool 0x1bf04 = 0x38a00000'),
    ('w32', 0x738C, 0x47800000, '0x7330 battery divisor long pool 0x738c = 0x47800000 (65536.0)'),
    ('w32', 0x6C14C, 0x41A00000, '0x7330 battery multiplier long pool 0x6c14c = 0x41a00000 (20.0)'),
    ('w16', 0x6C146, 0xF6C8, '0x7298 IAT upper bound pool 0x6c146 = 0xf6c8 (fault when >= 0xf6c9)'),
    ('w16', 0x6C148, 0x051E, '0x7298 IAT lower bound pool 0x6c148 = 0x51e'),
    ('w16', 0x6C152, 0xFCFF, '0x73a0 CLT upper bound pool 0x6c152 = 0xfcff (fault when >= 0xfd00)'),
    ('w16', 0x6C154, 0x09FF, '0x73a0 CLT lower bound pool 0x6c154 = 0x9ff'),
    ('w32', 0x6F3E4, 0x41C80000, '0xb3aa TP1 gain long pool 0x6f3e4 = 0x41c80000 (25.0)'),
    ('w32', 0x6F3E8, 0x41FA0000, '0xb3aa TP2 gain long pool 0x6f3e8 = 0x41fa0000 (31.25)'),
    ('w32', 0x6F3EC, 0x00000000, '0xb3aa TP1 offset long pool 0x6f3ec = 0.0'),
    ('w32', 0x6F3F0, 0xC1FA0000, '0xb3aa TP2 offset long pool 0x6f3f0 = 0xc1fa0000 (-31.25)'),
    ('w16', 0x6C17C, 0x3EF9, '0xc290 knock-reference low window pool 0x6c17c = 0x3ef9'),
    ('w16', 0x6C17E, 0xC831, '0xc290 knock-reference high window pool 0x6c17e = 0xc831'),
    ('w32', 0x4E894, 0x3BA00000, '0x4e802 tank-pressure scale long pool 0x4e894 = 0x3ba00000 (5/1024)'),
    # --- rationality / correlation thresholds ---------------------------------------------
    ('w16', 0x7DD94, 0xC28F, '0xaee8 pair upper bound pool 0x7dd94 = 0xc28f'),
    ('w16', 0x7DD96, 0x5C29, '0xaee8 pair lower bound pool 0x7dd96 = 0x5c29'),
    ('w32', 0x7DD98, 0x3BA3D70A, '0xaee8 pair upper ratio pool 0x7dd98 = +0.005'),
    ('w32', 0x7DD9C, 0xBBA3D70A, '0xaee8 pair lower ratio pool 0x7dd9c = -0.005'),
    ('w32', 0x6C10C, 0x43480000, '0xaee8 pair divisor long pool 0x6c10c = 200.0'),
    ('w32', 0x6C108, 0x3E800000, '0xaee8 pair filter weight long pool 0x6c108 = 0.25'),
    ('w32', 0x6C138, 0x41820000, '0xaee8 pair ratio offset long pool 0x6c138 = 16.25'),
    ('w32', 0xB038, 0x467FFF00, '0xaee8 pair ratio fallback long pool 0xb038 = 16383.75'),
    ('w32', 0x7AB68, 0x3E4CCCCD, '0x3c55e window lower bound long pool 0x7ab68 = 0.2 V'),
    ('w32', 0x7AB6C, 0x4099999A, '0x3c55e window upper bound long pool 0x7ab6c = 4.8 V'),
    ('byte', 0x7AB64, 0x0D, '0x3c55e caller debounce reload pool 0x7ab64 = 13 samples'),
]


_rom: bytes | None = None
_index: dict[int, int] | None = None


def read_rom() -> bytes:
    global _rom
    if _rom is None:
        _rom = ROM.read_bytes()
        assert hashlib.sha256(_rom).hexdigest() == ROM_SHA256
        assert len(_rom) == 0x80000
    return _rom


def read_symbols() -> dict[str, str]:
    with SYMBOLS.open(encoding='utf-8', errors='replace', newline='') as fh:
        return {r['address']: r['name'] for r in csv.DictReader(fh, delimiter='\t')}


def read_index() -> dict[int, int]:
    global _index
    if _index is None:
        with INDEX.open(encoding='utf-8', errors='replace', newline='') as fh:
            _index = {int(r['address'], 16): int(r['body_bytes'])
                      for r in csv.DictReader(fh, delimiter='\t')}
    return _index


def run() -> tuple[list[str], int, int]:
    rom = read_rom()
    symbols = read_symbols()
    index = read_index()
    lines: list[str] = []
    passed = 0
    for kind, target, expected, desc in CHECKS:
        if kind == 'w16':
            got: object = struct.unpack_from('>H', rom, target)[0]
        elif kind == 'w32':
            got = struct.unpack_from('>I', rom, target)[0]
        elif kind == 'byte':
            got = rom[target]
        elif kind == 'sym':
            got = symbols.get(target)
        elif kind == 'fnw16':
            size = index[target]
            words = {struct.unpack_from('>H', rom, target + off)[0]
                     for off in range(0, size, 2)}
            got = expected if expected in words else None
        else:  # pragma: no cover - table typo guard
            raise AssertionError(f'unknown check kind {kind}')
        ok = got == expected
        passed += ok
        if kind == 'sym':
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (got {got!r})')
        elif kind == 'fnw16':
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (want {expected:#06x} in the body,'
                         f' got {"present" if got else "absent"})')
        else:
            want = f'{expected:#06x}' if kind in ('w16', 'byte') else f'{expected:#010x}'
            have = f'{got:#06x}' if isinstance(got, int) and kind in ('w16', 'byte') else (
                f'{got:#010x}' if isinstance(got, int) else str(got))
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (want {want}, got {have})')
    return lines, passed, len(CHECKS)


def render(lines: list[str], passed: int, total: int) -> str:
    header = f'ROM SHA-256: {ROM_SHA256} size {len(read_rom())}\n'
    return header + '\n'.join(lines) + f'\n{passed}/{total} checks pass\n'


def main(argv: list[str]) -> int:
    lines, passed, total = run()
    text = render(lines, passed, total)
    if '--write' in argv:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(text, encoding='utf-8', newline='\r\n')
        print(f'wrote {LOG.relative_to(ROOT)} ({passed}/{total})')
    else:
        print(f'{passed}/{total} checks pass')
        for line in lines:
            if line.startswith('FAIL'):
                print(line)
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
