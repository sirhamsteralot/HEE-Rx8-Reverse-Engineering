#!/usr/bin/env python3
"""Verify the power-management / watchdog / main-relay chain against the raw ROM bytes (rule-7 checks).

Re-reads every literal-pool word, instruction word and peripheral symbol cited by

  * docs/subsystem-logic/power_management_report.md
  * data/labels/60E15120_N3J1E/power_management_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/power_management/rawbin_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_power_management_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_power_management_chain.py --write   # refresh the log

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the
low half of a RAM/peripheral address (0xbdd8 -> 0xffffbdd8, 0xec10 -> 0xffffec10).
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
       / 'power_management' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address-or-symbol, expected, description)
CHECKS: list[tuple[str, object, int | str, str]] = [
    # --- VBR / IVT slots -----------------------------------------------------
    ('w32', 0xD2C0, 0x00007FC50, 'VBR pool of ldc r3,vbr at 0xd206 = 0x7fc50'),
    ('w32', 0x7FFD0, 0x00003220, 'IVT slot 0x7ffd0 (vec 224, offset 0x380 = WDT ITI) = 0x3220'),
    ('w32', 0x7FFA8, 0x000030B8, 'IVT slot 0x7ffa8 (vec 214, offset 0x358 = SCI3 TXI3) = 0x30b8'),
    ('w32', 0x3234, 0x00003238, 'trampoline 0x3220 jsr target long 0x3234 = 0x3238'),
    ('w32', 0x3230, 0x00005EC8, 'trampoline 0x3220 jmp target long 0x3230 = 0x5ec8'),
    ('w32', 0x30CC, 0x00003238, 'trampoline 0x30b8 jsr target long 0x30cc = 0x3238'),
    ('w32', 0x30C8, 0x00005E0C, 'trampoline 0x30b8 jmp target long 0x30c8 = 0x5e0c'),
    # --- fatal trap bodies 0x5ec8 (vec 224) / 0x5e0c (vec 214) ----------------
    ('w16', 0x5EC8, 0x941B, '0x5ec8 mov.w pool,r4 (load 0xe0)'),
    ('w16', 0x5ECA, 0xAA3D, '0x5ec8 bra 0x5348 (fatal trap)'),
    ('w16', 0x5F02, 0x00E0, '0x5ec8 pool 0x5f02 = 0xe0 (vec 224)'),
    ('w16', 0x5E0C, 0x9446, '0x5e0c mov.w pool,r4 (load 0xd6)'),
    ('w16', 0x5E0E, 0xAA9B, '0x5e0c bra 0x5348'),
    ('w16', 0x5E9C, 0x00D6, '0x5e0c pool 0x5e9c = 0xd6 (vec 214)'),
    # --- 0x31c service_wdt_overflow_and_toggle_pb15 ---------------------------
    ('w16', 0x3F8, 0xEC10, '0x31c TCSR address pool 0x3f8 = 0xec10'),
    ('w16', 0x3FA, 0xF738, '0x31c PBDR pool 0x3fa = 0xf738'),
    ('w32', 0x408, 0x0000A53C, '0x31c keyed TCSR service value long 0x408 = 0xa53c'),
    ('w32', 0x40C, 0x00008000, '0x31c PB15 toggle mask long 0x40c = 0x8000'),
    ('w16', 0x322, 0xC880, '0x31c tst 0x80 (OVF) at 0x322'),
    # --- 0x11cc service + OVF counter ------------------------------------------
    ('w16', 0x1278, 0xEC10, '0x11cc TCSR pool 0x1278 = 0xec10'),
    ('w16', 0x127A, 0xF738, '0x11cc PBDR pool 0x127a = 0xf738'),
    ('w32', 0x1284, 0xFFFFDFA0, '0x11cc OVF counter cell long 0x1284 = 0xffffdfa0'),
    ('w32', 0x1288, 0x0000A53C, '0x11cc keyed service long 0x1288 = 0xa53c'),
    ('w32', 0x128C, 0x00008000, '0x11cc PB15 mask long 0x128c = 0x8000'),
    ('w32', 0x1290, 0x0000FFFF, '0x11cc counter saturation bound long 0x1290 = 0xffff'),
    ('w16', 0x11D4, 0xC880, '0x11cc tst 0x80 at 0x11d4'),
    ('w16', 0x11F8, 0x6041, '0x11cc delay slot mov.w @r4,r0 (return counter) at 0x11f8'),
    # --- 0x572 / 0x1364 wdt_keyed_reset ----------------------------------------
    ('w16', 0x596, 0x5A1F, '0x572 RSTCSR value pool 0x596 = 0x5a1f'),
    ('w16', 0x598, 0xEC12, '0x572 RSTCSR address pool 0x598 = 0xec12'),
    ('w16', 0x59A, 0xEC10, '0x572 TCSR/TCNT write address pool 0x59a = 0xec10'),
    ('w32', 0x5AC, 0x0000A53C, '0x572 delay-slot TCSR value long 0x5ac = 0xa53c'),
    ('w16', 0x1432, 0x5A1F, '0x1364 RSTCSR value pool 0x1432 = 0x5a1f'),
    ('w16', 0x1434, 0xEC12, '0x1364 RSTCSR address pool 0x1434 = 0xec12'),
    ('w16', 0x1436, 0xEC10, '0x1364 write address pool 0x1436 = 0xec10'),
    ('w32', 0x1444, 0x0000A53C, '0x1364 delay-slot TCSR value long 0x1444 = 0xa53c'),
    # --- 0x5024 wdt_disable -----------------------------------------------------
    ('w16', 0x514E, 0x5A1F, '0x5024 RSTCSR value pool 0x514e = 0x5a1f'),
    ('w16', 0x5150, 0xEC12, '0x5024 RSTCSR address pool 0x5150 = 0xec12'),
    ('w16', 0x5152, 0xEC10, '0x5024 write address pool 0x5152 = 0xec10'),
    ('w32', 0x51AC, 0x0000A518, '0x5024 delay-slot TCSR value long 0x51ac = 0xa518 (TME=0)'),
    # --- 0x5b0 wdt_overflow_reset_check -----------------------------------------
    ('w16', 0x6B6, 0xDFA8, '0x5b0 reset_cause cell pool 0x6b6 = 0xdfa8'),
    ('w16', 0x6B8, 0xEC10, '0x5b0 TCSR pool 0x6b8 = 0xec10'),
    ('w16', 0x6BA, 0x0364, '0x5b0 reset_cause_dispatch pool 0x6ba = 0x364'),
    ('w16', 0x6C0, 0x031C, '0x5b0 service pool 0x6c0 = 0x31c'),
    # --- 0x624 boot_clean_marker_check -------------------------------------------
    ('w16', 0x6C2, 0xDFEC, '0x624 boot_clean_marker pool 0x6c2 = 0xdfec'),
    ('w16', 0x62A, 0x8855, '0x624 cmp/eq 0x55 at 0x62a'),
    # --- 0x1378 main_application_loop --------------------------------------------
    ('w16', 0x1438, 0x11C4, '0x1378 entry clear-counter pool 0x1438 = 0x11c4'),
    ('w16', 0x143A, 0x05F6, '0x1378 fatal threshold r8 pool 0x143a = 0x5f6'),
    ('w16', 0x1440, 0x11CC, '0x1378 per-iteration service pool 0x1440 = 0x11cc'),
    ('w16', 0x1442, 0x16DC, '0x1378 exception pool 0x1442 = 0x16dc'),
    ('w16', 0x1382, 0xE92E, '0x1378 auth-drop threshold mov #0x2e,r9 at 0x1382'),
    ('w16', 0x150A, 0xD3F0, '0x1378 dispatch key pool 0x150a = 0xd3f0'),
    # --- 0xa850 external_wdt_heartbeat_pulse -------------------------------------
    ('w16', 0xA88A, 0x00E0, '0xa850 SR mask pool 0xa88a = 0xe0'),
    ('w16', 0xA88C, 0x7FFF, '0xa850 PB15 clear mask pool 0xa88c = 0x7fff'),
    ('w16', 0xA88E, 0xF738, '0xa850 PBDR pool 0xa88e = 0xf738'),
    ('w16', 0xA890, 0x0096, '0xa850 busy-wait count pool 0xa890 = 0x96'),
    ('w32', 0xA894, 0x00002054, '0xa850 SR-set helper long 0xa894 = 0x2054'),
    ('w32', 0xA89C, 0x00008000, '0xa850 PB15 set mask long 0xa89c = 0x8000'),
    ('w32', 0xA898, 0x00002064, '0xa850 SR-restore helper long 0xa898 = 0x2064'),
    ('w32', 0xA8A0, 0x0000239C, '0xa850 busy-wait helper long 0xa8a0 = 0x239c'),
    # --- 0x251d0 relay_hold_output_pd11 ------------------------------------------
    ('w16', 0x2526C, 0xCCC1, '0x251d0 shutdown_allowed pool 0x2526c = 0xccc1'),
    ('w16', 0x2526E, 0x00E0, '0x251d0 SR mask pool 0x2526e = 0xe0'),
    ('w16', 0x25270, 0x0800, '0x251d0 PD11 mask pool 0x25270 = 0x800'),
    ('w16', 0x25272, 0xF746, '0x251d0 PDDR pool 0x25272 = 0xf746'),
    ('w32', 0x25278, 0xFFFFB574, '0x251d0 relay_hold_flag cell long 0x25278 = 0xffffb574'),
    ('w32', 0x2527C, 0x00002054, '0x251d0 SR-set helper long 0x2527c = 0x2054'),
    ('w32', 0x25280, 0x00004BBC, '0x251d0 bit helper long 0x25280 = 0x4bbc'),
    # --- 0x50aa gpio_port_direction_setup ----------------------------------------
    ('w16', 0x5184, 0xF730, '0x50aa PBIOR_W address pool 0x5184 = 0xf730'),
    ('w16', 0x51BE, 0xF484, '0x50aa PBIOR value pool 0x51be = 0xf484 (PB15 output)'),
    ('w16', 0x5188, 0x29FF, '0x50aa PDIOR value pool 0x5188 = 0x29ff (PD11 output)'),
    ('w16', 0x518A, 0xF740, '0x50aa PDIOR_W address pool 0x518a = 0xf740'),
    ('w16', 0x51A2, 0x1450, '0x50aa PBCRH value pool 0x51a2 = 0x1450 (PB15 GPIO)'),
    ('w16', 0x51A4, 0xF742, '0x50aa PDCRH_W address pool 0x51a4 = 0xf742 (0 -> PD11 GPIO)'),
    # --- 0x4d2e ref_setRegisters: IPR app defaults -------------------------------
    ('w16', 0x4E30, 0xED00, '0x4d2e IPRA_W address pool 0x4e30 = 0xed00'),
    ('w16', 0x4E66, 0x9909, '0x4d2e IPRL value pool 0x4e64 long low half 0x4e66 = 0x9909 (WDT ITI prio bits[7:4]=0)'),
    # --- 0x4dee ubc_setup_disable ------------------------------------------------
    ('w32', 0x4E68, 0x7FFFFFFF, '0x4dee UBC compare/mask long pool 0x4e68 = 0x7fffffff'),
    ('w16', 0x4E46, 0xEC00, '0x4dee UBAR address pool 0x4e46 = 0xec00 (0xffffec00)'),
    ('w16', 0x4E48, 0xEC04, '0x4dee UBAMR address pool 0x4e48 = 0xec04 (0xffffec04)'),
    ('w16', 0x4E4A, 0x00E8, '0x4dee UBBR value pool 0x4e4a = 0xe8'),
    ('w16', 0x4E4C, 0xEC08, '0x4dee UBBR address pool 0x4e4c = 0xec08 (0xffffec08)'),
    ('w16', 0x4E4E, 0xEC0A, '0x4dee UBCR address pool 0x4e4e = 0xec0a (0xffffec0a)'),
    # --- peripheral symbols -------------------------------------------------------
    ('sym', 'ffffec10', 'WDT_TCSR[RW]_B', 'symbols.tsv WDT_TCSR = 0xffffec10'),
    ('sym', 'ffffec11', 'WDT_TCNT_B', 'symbols.tsv WDT_TCNT = 0xffffec11'),
    ('sym', 'ffffec12', 'WDT_RSTCSR[W]_B', 'symbols.tsv WDT_RSTCSR = 0xffffec12'),
    ('sym', 'ffffed16', 'IPRL_W', 'symbols.tsv IPRL_W = 0xffffed16'),
    ('sym', 'fffff730', 'PBIOR_W', 'symbols.tsv PBIOR_W = 0xfffff730'),
    ('sym', 'fffff732', 'PBCRH_W', 'symbols.tsv PBCRH_W = 0xfffff732'),
    ('sym', 'fffff738', 'PBDR_W', 'symbols.tsv PBDR_W = 0xfffff738'),
    ('sym', 'fffff740', 'PDIOR_W', 'symbols.tsv PDIOR_W = 0xfffff740'),
    ('sym', 'fffff742', 'PDCRH_W', 'symbols.tsv PDCRH_W = 0xfffff742'),
    ('sym', 'fffff746', 'PDDR_W', 'symbols.tsv PDDR_W = 0xfffff746'),
]

_rom: bytes | None = None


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


def run() -> tuple[list[str], int, int]:
    rom = read_rom()
    symbols = read_symbols()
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
        else:  # pragma: no cover - table typo guard
            raise AssertionError(f'unknown check kind {kind}')
        ok = got == expected
        passed += ok
        if kind == 'sym':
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
        print(f'{passed}/{total} checks pass')
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
