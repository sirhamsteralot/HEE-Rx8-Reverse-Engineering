#!/usr/bin/env python3
"""Verify the A/D input-map census + board-temperature chain against the raw ROM
bytes (rule-7 checks).

Re-reads every literal-pool word, instruction word, float constant and dispatch
record cited by the input-map sections of

  * docs/subsystem-logic/sensor_acquisition_report.md
  * data/labels/60E15120_N3J1E/adc_input_map_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/adc_input_map/rawbin_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_adc_input_map_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_adc_input_map_chain.py --write   # refresh the log

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the
low half of a RAM/peripheral address (0xc6ac -> 0xffffc6ac).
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
       / 'adc_input_map' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address, expected, description); kind: w16/w32/bytes/f32
CHECKS: list[tuple[str, int, object, str]] = [
    # --- sweep / harvest latch destinations ------------------------------------
    ('w32', 0x6A1C, 0xFFFF9EE4, '0x6884 sweep dest base pool 0x6a1c = 0xffff9ee4 (AN0 cell)'),
    ('w16', 0x6D60, 0xF820, '0x6cdc harvest source base pool 0x6d60 = 0xfffff820 (bank2 ADDRs)'),
    ('w32', 0x6D74, 0xFFFF9EE4, '0x6cdc harvest dest base pool 0x6d74 = 0xffff9ee4'),
    # --- 0x3ebbc pcm_board_temp_adc_to_volts (AN25 -> 0xffffc6ac) ---------------
    ('bytes', 0x3EBBC, '4f22f58dc705f408d405d306430b644192024f26000bf20a',
     '0x3ebbc 24-byte body (sts pr / fldi0 / mova+fmov fr4 / mov.l pools / jsr / rts+fmov)'),
    ('f32', 0x3EBD8, 5.0 / 65536.0, '0x3ebbc scale pool 0x3ebd8 = f32 0x38a00000 = 5/65536'),
    ('w32', 0x3EBDC, 0xFFFF9F16, '0x3ebbc AN25 cell pool 0x3ebdc = 0xffff9f16'),
    ('w32', 0x3EBE0, 0x000024C0, '0x3ebbc affine-decode helper pool 0x3ebe0 = 0x24c0 (rx8_decode_u16_affine)'),
    ('w16', 0x3EBD4, 0xC6AC, '0x3ebbc store pool 0x3ebd4 = 0xc6ac -> 0xffffc6ac'),
    # --- UDS PID 0x1782 dispatch record + handler --------------------------------
    ('bytes', 0x5F3F4, '17820200fffc000000057098',
     'Mode-22 dispatch record at 0x5f3f4: pid 0x1782, len 2, mask 0xfffc, handler 0x57098'),
    ('w16', 0x57174, 0xC6AC, '0x57098 reads f32 0xffffc6ac, pool 0x57174 = 0xc6ac'),
    ('f32', 0x57184, 5.0 / 65536.0, '0x57098 re-encode step pool 0x57184 = f32 0x38a00000'),
    ('w32', 0x57188, 0x00002490, '0x57098 encode helper pool 0x57188 = 0x2490 (rx8_encode_u16_affine_saturate)'),
    # --- AN8 consumer 0x268dc -----------------------------------------------------
    ('w32', 0x26924, 0xFFFF9EF4, '0x268dc AN8 cell pool 0x26924 = 0xffff9ef4'),
    ('f32', 0x26928, 20.0 / 65536.0, '0x268dc scale pool 0x26928 = f32 0x39a00000 = 20/65536'),
    ('w16', 0x26918, 0xB650, '0x268dc output pool 0x26918 = 0xffffb650'),
    ('w16', 0x2691A, 0xB654, '0x268dc output pool 0x2691a = 0xffffb654'),
    # --- AN12 consumer 0xad40 -----------------------------------------------------
    ('w32', 0xAE88, 0xFFFF9EFC, '0xad40 AN12 cell pool 0xae88 = 0xffff9efc'),
    ('w32', 0xAE7C, 0xFFFFA1E0, '0xad40 clamped output pool 0xae7c = 0xffffa1e0'),
    # --- AN26 consumers 0xd13c / 0x1ad3c -------------------------------------------
    ('w32', 0xD1B0, 0xFFFF9F18, '0xd13c AN26 cell pool 0xd1b0 = 0xffff9f18'),
    ('w32', 0x1AD78, 0xFFFF9F18, '0x1ad3c AN26 cell pool 0x1ad78 = 0xffff9f18'),
    ('w16', 0x1AD70, 0xAD10, '0x1ad3c volts output pool 0x1ad70 = 0xffffad10 (sole writer)'),
    # --- AN27 consumer 0x2be18 ------------------------------------------------------
    ('w32', 0x2BEEC, 0xFFFF9F1A, '0x2be18 AN27 cell pool 0x2beec = 0xffff9f1a'),
    ('w16', 0x2BEDC, 0xBC30, '0x2be18 volts output pool 0x2bedc = 0xffffbc30'),
    # --- AN9 consumer 0x4e802 -------------------------------------------------------
    ('w32', 0x4E890, 0xFFFF9EF6, '0x4e802 AN9 cell pool 0x4e890 = 0xffff9ef6'),
]


def main():
    data = ROM.read_bytes()
    assert len(data) == 0x80000, hex(len(data))
    sha = hashlib.sha256(data).hexdigest()
    assert sha == ROM_SHA256, sha

    lines = [f'rawbin reverify — A/D input map + board-temp chain — {ROM.name}',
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
    print(text, end='')
    if '--write' in sys.argv:
        LOG.write_text(text, encoding='utf-8')
    elif fails:
        sys.exit(1)


if __name__ == '__main__':
    main()
