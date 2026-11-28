#!/usr/bin/env python3
"""Verify the emissions-monitor framework chain against the raw ROM bytes (rule-7 checks).

Re-reads every literal-pool word, instruction word, ROM threshold/float, table
descriptor and peripheral symbol cited by

  * docs/subsystem-logic/emissions_monitor_framework_report.md
  * data/labels/60E15120_N3J1E/emissions_monitor_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/emissions_monitor_framework/rawbin_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_emissions_monitor_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_emissions_monitor_chain.py --write   # refresh the log

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the
sign-extended low half of a RAM address (0x8fd8 -> 0xffff8fd8).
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
       / 'emissions_monitor_framework' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address-or-symbol, expected, description)
# kinds: w16 instruction/pool word, w32 pool dword, f32 float bits, desc2/desc3 table descriptor, sym symbols.tsv name->address
CHECKS: list[tuple[str, object, int | str, str]] = [
    # --- task table 0x4990 (19 x 16-byte records {param,stack,entry,mask}) ----
    ('w32', 0x4990 + 8 * 16 + 8, 0x0000648E, 'task[8] entry 0x648e'),
    ('w32', 0x4990 + 11 * 16 + 8, 0x00006584, 'task[11] entry 0x6584'),
    ('w32', 0x4990 + 13 * 16 + 8, 0x000065B2, 'task[13] entry 0x65b2'),
    # --- call pools: task bodies -> batches -------------------------------------
    ('w32', 0x66B8, 0x000117AC, '0x6584 jsr pool 0x66b8 = 0x117ac (slow_task_batch_main)'),
    ('w32', 0x66D8, 0x000118D0, '0x65b2 jsr pool 0x66d8 = 0x118d0 (dtc_fault_service_batch)'),
    ('w32', 0x119F0, 0x000390FC, '0x117ac jsr pool 0x119f0 = 0x390fc (slow_monitor_eval_batch)'),
    ('w32', 0x39480, 0x00043E64, '0x390fc jsr pool 0x39480 = 0x43e64 (catalyst_efficiency_evaluate)'),
    # --- DTC id -> slot -> code tables ------------------------------------------
    ('w16', 0x7DF42 + 2 * 0x2C, 0x2B, 'id2slot[0x2c] = slot 0x2b'),
    ('w16', 0x7E560 + 2 * 0x2B, 0x0420, 'slot 0x2b code = 0x0420 (P0420)'),
    ('w16', 0x7DF42 + 2 * 0x2D, 0x2C, 'id2slot[0x2d] = slot 0x2c'),
    ('w16', 0x7E560 + 2 * 0x2C, 0x0441, 'slot 0x2c code = 0x0441 (P0441)'),
    ('w16', 0x7DF42 + 2 * 0x2E, 0x2D, 'id2slot[0x2e] = slot 0x2d'),
    ('w16', 0x7E560 + 2 * 0x2D, 0x0442, 'slot 0x2d code = 0x0442 (P0442)'),
    ('w16', 0x7DF42 + 2 * 0x2F, 0x2E, 'id2slot[0x2f] = slot 0x2e'),
    ('w16', 0x7E560 + 2 * 0x2E, 0x0443, 'slot 0x2e code = 0x0443 (P0443)'),
    ('w16', 0x7DF42 + 2 * 0x30, 0x2F, 'id2slot[0x30] = slot 0x2f'),
    ('w16', 0x7E560 + 2 * 0x2F, 0x0446, 'slot 0x2f code = 0x0446 (P0446)'),
    ('w16', 0x7DF42 + 2 * 0x31, 0x30, 'id2slot[0x31] = slot 0x30'),
    ('w16', 0x7E560 + 2 * 0x30, 0x0455, 'slot 0x30 code = 0x0455 (P0455)'),
    ('w16', 0x7DF42 + 2 * 0x32, 0x31, 'id2slot[0x32] = slot 0x31'),
    ('w16', 0x7E560 + 2 * 0x31, 0x0456, 'slot 0x31 code = 0x0456 (P0456)'),
    ('w16', 0x7DF42 + 2 * 0x59, 0x53, 'id2slot[0x59] = slot 0x53'),
    ('w16', 0x7E560 + 2 * 0x53, 0x2096, 'slot 0x53 code = 0x2096 (P2096)'),
    ('w16', 0x7DF42 + 2 * 0x5A, 0x54, 'id2slot[0x5a] = slot 0x54'),
    ('w16', 0x7E560 + 2 * 0x54, 0x2097, 'slot 0x54 code = 0x2097 (P2097)'),
    # --- dtc_set_fault delay-slot ids (mov #imm,r4 after jsr to 0x5fd38/0x5fd3c) -
    ('w16', 0x4434C, 0xE42C, '0x43e64 jsr 0x4434a (0x410b jsr @r1) delay slot mov #0x2c,r4 (P0420)'),
    ('w16', 0x4439E, 0xE42C, '0x43e64 jsr 0x4439c delay slot mov #0x2c,r4 (P0420)'),
    ('w16', 0x4A864, 0xE459, '0x4a84e delay slot mov #0x59,r4 (P2096)'),
    ('w16', 0x4A8B4, 0xE459, '0x4a84e delay slot mov #0x59,r4 (P2096)'),
    ('w16', 0x4A8C6, 0xE45A, '0x4a84e delay slot mov #0x5a,r4 (P2097)'),
    ('w16', 0x4A8DC, 0xE45A, '0x4a84e delay slot mov #0x5a,r4 (P2097)'),
    ('w16', 0x3B160, 0xE42F, '0x3b1b2 delay slot mov #0x2f,r4 (P0443)'),
    ('w16', 0x3B198, 0xE42F, '0x3b1b2 delay slot mov #0x2f,r4 (P0443)'),
    ('w16', 0x3B1C4, 0xE42F, '0x3b1b2 delay slot mov #0x2f,r4 (P0443)'),
    ('w16', 0x3B1D8, 0xE42F, '0x3b1b2 delay slot mov #0x2f,r4 (P0443)'),
    ('w16', 0x51270, 0xE432, 'EVAP evaluator delay slot mov #0x32,r4 (P0456)'),
    ('w16', 0x5129A, 0xE432, 'EVAP evaluator delay slot mov #0x32,r4 (P0456)'),
    ('w16', 0x502BC, 0xE431, 'EVAP evaluator delay slot mov #0x31,r4 (P0455)'),
    ('w16', 0x502E8, 0xE431, 'EVAP evaluator delay slot mov #0x31,r4 (P0455)'),
    ('w16', 0x50A84, 0xE431, 'EVAP evaluator delay slot mov #0x31,r4 (P0455)'),
    ('w16', 0x50536, 0xE42E, 'EVAP evaluator delay slot mov #0x2e,r4 (P0442)'),
    ('w16', 0x5057A, 0xE42E, 'EVAP evaluator delay slot mov #0x2e,r4 (P0442)'),
    ('w16', 0x50974, 0xE42E, 'EVAP evaluator delay slot mov #0x2e,r4 (P0442)'),
    ('w16', 0x52460, 0xE430, 'EVAP evaluator delay slot mov #0x30,r4 (P0446)'),
    ('w16', 0x51814, 0xE42D, 'EVAP evaluator delay slot mov #0x2d,r4 (P0441)'),
    ('w16', 0x51968, 0xE42D, 'EVAP evaluator delay slot mov #0x2d,r4 (P0441)'),
    # --- PID 01 path: jump table + byte encoders --------------------------------
    ('w32', 0x54E34, 0x0005EA08, '0x54d90 table base pool 0x54e34 = 0x5ea08'),
    ('w32', 0x5EA0C, 0x00054DD2, 'PID 0x01 record @0x5ea0c handler = 0x54dd2'),
    ('w32', 0x553A8, 0x0005FA74, '0x55278 count func pool 0x553a8 = 0x5fa74'),
    ('w32', 0x553AC, 0x0003DB54, '0x55278/0x552ac cell reader pool 0x553ac = 0x3db54'),
    ('w16', 0x5538E, 0x8FD8, '0x55278 MIL cell pool 0x5538e = 0xffff8fd8'),
    ('w16', 0x55390, 0x0080, '0x55278 MIL bit pool 0x55390 = 0x0080'),
    ('w16', 0x55392, 0xD288, '0x552a0 byte B pool 0x55392 = 0xffffd288'),
    ('w16', 0x55394, 0xD289, '0x552a6 byte C pool 0x55394 = 0xffffd289'),
    ('w16', 0x55396, 0x8FC4, '0x552ac cell pool 0x55396 = 0xffff8fc4 (bit0)'),
    ('w16', 0x55398, 0x8FD0, '0x552ac cell pool 0x55398 = 0xffff8fd0 (bit2)'),
    ('w16', 0x5539A, 0x8FC0, '0x552ac cell pool 0x5539a = 0xffff8fc0 (bit3)'),
    ('w16', 0x5539C, 0x8FC8, '0x552ac cell pool 0x5539c = 0xffff8fc8 (bit5)'),
    ('w16', 0x5539E, 0x8FDE, '0x552ac cell pool 0x5539e = 0xffff8fde (bit6)'),
    # --- checksummed-cell primitive + readiness writers ---------------------------
    ('w16', 0x3DF84, 0xC63C, '0x3de68 flag pool 0x3df84 = 0xffffc63c'),
    ('w32', 0x3DD98, 0x00003920, '0x3db54 SR-mask helper pool 0x3dd98 = 0x3920'),
    ('w32', 0x3DD9C, 0x0003DE68, '0x3db54 change-dispatch pool 0x3dd9c = 0x3de68'),
    ('w32', 0x3DDA0, 0x00003934, '0x3db54 SR-restore pool 0x3dda0 = 0x3934 ref_setSR'),
    ('w16', 0x5A12A, 0xD288, '0x5a020 write pool 0x5a12a = 0xffffd288'),
    ('w16', 0x5A12C, 0xCD0C, '0x5a020/0x5a0a2 status pool 0x5a12c = 0xffffcd0c'),
    ('w16', 0x5A12E, 0xD289, '0x5a0a2 write pool 0x5a12e = 0xffffd289'),
    # --- purge PWM path -----------------------------------------------------------
    ('w16', 0x57FC, 0xF4C4, '0x567a GR4B pool 0x57fc = 0xfffff4c4 (low half)'),
    ('f32', 0x25194, 65536.0, '0x25120 PWM scale 65536.0 at pool 0x25194'),
    ('f32', 0x2518C, 100.0, '0x25120 duty percent 100.0 at pool 0x2518c'),
    # --- FTP ADC scale, PA11 feedback sense, purge DTC sites ----------------------
    ('f32', 0x4E894, 0.0048828125, '0x4e802 ADC scale 0x3ba00000 @pool 0x4e894 = 5/1024 per count'),
    ('w16', 0x4E810, 0x4209, '0x4e802 >>6 part 1: shlr2 r2 at 0x4e810'),
    ('w16', 0x4E812, 0x4209, '0x4e802 >>6 part 2: shlr2 r2 at 0x4e812'),
    ('w16', 0x4E814, 0x4209, '0x4e802 >>6 part 3: shlr2 r2 at 0x4e814'),
    ('w16', 0x3AF5E, 0xF726, 'PA11 sense word pool 0x3af5e = 0xfffff726 (0x3ae50/0x3ae70)'),
    ('w16', 0x3AF60, 0x0800, 'PA11 mask 0x800 (word pool 0x3af60)'),
    ('w16', 0x3AE58, 0x9282, '0x3ae50 loads the PA11 mask (ld.w @(0x3af60,pc),r2)'),
    ('w16', 0x3AE78, 0x9272, '0x3ae70 loads the PA11 mask (ld.w @(0x3af60,pc),r2)'),
    ('w32', 0x3B1EC, 0x00066A00, 'purge status query pool 0x3b1ec = 0x66a00 ref_getFaultStatus__'),
    ('w32', 0x3B1F0, 0x0005FD38, 'purge set-fault pool 0x3b1f0 = 0x5fd38'),
    ('w16', 0x3B160, 0xE42F, 'id 0x2f in the 0x66a00 delay slot 0x3b160'),
    ('w16', 0x3B1C4, 0xE42F, 'id 0x2f in the 0x5fd38 delay slot 0x3b1c4'),
    ('w16', 0x7ABE0, 0xFAFA, '0x3b02c debounce threshold 250/250 (bytes 0x7abe0/0x7abe1)'),
    ('w16', 0x552C4, 0xEE01, 'byte D bit0 (cell 0xffff8fc4) sets 0x01'),
    ('w16', 0x552D4, 0x7E04, 'byte D bit2 (cell 0xffff8fd0) sets 0x04'),
    ('w16', 0x552E4, 0x7E08, 'byte D bit3 (cell 0xffff8fc0) sets 0x08'),
    ('w16', 0x552F4, 0x7E20, 'byte D bit5 (cell 0xffff8fc8) sets 0x20'),
    ('w16', 0x55304, 0x7E40, 'byte D bit6 (cell 0xffff8fde) sets 0x40'),
    ('w16', 0x5530E, 0x2E29, 'byte D masks with byte C (and r2,r14)'),
    # --- 0x541f0 dispatch: DTC id in the set-fault delay slots --------------------
    ('w16', 0x5421C, 0xE42D, '0x541f0 -> dtc_set_fault_x0(0x2d, 2)'),
    ('w16', 0x5422E, 0xE42E, '0x541f0 -> dtc_set_fault_x0(0x2e, 1)'),
    ('w16', 0x54244, 0xE42E, '0x541f0 -> dtc_set_fault_x0(0x2e, 2)'),
    ('w16', 0x54256, 0xE430, '0x541f0 -> dtc_set_fault_x0(0x30, 1)'),
    ('w16', 0x5426C, 0xE430, '0x541f0 -> dtc_set_fault_x0(0x30, 2)'),
    ('w16', 0x5427E, 0xE431, '0x541f0 -> dtc_set_fault_x0(0x31, 1)'),
    ('w16', 0x54294, 0xE431, '0x541f0 -> dtc_set_fault_x0(0x31, 2)'),
    ('w16', 0x542A6, 0xE432, '0x541f0 -> dtc_set_fault_x0(0x32, 1)'),
    ('w16', 0x542BC, 0xE432, '0x541f0 -> dtc_set_fault_x0(0x32, 2)'),
    ('w16', 0x542CE, 0xE477, '0x541f0 -> dtc_set_fault_x0(0x77, P2404)'),
    # --- evaluators query the DTC status instead of setting the fault -------------
    ('w32', 0x66BF8, 0xFFFFD930, 'ref_getFaultStatus__ 0x66a00 reads 0xffffd930 (status bits)'),
    # --- catalyst monitor constants ----------------------------------------------
    ('w16', 0x7BC8C, 0x03AA, '0x43e64 window 938 counts (u16 pool 0x7bc8c)'),
    ('w16', 0x7BC80, 0x001F, '0x43c08 lambda-stable 31 counts (u16 pool 0x7bc80)'),
    ('w16', 0x7BC84, 0x0026, '0x43c08 arm delay 38 counts (u16 pool 0x7bc84)'),
    ('w16', 0x7BC86, 0xF424, '0x43e64 counter saturate 62500 (u16 pool 0x7bc86)'),
    ('w16', 0x7BC8A, 0x0002, '0x43e64 amplitude every 2 runs (u16 pool 0x7bc8a)'),
    ('w16', 0x7BC88, 0x009C, '0x43e64 grace 156 counts (u16 pool 0x7bc88)'),
    ('w16', 0x7BC7E, 0x0139, '0x43b2c dwell 313 counts (u16 pool 0x7bc7e)'),
    ('f32', 0x7BC90, 70.0, '0x43c08 coolant >= 70.0 (f32 pool 0x7bc90)'),
    ('f32', 0x7BC94, 400.0, '0x43c08 cat temp low 400.0 (f32 pool 0x7bc94)'),
    ('f32', 0x7BC98, 1200.0, '0x43c08 cat temp high 1200.0 (f32 pool 0x7bc98)'),
    ('f32', 0x7BC9C, 0.0996, '0x43c08 lambda error 0.0996 (f32 pool 0x7bc9c)'),
    ('f32', 0x7BCA4, 50.0, '0x43c08 steady dRPM 50.0 (f32 pool 0x7bca4)'),
    ('f32', 0x7BCA8, 0.05, '0x43c08 steady dLoad 0.05 (f32 pool 0x7bca8)'),
    ('f32', 0x7BCAC, 0.42, '0x43c08 trim bound 0.42 (f32 pool 0x7bcac)'),
    ('f32', 0x7BCB0, 0.25, '0x43e64 filter k 0.25 (f32 pool 0x7bcb0)'),
    ('f32', 0x7BCB4, 0.4, '0x43e64 front amplitude cap 0.4 (f32 pool 0x7bcb4)'),
    ('f32', 0x7BCB8, 1000.0, '0x43e64 front amplitude limit 1000.0 (f32 pool 0x7bcb8)'),
    ('f32', 0x7BCC0, 1.0, '0x43e64 rear amplitude cap 1.0 (f32 pool 0x7bcc0)'),
    ('f32', 0x7BCC4, 2500.0, '0x43e64 rear amplitude limit 2500.0 (f32 pool 0x7bcc4)'),
    ('f32', 0x7BCC8, 100000.0, '0x43e64 mean accumulator cap 100000.0 (f32 pool 0x7bcc8)'),
    ('f32', 0x7CA60, -0.034, '0x4a3fc lean threshold -0.034 (f32 pool 0x7ca60)'),
    ('f32', 0x7CA64, 0.034, '0x4a5aa rich threshold +0.034 (f32 pool 0x7ca64)'),
    ('w16', 0x7CA42, 0x01D5, '0x4a3fc recovery 469 counts (u16 pool 0x7ca42)'),
    ('w16', 0x7CA46, 0x0138, '0x4a3fc latch 312 counts (u16 pool 0x7ca46)'),
    # --- table descriptors ----------------------------------------------------------
    ('desc2', 0x6B978, (5, 0, 0x7BD04, 0x7BD18), 'tbl 0x6b978 2D catalyst ratio threshold (data all 1.0)'),
    ('desc3', 0x6B998, (9, 9, 0x7BDC8, 0x7BDEC, 0x7BE10, 0), 'tbl 0x6b998 3D rear/front scale (data all 24.0)'),
    ('desc2', 0x6B96C, (7, 0, 0x7BCCC, 0x7BCE8), 'tbl 0x6b96c 2D window floor (data all 0.0)'),
    ('desc3', 0x6B984, (9, 9, 0x7BD2C, 0x7BD50, 0x7BD74, 0), 'tbl 0x6b984 3D catalyst load/rpm window (raw-u8 data, 128 in 36 mid cells)'),
    ('desc3', 0x6A1FC, (16, 15, 0x73080, 0x730C0, 0x730FC, 8), 'tbl 0x6a1fc 3D purge flow target (u16)'),
    ('desc2', 0x6A1B0, (16, 8, 0x72F3C, 0x72F7C), 'tbl 0x6a1b0 2D purge flow MRP scale (u16)'),
    ('desc3', 0x6A1E0, (9, 9, 0x72FE4, 0x73008, 0x7302C, 4), 'tbl 0x6a1e0 3D purge flow load/rpm (u8)'),
    ('desc2', 0x6B3F0, (8, 8, 0x7D688, 0x7D6A8), 'tbl 0x6b3f0 2D FTP battery compensation (u16)'),
    ('desc2', 0x6B4B0, (9, 0, 0x7D8E8, 0x7D90C), 'tbl 0x6b4b0 2D EVAP test duration x fuel level'),
    ('desc2', 0x6B4D0, (9, 4, 0x7D988, 0x7D9AC), 'tbl 0x6b4d0 2D P0456 threshold (u8)'),
    ('desc2', 0x6B4E4, (16, 8, 0x7D9B8, 0x7D9F8), 'tbl 0x6b4e4 2D purge pressure threshold (u16)'),
    ('desc2', 0x6B4F8, (9, 8, 0x7DA18, 0x7DA3C), 'tbl 0x6b4f8 2D leak threshold A x fuel level (u16)'),
    ('desc2', 0x6B50C, (9, 8, 0x7DA50, 0x7DA74), 'tbl 0x6b50c 2D leak threshold B x fuel level (u16)'),
    ('desc2', 0x6B520, (9, 0, 0x7DA88, 0x7DAAC), 'tbl 0x6b520 2D P0456 time threshold (f32)'),
    ('desc2', 0x6B52C, (9, 0, 0x7DAC0, 0x7DAE4), 'tbl 0x6b52c 2D P0456 rate threshold (f32)'),
    ('desc2', 0x6B5C0, (9, 0, 0x7DD3C, 0x7DD60), 'tbl 0x6b5c0 2D P0456 aux threshold (f32)'),
    ('desc2', 0x6BAC8, (5, 0, 0x7CA68, 0x7CA7C), 'tbl 0x6bac8 2D post-cat trim threshold A x time'),
    ('desc2', 0x6BAD4, (5, 0, 0x7CA90, 0x7CAA4), 'tbl 0x6bad4 2D post-cat trim threshold B x time'),
    # --- peripheral symbols -----------------------------------------------------------
    ('sym', 'ATUII_GR4B_W', 0xFFFFF4C4, 'symbols.tsv ATUII_GR4B_W = 0xfffff4c4 (purge PWM compare)'),
    ('sym', 'ATUII_TCNT4_W', 0xFFFFF4C0, 'symbols.tsv ATUII_TCNT4_W = 0xfffff4c0'),
    ('sym', 'ATUII_TIOR4A_B', 0xFFFFF4CB, 'symbols.tsv ATUII_TIOR4A_B = 0xfffff4cb'),
    ('sym', 'PADR_W', 0xFFFFF726, 'symbols.tsv PADR_W = 0xfffff726 (PA11/TIO4D purge feedback, bit 0x800)'),
    # --- folded-back label symbols ------------------------------------------------------
    ('sym', 'catalyst_efficiency_evaluate', 0x00043E64, 'symbols.tsv catalyst_efficiency_evaluate = 0x43e64'),
    ('sym', 'evap_dtc_dispatch', 0x000541F0, 'symbols.tsv evap_dtc_dispatch = 0x541f0'),
    ('sym', 'evap_monitor_eval_batch', 0x0003957C, 'symbols.tsv evap_monitor_eval_batch = 0x3957c'),
    ('sym', 'slow_monitor_eval_batch', 0x000390FC, 'symbols.tsv slow_monitor_eval_batch = 0x390fc'),
    ('sym', 'FUN_00054d90', 0x00054D90, 'symbols.tsv FUN_00054d90 = 0x54d90 (Mode 01 PID dispatcher, address-only: thunk 0x54d24 derives from the FUN_ stem)'),
    ('sym', 'pid01_byte0_mil_dtc_count', 0x00055278, 'symbols.tsv pid01_byte0_mil_dtc_count = 0x55278'),
    ('sym', 'pid01_byte3_readiness_incomplete', 0x000552AC, 'symbols.tsv pid01_byte3_readiness_incomplete = 0x552ac'),
    ('sym', 'readiness_supported_byte_update', 0x0005A020, 'symbols.tsv readiness_supported_byte_update = 0x5a020'),
    ('sym', 'readiness_mask_byte_update', 0x0005A0A2, 'symbols.tsv readiness_mask_byte_update = 0x5a0a2'),
    ('sym', 'dtc_clear_begin', 0x00055992, 'symbols.tsv dtc_clear_begin = 0x55992'),
    ('sym', 'checksum_cell_change_dispatch', 0x0003DE68, 'symbols.tsv checksum_cell_change_dispatch = 0x3de68'),
    ('sym', 'post_cat_trim_dtc_set', 0x0004A84E, 'symbols.tsv post_cat_trim_dtc_set = 0x4a84e'),
    ('sym', 'purge_circuit_dtc_set', 0x0003B1B2, 'symbols.tsv purge_circuit_dtc_set = 0x3b1b2'),
    ('sym', 'evap_pressure_frontend_batch', 0x00038E12, 'symbols.tsv evap_pressure_frontend_batch = 0x38e12'),
    ('sym', 'purge_pwm_duty_write', 0x00025120, 'symbols.tsv purge_pwm_duty_write = 0x25120'),
    ('sym', 'atu_ch4_pwm_isr', 0x0000567A, 'symbols.tsv atu_ch4_pwm_isr = 0x567a'),
    ('sym', 'evap_test_start', 0x0004FB54, 'symbols.tsv evap_test_start = 0x4fb54'),
    ('sym', 'ftp_adc_to_volts', 0x0004E802, 'symbols.tsv ftp_adc_to_volts = 0x4e802'),
    ('sym', 'fuel_level_window_flags', 0x0004E692, 'symbols.tsv fuel_level_window_flags = 0x4e692'),
    ('sym', 'candidate_purge_enable_calc', 0x00021D8A, 'symbols.tsv candidate_purge_enable_calc = 0x21d8a'),
    ('sym', 'candidate_purge_flow_target_calc', 0x00021C14, 'symbols.tsv candidate_purge_flow_target_calc = 0x21c14'),
    ('sym', 'readiness_supported_byte_ffffd288', 0xFFFFD288, 'symbols.tsv readiness_supported_byte_ffffd288'),
    ('sym', 'mil_status_cell_ffff8fd8', 0xFFFF8FD8, 'symbols.tsv mil_status_cell_ffff8fd8'),
    ('sym', 'catalyst_test_done_latch_ffffcacc', 0xFFFFCACC, 'symbols.tsv catalyst_test_done_latch_ffffcacc'),
    ('sym', 'adc_an9_raw_ffff9ef6', 0xFFFF9EF6, 'symbols.tsv adc_an9_raw_ffff9ef6'),
    ('sym', 'pwm_ch4_duty_ffff9f3c', 0xFFFF9F3C, 'symbols.tsv pwm_ch4_duty_ffff9f3c'),
    ('sym', 'evap_p0455_pending_ffffd042', 0xFFFFD042, 'symbols.tsv evap_p0455_pending_ffffd042'),
]


def main(argv: list[str]) -> int:
    data = ROM.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    assert sha == ROM_SHA256, 'ROM hash changed: %s' % sha

    syms = {}
    with SYMBOLS.open(newline='', encoding='utf-8', errors='surrogateescape') as fh:
        for row in csv.DictReader(fh, delimiter='\t'):
            syms[row['name']] = int(row['address'], 16)

    lines = ['emissions monitor framework chain raw-bin re-verification',
             'rom 60E15120_N3J1E sha256 %s' % sha,
             '']
    passed = failed = 0
    for kind, addr, exp, desc in CHECKS:
        if kind == 'w16':
            got = struct.unpack('>H', data[addr:addr + 2])[0]
        elif kind == 'w32':
            got = struct.unpack('>I', data[addr:addr + 4])[0]
        elif kind == 'f32':
            got = struct.unpack('>f', data[addr:addr + 4])[0]
            ok = abs(got - float(exp)) <= 1e-4 * max(1.0, abs(float(exp)))
            lines.append('%s %-58s 0x%08x = %r (want %r)' % ('PASS' if ok else 'FAIL', desc, addr, got, exp))
            passed, failed = (passed + 1, failed) if ok else (passed, failed + 1)
            continue
        elif kind == 'desc2':
            n, typ, _res, ax, da = struct.unpack('>HBBII', data[addr:addr + 12])
            got = (n, typ, ax, da)
        elif kind == 'desc3':
            nx, ny, ax, ay, da, typ = struct.unpack('>HHIIIB', data[addr:addr + 17])
            got = (nx, ny, ax, ay, da, typ)
        elif kind == 'sym':
            got = syms.get(str(addr))
        else:
            raise ValueError(kind)
        ok = got == exp
        addr_s = addr if isinstance(addr, int) else 0
        lines.append('%s %-58s 0x%08x = %s (want %s)' % ('PASS' if ok else 'FAIL', desc, addr_s, got, exp))
        passed, failed = (passed + 1, failed) if ok else (passed, failed + 1)

    lines += ['', 'checks %d passed %d failed %d' % (len(CHECKS), passed, failed)]
    text = '\n'.join(lines) + '\n'
    if '--write' in argv:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(text, encoding='utf-8', newline='\r\n')
    print(text)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
