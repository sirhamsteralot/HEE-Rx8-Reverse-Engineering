#!/usr/bin/env python3
"""Verify the limiter chain against the raw ROM bytes (rule-7 checks).

Re-reads every literal-pool word, instruction word and float constant cited by

  * docs/subsystem-logic/limiter_report.md
  * data/labels/60E15120_N3J1E/limiter_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/limiter/rawbin_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_limiter_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_limiter_chain.py --write   # refresh the log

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
       / 'limiter' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address, expected, description); kind: w16/w32/bytes/f32
CHECKS: list[tuple[str, int, object, str]] = [
    # --- 0x20df0 fuel_cut_phase_dispatch pools --------------------------------
    ('w32', 0x20FFC, 0x0000EDC4, '0x20df0 call pool word 0x20ffc = 0xedc4 (fuel_cut_arbitration; patcher repoint site)'),
    ('w32', 0x21000, 0x0004737A, '0x20df0 pool 0x21000 = 0x4737a'),
    ('w32', 0x21004, 0x0002CA10, '0x20df0 pool 0x21004 = 0x2ca10'),
    ('w32', 0x21008, 0x0000F4D8, '0x20df0 pool 0x21008 = 0xf4d8 (injection_event_scheduler)'),
    ('w32', 0x20FF8, 0x00003920, '0x20df0 IRQ-mask helper pool 0x20ff8 = 0x3920'),
    # --- 0x20e40 fueling_main_task call of 0xeefa ------------------------------
    ('w32', 0x21020, 0x0000EEFA, '0x20e40 call pool 0x21020 = 0xeefa (rev_limit_state_update entry)'),
    # --- 0xff04 fuel_cut_bitmask_get -------------------------------------------
    ('bytes', 0xFF04, '937c000b6031', '0xff04 body: mov.w @(0x10000,pc),r3; rts; mov.w @r3,r0'),
    ('w16', 0x10000, 0xA430, '0xff04 pool 0x10000 = 0xa430 (0xffffa430)'),
    # --- 0xe2d4 fuel_cut_bitmask_build pools 0xe3ee-0xe43e ----------------------
    ('w16', 0xE3EE, 0xA444, '0xe2d4 bankA pool 0xe3ee = a444'),
    ('w16', 0xE3F0, 0xA4A4, '0xe2d4 bankA pool 0xe3f0 = a4a4'),
    ('w16', 0xE3F2, 0xA964, '0xe2d4 shared pool 0xe3f2 = a964'),
    ('w16', 0xE3F4, 0xC99C, '0xe2d4 shared pool 0xe3f4 = c99c'),
    ('w16', 0xE3F6, 0xCC71, '0xe2d4 shared pool 0xe3f6 = cc71'),
    ('w16', 0xE3F8, 0xBC86, '0xe2d4 bankA pool 0xe3f8 = bc86'),
    ('w16', 0xE3FA, 0xCC72, '0xe2d4 bankA pool 0xe3fa = cc72'),
    ('w16', 0xE3FC, 0xCA45, '0xe2d4 shared pool 0xe3fc = ca45'),
    ('w16', 0xE3FE, 0xCDBE, '0xe2d4 shared pool 0xe3fe = cdbe'),
    ('w16', 0xE400, 0xCDBF, '0xe2d4 shared pool 0xe400 = cdbf'),
    ('w16', 0xE402, 0xCDC0, '0xe2d4 shared pool 0xe402 = cdc0'),
    ('w16', 0xE404, 0xCDC1, '0xe2d4 shared pool 0xe404 = cdc1'),
    ('w16', 0xE406, 0xC1D0, '0xe2d4 immo pool 0xe406 = c1d0 (tst: ==0 sets cut bit)'),
    ('w16', 0xE408, 0xA445, '0xe2d4 bankB pool 0xe408 = a445'),
    ('w16', 0xE40A, 0xA4A5, '0xe2d4 bankB pool 0xe40a = a4a5'),
    ('w16', 0xE40C, 0xBC87, '0xe2d4 bankB pool 0xe40c = bc87'),
    ('w16', 0xE40E, 0xCC73, '0xe2d4 bankB pool 0xe40e = cc73'),
    ('w16', 0xE43A, 0xCDC1, '0xe2d4 bankB last shared pool 0xe43a = cdc1'),
    ('w16', 0xE43C, 0xC1D0, '0xe2d4 bankB immo pool 0xe43c = c1d0'),
    ('w16', 0xE438, 0x2341, '0xe2d4 store instr at 0xe438 = mov.w r4,@r3'),
    ('w16', 0xE43E, 0xA430, '0xe2d4 store pool 0xe43e = 0xffffa430'),
    # --- 0xedc4 fuel_cut_arbitration pools 0xee4a-0xee60 ------------------------
    ('w16', 0xEE4A, 0xA444, '0xedc4 pool 0xee4a = a444 (flag A)'),
    ('w16', 0xEE4C, 0xA445, '0xedc4 pool 0xee4c = a445 (flag B)'),
    ('w32', 0xEE50, 0xFFFFA464, '0xedc4 long pool 0xee50 = 0xffffa464 (request A)'),
    ('w32', 0xEE54, 0xFFFFA465, '0xedc4 long pool 0xee54 = 0xffffa465 (request B)'),
    ('w32', 0xEE58, 0xFFFFA4A3, '0xedc4 long pool 0xee58 = 0xffffa4a3 (prev request B mirror)'),
    ('w32', 0xEE5C, 0xFFFFA4A2, '0xedc4 long pool 0xee5c = 0xffffa4a2 (prev request A mirror)'),
    ('w32', 0xEE60, 0x0000E2D4, '0xedc4 tail jmp pool 0xee60 = 0xe2d4 (fuel_cut_bitmask_build)'),
    # --- 0xe910 rev_limit_fuel_cut_decision pools -------------------------------
    ('w16', 0xEA1E, 0xA448, '0xe910 pool 0xea1e = a448 (limit base dynamic)'),
    ('w16', 0xEA26, 0xA44C, '0xe910 pool 0xea26 = a44c (limit base static)'),
    ('w16', 0xEA14, 0xB548, '0xe910 pool 0xea14 = b548 (rpm)'),
    ('w16', 0xEA1A, 0xA98C, '0xe910 pool 0xea1a = a98c (coolant, 3D x-axis)'),
    ('w16', 0xEC66, 0xA465, '0xe910 pool 0xec66 = a465 (request B store)'),
    ('w16', 0xEDAE, 0xA464, '0xe910 pool 0xedae = a464 (request A store)'),
    ('w16', 0xEDB2, 0xA465, '0xe910 pool 0xedb2 = a465 (request B store 2)'),
    # --- 0xeefa rev_limit_state_update pools + constants -------------------------
    ('w16', 0xEF44, 0xA4A4, '0xeefa pool 0xef44 = a4a4 (rev_limit_state_a)'),
    ('w16', 0xEF46, 0xA4A5, '0xeefa pool 0xef46 = a4a5 (rev_limit_state_b)'),
    ('w16', 0xEF56, 0xB548, '0xeefa pool 0xef56 = b548 (rpm)'),
    ('w16', 0xEF58, 0xA4AB, '0xeefa pool 0xef58 = a4ab (rpm>=5500 flag)'),
    ('w16', 0xEF5A, 0xA4AC, '0xeefa pool 0xef5a = a4ac (rpm>=9000 flag)'),
    ('w16', 0xEF62, 0xA4A8, '0xeefa pool 0xef62 = a4a8 (rev_limit_state_c)'),
    ('f32', 0x6C744, 5500.0, 'ROM float 0x6c744 = 5500.0 (a4ab set)'),
    ('f32', 0x6C748, 200.0, 'ROM float 0x6c748 = 200.0 (a4ab clear at 5300)'),
    ('f32', 0x6C74C, 9000.0, 'ROM float 0x6c74c = 9000.0 (a4ac set)'),
    ('f32', 0x6C750, 200.0, 'ROM float 0x6c750 = 200.0 (a4ac clear at 8800)'),
    ('w16', 0x6C736, 275, 'ROM word 0x6c736 = 275 (a4a8 threshold)'),
    ('w16', 0x6C738, 450, 'ROM word 0x6c738 = 450 (a4a8 threshold)'),
    # --- 0x12938 spark_cut_latch_update pools + constants ------------------------
    ('w16', 0x12A16, 0xA444, '0x12938 pool 0x12a16 = a444'),
    ('w16', 0x12A18, 0xA445, '0x12938 pool 0x12a18 = a445'),
    ('w16', 0x12A1A, 0xB548, '0x12938 pool 0x12a1a = b548 (rpm)'),
    ('f32', 0x72310, 40.0, 'ROM float 0x72310 = 40.0 (rpm drop limit)'),
    ('f32', 0x72314, 2000.0, 'ROM float 0x72314 = 2000.0 (rpm floor)'),
    ('w16', 0x72308, 0x00FA, 'ROM word 0x72308 = 0xfa (a684 countdown preset)'),
    # --- 0xf960 fuel_cut_channel_apply: thunk + tables + divisor -----------------
    ('bytes', 0x84C2, 'a3430009', '0x84c2 thunk body = bra 0x8b4c + nop'),
    ('f32', 0xFA90, 0.25, 'ROM float 0xfa90 = 0.25 (0xf960 pulse divisor)'),
    # channel bitmask table 0x4e27c: 16 u16 cells 1<<ch + 0 terminator
    ('w16', 0x4E27C, 0x0001, 'tbl 0x4e27c[0] = 1'),
    ('w16', 0x4E29A, 0x8000, 'tbl 0x4e27c[15] = 0x8000'),
    ('w16', 0x4E29C, 0x0000, 'tbl 0x4e27c terminator = 0'),
    ('bytes', 0x4E2C8, '000102030405', 'tbl 0x4e2c8 ch0/ch1 select bytes 00 01 02 03 04 05'),
    # --- misc decision constants -------------------------------------------------
    ('w16', 0x6C29A, 0x0000, 'ROM word 0x6c29a = 0 (a48e AT threshold word)'),
    ('w16', 0x6C29E, 0x0000, 'ROM word 0x6c29e = 0 (a48e MT threshold word)'),
    ('f32', 0x6C2D0, 0.015, 'ROM float 0x6c2d0 = 0.015 (load margin)'),
    ('f32', 0x6C2D8, 3000.0, 'ROM float 0x6c2d8 = 3000.0 (a49f rpm)'),
    ('f32', 0x6C2E0, 200.0, 'ROM float 0x6c2e0 = 200.0 (a49f hysteresis)'),
]

_rom: bytes | None = None


def read_rom() -> bytes:
    global _rom
    if _rom is None:
        _rom = ROM.read_bytes()
        assert hashlib.sha256(_rom).hexdigest() == ROM_SHA256
        assert len(_rom) == 0x80000
    return _rom


def run() -> tuple[list[str], int, int]:
    rom = read_rom()
    lines: list[str] = []
    passed = 0
    for kind, target, expected, desc in CHECKS:
        if kind == 'w16':
            got: object = struct.unpack_from('>H', rom, target)[0]
        elif kind == 'w32':
            got = struct.unpack_from('>I', rom, target)[0]
        elif kind == 'bytes':
            got = rom[target:target + len(expected) // 2].hex()
        elif kind == 'f32':
            got = struct.unpack_from('>f', rom, target)[0]
        else:  # pragma: no cover - table typo guard
            raise AssertionError(f'unknown check kind {kind}')
        ok = (got == expected) if kind != 'f32' else (abs(got - expected) < 1e-6)
        passed += ok
        if kind == 'bytes':
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (want {expected}, got {got})')
        elif kind == 'f32':
            lines.append(f'{"PASS" if ok else "FAIL"} {desc} (want {expected}, got {got})')
        else:
            want = f'{expected:#06x}' if kind == 'w16' else f'{expected:#010x}'
            have = f'{got:#06x}' if kind == 'w16' else f'{got:#010x}'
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
