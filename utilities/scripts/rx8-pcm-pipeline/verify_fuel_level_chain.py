#!/usr/bin/env python3
"""Verify the fuel level subsystem chain against the raw ROM bytes (rule-7 checks).

Re-reads every literal-pool word, instruction word, ROM threshold/float, DTC
table entry and CAN mailbox descriptor cited by

  * docs/subsystem-logic/fuel_level_report.md
  * data/labels/60E15120_N3J1E/fuel_level_labels.json

and writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/fuel_level/rawbin_reverify_log.txt

Usage (from the repo root):
  python utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py --write   # refresh the log

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the
sign-extended low half of a RAM address (0xc000 -> 0xffffc000).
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
       / 'fuel_level' / 'rawbin_reverify_log.txt')

ROM_SHA256 = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

# (kind, address-or-symbol, expected, description)
CHECKS: list[tuple[str, object, int | str, str]] = [
    # --- CAN 0x430 mailbox descriptor 0x4e23c --------------------------------
    ('w32', 0x4E23C, 0x00000430, 'CAN 0x430 descriptor 0x4e23c +0 = id 0x430'),
    ('byte', 0x4E240, 0x01, 'descriptor +4 = 0x01 (MBCR receive)'),
    ('byte', 0x4E241, 0x24, 'descriptor +5 = 0x24 (mailbox 36, HCAN1)'),
    ('byte', 0x4E242, 0x07, 'descriptor +6 = 0x07 (DLC 7)'),
    ('w32', 0x4E244, 0xFFFFBFF8, 'descriptor +8 = 0xffffbff8 (data buffer)'),
    # --- 0x32d24 can430_rx_main ----------------------------------------------
    ('w32', 0x32DD8, 0x0004E23C, '0x32d24 descriptor pool 0x32dd8 = 0x4e23c'),
    ('w32', 0x32DDC, 0x00009890, '0x32d24 mailbox-copy pool 0x32ddc = 0x9890 (can_rx_copy_mailbox_to_buffer)'),
    ('w32', 0x32DE0, 0x0000E048, '0x32d24 post-copy hook pool 0x32de0 = 0xe048'),
    ('w16', 0x32D30, 0x2008, '0x32d24 tst r0,r0 at 0x32d30 (success branch)'),
    # --- 0x32d4e can430_rx_unpack ---------------------------------------------
    ('w32', 0x32DE4, 0xFFFFBFF8, '0x32d4e source pool 0x32de4 = 0xffffbff8'),
    ('w32', 0x32DE8, 0xFFFFC003, '0x32d4e dest pool 0x32de8 = 0xffffc003'),
    ('w32', 0x32DEC, 0xFFFFC004, '0x32d4e dest pool 0x32dec = 0xffffc004'),
    ('w32', 0x32DF0, 0xFFFFC005, '0x32d4e dest pool 0x32df0 = 0xffffc005'),
    ('w32', 0x32DF4, 0xFFFFC006, '0x32d4e dest pool 0x32df4 = 0xffffc006'),
    ('w32', 0x32DF8, 0xFFFFC007, '0x32d4e dest pool 0x32df8 = 0xffffc007'),
    ('w32', 0x32DFC, 0xFFFFC008, '0x32d4e dest pool 0x32dfc = 0xffffc008'),
    ('w32', 0x32E00, 0xFFFFC009, '0x32d4e dest pool 0x32e00 = 0xffffc009'),
    # --- 0x32d7c fuel_level_bytes_activate ------------------------------------
    ('w16', 0x32DCA, 0xC000, '0x32d7c dest pool 0x32dca = 0xc000 (-> 0xffffc000)'),
    ('w16', 0x32DCC, 0xC001, '0x32d7c dest pool 0x32dcc = 0xc001 (-> 0xffffc001)'),
    ('w16', 0x32DCE, 0xC002, '0x32d7c dest pool 0x32dce = 0xc002 (-> 0xffffc002)'),
    # --- 0x32d96 / 0x32da0 freshness -------------------------------------------
    ('w16', 0x32DD0, 0xBFFF, 'freshness cell pool 0x32dd0 = 0xbfff (-> 0xffffbfff)'),
    ('w32', 0x32E04, 0x0006C183, 'freshness reload value pool 0x32e04 = 0x6c183 (cal byte)'),
    ('byte', 0x6C183, 0x10, 'cal byte ROM[0x6c183] = 0x10 (16 freshness ticks)'),
    ('w16', 0x32DD2, 0xA400, '0x32da0 enable-flag pool 0x32dd2 = 0xa400 (-> 0xffffa400)'),
    # --- 0xdf6a can430_comm_timeout_check -------------------------------------
    ('w16', 0xE016, 0xAA68, '0xdf6a engine-running pool 0xe016 = 0xaa68'),
    ('w16', 0xE018, 0xB578, '0xdf6a engine-stopped-latch pool 0xe018 = 0xb578'),
    ('w16', 0xE022, 0xBFFF, '0xdf6a freshness pool 0xe022 = 0xbfff'),
    ('w16', 0xE024, 0x0081, '0xdf6a fault-id pool 0xe024 = 0x0081'),
    ('w32', 0xE034, 0x00066A00, '0xdf6a getFaultStatus pool 0xe034 = 0x66a00'),
    ('w16', 0xE026, 0xA403, '0xdf6a output flag pool 0xe026 = 0xa403 (-> 0xffffa403)'),
    # --- 0x4e60a fuel_level_raw_to_percent -------------------------------------
    ('f32', 0x4E6FC, 0x3EC80000, '0x4e60a scale mova pool 0x4e6fc = 0.390625 (100/256)'),
    ('w16', 0x4E6E8, 0xC000, '0x4e60a raw cell pool 0x4e6e8 = 0xc000 (-> 0xffffc000)'),
    ('w32', 0x4E700, 0x00002500, '0x4e60a helper pool 0x4e700 = 0x2500 (rx8_decode_u8_affine)'),
    ('w16', 0x4E6E2, 0xCF8C, '0x4e60a dest pool 0x4e6e2 = 0xcf8c (-> 0xffffcf8c)'),
    ('w16', 0x4E60A, 0xF58D, '0x4e60a fldi0 fr5 (offset 0.0) at 0x4e60a'),
    ('w16', 0x4E616, 0x420B, '0x4e60a jsr @r2 at 0x4e616'),
    # --- 0x4e5f0 fuel_level_percent_snap (shares pools 0x4e6e2/0x4e6e4) --------
    ('w16', 0x4E6E4, 0xCF90, 'snap/filter dest pool 0x4e6e4 = 0xcf90 (-> 0xffffcf90)'),
    ('w16', 0x4E5F6, 0x000B, '0x4e5f0 rts at 0x4e5f6 with fmov.s fr3,@r2 delay slot 0x4e5f8'),
    # --- 0x4e622 fuel_level_filter_and_store -----------------------------------
    ('w32', 0x4E704, 0x00011EDC, '0x4e622 known-bool helper pool 0x4e704 = 0x11edc'),
    ('w16', 0x4E6EA, 0xD1AD, '0x4e622 diag-mode pool 0x4e6ea = 0xd1ad (-> 0xffffd1ad)'),
    ('w32', 0x4E708, 0x0007D4F8, '0x4e622 coef pool 0x4e708 = 0x7d4f8'),
    ('f32', 0x7D4F8, 0x3F7E002A, 'filter coef f32 ROM[0x7d4f8] = 0.99219 (gain 1-coef = 0.00781)'),
    ('f32', 0x4E70C, 0x3727C5AC, '0x4e622 snap mova pool 0x4e70c = 1e-5'),
    ('w32', 0x4E710, 0x000023B0, '0x4e622 filter helper pool 0x4e710 = 0x23b0 (rx8_first_order_filter)'),
    ('w16', 0x4E6EC, 0xCFB5, '0x4e622 gate pool 0x4e6ec = 0xcfb5 (-> 0xffffcfb5)'),
    ('w16', 0x4E65C, 0xC880, '0x4e622 tst 0x80,r0 at 0x4e65c (E2RAM-write gate bit)'),
    ('w32', 0x4E714, 0xFFFFCF96, '0x4e622 latch pool 0x4e714 = 0xffffcf96'),
    ('w16', 0x4E6E6, 0x867C, '0x4e622 E2RAM cell pool 0x4e6e6 = 0x867c (-> 0xffff867c)'),
    ('w32', 0x4E6F8, 0x0003DCD0, '0x4e622 store helper pool 0x4e6f8 = 0x3dcd0 (ref_updateMemoryAtAddress_float_VAL_ADDR)'),
    # --- 0x4e692 fuel_level_window_flags ---------------------------------------
    ('w32', 0x4E718, 0x0003DC22, '0x4e692 cell-read helper pool 0x4e718 = 0x3dc22'),
    ('w16', 0x4E6EE, 0xCF94, '0x4e692 flag pool 0x4e6ee = 0xcf94 (-> 0xffffcf94)'),
    ('w16', 0x4E6F0, 0xCF95, '0x4e692 flag pool 0x4e6f0 = 0xcf95 (-> 0xffffcf95)'),
    ('w32', 0x4E71C, 0x0007D6BC, '0x4e692 threshold pool 0x4e71c = 0x7d6bc'),
    ('f32', 0x7D6BC, 0x41700000, 'window lower threshold f32 ROM[0x7d6bc] = 15.0 %'),
    ('w32', 0x4E720, 0x0007D6C8, '0x4e692 hysteresis pool 0x4e720 = 0x7d6c8'),
    ('f32', 0x7D6C8, 0x3EC8C155, 'hysteresis f32 ROM[0x7d6c8] = 0.3921 (15-0.3921 = 14.608)'),
    ('w32', 0x4E724, 0x0007D6C0, '0x4e692 threshold pool 0x4e724 = 0x7d6c0'),
    ('f32', 0x7D6C0, 0x42AA0000, 'window upper threshold f32 ROM[0x7d6c0] = 85.0 %'),
    ('w32', 0x4E728, 0x0007D6CC, '0x4e692 hysteresis pool 0x4e728 = 0x7d6cc'),
    ('f32', 0x7D6CC, 0x3EC8C155, 'hysteresis f32 ROM[0x7d6cc] = 0.3921 (85-0.3921 = 84.608)'),
    ('w16', 0x4E6A6, 0xF545, '0x4e692 fcmp/gt fr4,fr5 (15.0 vs level) at 0x4e6a6'),
    # --- 0x5a2f4 obd_pid2f_fuel_level_byte --------------------------------------
    ('w16', 0x5A33A, 0xC000, '0x5a2f4 cell pool 0x5a33a = 0xc000'),
    ('w16', 0x5A33C, 0xC001, '0x5a2f4 cell pool 0x5a33c = 0xc001'),
    ('w16', 0x5A33E, 0xC002, '0x5a2f4 cell pool 0x5a33e = 0xc002'),
    ('w16', 0x5A342, 0x00FF, '0x5a2f4 invalid-marker pool 0x5a342 = 0x00ff'),
    ('w16', 0x5A340, 0xD287, '0x5a2f4 dest pool 0x5a340 = 0xd287 (-> 0xffffd287)'),
    ('w16', 0x5A306, 0x3530, '0x5a2f4 cmp/eq r3,r5 (c000 == 0xff) at 0x5a306'),
    ('w32', 0x5A360, 0x0007AB7D, '0x5a2f4 threshold pool 0x5a360 = 0x7ab7d'),
    ('w32', 0x5A364, 0x0007AB83, '0x5a2f4 threshold pool 0x5a364 = 0x7ab83'),
    ('w32', 0x5A368, 0x0007DEEA, '0x5a2f4 fault-value pool 0x5a368 = 0x7deea'),
    ('w16', 0x5A314, 0x3023, '0x5a2f4 cmp/ge r2,r0 (c001 >= 0x80) at 0x5a314'),
    ('w16', 0x5A322, 0x3023, '0x5a2f4 cmp/ge r2,r0 (c002 >= 0x80) at 0x5a322'),
    ('byte', 0x7AB7D, 0x80, 'ROM byte 0x7ab7d = 0x80 (sender-A threshold)'),
    ('byte', 0x7AB83, 0x80, 'ROM byte 0x7ab83 = 0x80 (sender-B threshold)'),
    ('byte', 0x7DEEA, 0xFF, 'ROM byte 0x7deea = 0xff (PID fault value)'),
    ('w16', 0x5A3AA, 0x00FF, '0x5a2f4 zero-value pool 0x5a3aa = 0x00ff'),
    # --- 0x5562c diag_read_d287 / 0x56ad2 ---------------------------------------
    ('w16', 0x5565E, 0xD287, '0x5562c cell pool 0x5565e = 0xd287'),
    ('w32', 0x556A4, 0x00061D14, '0x5562c helper pool 0x556a4 = 0x61d14'),
    ('w16', 0x55660, 0x0100, '0x5562c clamp pool 0x55660 = 0x0100'),
    ('w16', 0x55662, 0x00FF, '0x5562c clamp pool 0x55662 = 0x00ff'),
    ('w32', 0x56C40, 0x0005562C, '0x56ad2 callee pool 0x56c40 = 0x5562c'),
    # --- 0x3b614 fuel_level_monitor_state_init ----------------------------------
    ('w32', 0x3B714, 0x0007AB80, '0x3b614 pool 0x3b714 = 0x7ab80'),
    ('w32', 0x3B718, 0x0007AB7F, '0x3b614 pool 0x3b718 = 0x7ab7f'),
    ('w32', 0x3B71C, 0x0007AB81, '0x3b614 pool 0x3b71c = 0x7ab81'),
    ('w32', 0x3B720, 0x0007AB7E, '0x3b614 pool 0x3b720 = 0x7ab7e'),
    ('w32', 0x3B724, 0x0007AB84, '0x3b614 pool 0x3b724 = 0x7ab84'),
    ('byte', 0x7AB80, 0x1B, 'ROM byte 0x7ab80 = 0x1b (27, pace counter A prime)'),
    ('byte', 0x7AB7F, 0x06, 'ROM byte 0x7ab7f = 0x06 (6, pace counter B prime)'),
    ('byte', 0x7AB81, 0x02, 'ROM byte 0x7ab81 = 0x02 (2-pass slew debounce)'),
    ('byte', 0x7AB7E, 0x27, 'ROM byte 0x7ab7e = 0x27 (39, sender-A debounce prime)'),
    ('byte', 0x7AB84, 0x27, 'ROM byte 0x7ab84 = 0x27 (39, sender-B debounce prime)'),
    ('w16', 0x3B6F4, 0xC5A4, '0x3b614 cell pool 0x3b6f4 = 0xc5a4'),
    ('w16', 0x3B6F8, 0xCF8C, '0x3b614 min/max init from 0xffffcf8c, pool 0x3b6f8'),
    # --- 0x3b6a0 fuel_level_range_check ------------------------------------------
    ('w16', 0x3B712, 0x867C, '0x3b6a0 E2RAM cell pool 0x3b712 = 0x867c'),
    ('w32', 0x3B734, 0x0003DC22, '0x3b6a0 cell-read pool 0x3b734 = 0x3dc22'),
    ('w32', 0x3B738, 0x0007ABA4, '0x3b6a0 full threshold pool 0x3b738 = 0x7aba4'),
    ('f32', 0x7ABA4, 0x42C80000, 'full threshold f32 ROM[0x7aba4] = 100.0'),
    ('w32', 0x3B73C, 0x0007ABAC, '0x3b6a0 hysteresis pool 0x3b73c = 0x7abac'),
    ('f32', 0x7ABAC, 0x3DCCCCCD, 'range hysteresis f32 ROM[0x7abac] = 0.1'),
    ('w32', 0x3B740, 0xFFFFC5BF, '0x3b6a0 full-flag pool 0x3b740 = 0xffffc5bf'),
    ('w32', 0x3B74C, 0xFFFFC5C0, '0x3b6a0 low-flag pool 0x3b74c = 0xffffc5c0'),
    ('w16', 0x3B828, 0xC5AC, '0x3b6a0 in-range pool 0x3b828 = 0xc5ac'),
    ('f32', 0x3B848, 0x42C80000, '0x3b6a0 reset-default mova pool 0x3b848 = 100.0'),
    ('w32', 0x3B84C, 0x0003DCD0, '0x3b6a0 store helper pool 0x3b84c = 0x3dcd0'),
    ('w16', 0x3B82C, 0xD1C5, '0x3b6a0 dtc-clear pool 0x3b82c = 0xd1c5'),
    # --- 0x3b7e8 fuel_consumed_accumulate ----------------------------------------
    ('w16', 0x3B828, 0xC5AC, '0x3b7e8 gate pool 0x3b828 = 0xc5ac'),
    ('w16', 0x3B834, 0xB0CA, '0x3b7e8 gate pool 0x3b834 = 0xb0ca'),
    ('w16', 0x3B836, 0xA914, '0x3b7e8 gate pool 0x3b836 = 0xa914'),
    ('w16', 0x3B82E, 0x86EC, '0x3b7e8 accumulator pool 0x3b82e = 0x86ec (-> 0xffff86ec)'),
    ('w16', 0x3B838, 0xBEB0, '0x3b7e8 addend pool 0x3b838 = 0xbeb0 (fuel_volume_final)'),
    ('w32', 0x3B850, 0x0003DC22, '0x3b7e8 read pool 0x3b850 = 0x3dc22'),
    ('w32', 0x3B84C, 0x0003DCD0, '0x3b7e8 write pool 0x3b84c = 0x3dcd0'),
    # --- 0x3b854 fuel_level_pacing_counters ---------------------------------------
    ('w32', 0x3B960, 0x0007AB7F, '0x3b854 pool 0x3b960 = 0x7ab7f (prime 6)'),
    ('w32', 0x3B964, 0x0007AB80, '0x3b854 pool 0x3b964 = 0x7ab80 (prime 0x1b)'),
    ('w32', 0x3B968, 0x0007AB9C, '0x3b854 span-threshold pool 0x3b968 = 0x7ab9c'),
    ('f32', 0x7AB9C, 0x43480000, 'span threshold f32 ROM[0x7ab9c] = 200.0'),
    ('w16', 0x3B8A2, 0xF425, '0x3b854 fcmp/gt fr2,fr4 (200.0 vs max-min) at 0x3b8a2'),
    ('w32', 0x3B96C, 0x0007AB8A, '0x3b854 timer-threshold pool 0x3b96c = 0x7ab8a'),
    ('w16', 0x7AB8A, 0x0320, 'engine-running-timer threshold w16 ROM[0x7ab8a] = 0x320 (800)'),
    ('w16', 0x3B956, 0x00FF, '0x3b854 decrement pool 0x3b956 = 0x00ff'),
    ('w16', 0x3B958, 0xBBB4, '0x3b854 speed pool 0x3b958 = 0xbbb4'),
    ('w16', 0x3B954, 0xA424, '0x3b854 timer pool 0x3b954 = 0xa424'),
    # --- 0x3b906 fuel_level_minmax_track -------------------------------------------
    ('w16', 0x3B95A, 0xCF8C, '0x3b906 input pool 0x3b95a = 0xcf8c'),
    ('w32', 0x3BA8C, 0x0007ABA0, '0x3b906 slew pool 0x3ba8c = 0x7aba0'),
    ('f32', 0x7ABA0, 0x3D800000, 'min/max slew f32 ROM[0x7aba0] = 0.0625'),
    ('w32', 0x3BA90, 0x000023F4, '0x3b906 min-helper pool 0x3ba90 = 0x23f4 (rx8_min_float)'),
    # --- 0x3b9ea fuel_level_sender_a_fault_check -----------------------------------
    ('w16', 0x3BA74, 0xB590, '0x3b9ea battery pool 0x3ba74 = 0xb590'),
    ('w16', 0x3BA76, 0xC000, '0x3b9ea level pool 0x3ba76 = 0xc000'),
    ('w16', 0x3BA78, 0xC001, '0x3b9ea sender-A pool 0x3ba78 = 0xc001'),
    ('w16', 0x3BA72, 0x00FF, '0x3b9ea invalid pool 0x3ba72 = 0x00ff'),
    ('w16', 0x3BA16, 0x33A0, '0x3b9ea cmp/eq r10,r3 (c000 == 0xff) at 0x3ba16'),
    ('w32', 0x3BA98, 0x0007AB7C, '0x3b9ea hi-threshold pool 0x3ba98 = 0x7ab7c'),
    ('w32', 0x3BA9C, 0x0007AB7D, '0x3b9ea lo-threshold pool 0x3ba9c = 0x7ab7d'),
    ('w16', 0x3BA24, 0x3833, '0x3b9ea cmp/ge r3,r8 (c001 >= 0x80) at 0x3ba24'),
    ('w16', 0x3BA36, 0x3837, '0x3b9ea cmp/gt r3,r8 (c001 > 0x80) at 0x3ba36'),
    ('byte', 0x7AB7C, 0x80, 'ROM byte 0x7ab7c = 0x80 (hi threshold)'),
    ('w32', 0x3BAA0, 0x0007AB7E, '0x3b9ea debounce-prime pool 0x3baa0 = 0x7ab7e (0x27)'),
    ('w32', 0x3BBB0, 0x0007AB94, '0x3b9ea battery-lo pool 0x3bbb0 = 0x7ab94'),
    ('w32', 0x3BBB4, 0x0007AB98, '0x3b9ea battery-hi pool 0x3bbb4 = 0x7ab98'),
    ('f32', 0x7AB94, 0x41300000, 'battery low f32 ROM[0x7ab94] = 11.0 V'),
    ('f32', 0x7AB98, 0x41800000, 'battery high f32 ROM[0x7ab98] = 16.0 V'),
    ('w32', 0x3BBC0, 0x00066A00, '0x3b9ea getFaultStatus pool 0x3bbc0 = 0x66a00'),
    # --- 0x3bd60 fuel_level_sender_b_fault_check -----------------------------------
    ('w16', 0x3BDFA, 0xC000, '0x3bd60 level pool 0x3bdfa = 0xc000'),
    ('w16', 0x3BDFC, 0xC002, '0x3bd60 sender-B pool 0x3bdfc = 0xc002'),
    ('w32', 0x3BE10, 0x0007AB82, '0x3bd60 hi-threshold pool 0x3be10 = 0x7ab82'),
    ('w32', 0x3BE14, 0x0007AB83, '0x3bd60 lo-threshold pool 0x3be14 = 0x7ab83'),
    ('byte', 0x7AB82, 0x80, 'ROM byte 0x7ab82 = 0x80 (hi threshold B)'),
    ('w32', 0x3BE18, 0x0007AB84, '0x3bd60 debounce-prime pool 0x3be18 = 0x7ab84 (0x27)'),
    ('w32', 0x3BF38, 0x00066A00, '0x3bd60 getFaultStatus pool 0x3bf38 = 0x66a00'),
    # --- 0x3bbc4 fuel_level_p0461_plausibility_check -------------------------------
    ('w16', 0x3BCCA, 0x86EC, '0x3bbc4 accumulator pool 0x3bcca = 0x86ec'),
    ('w32', 0x3BCDC, 0x0003DC22, '0x3bbc4 read pool 0x3bcdc = 0x3dc22'),
    ('w32', 0x3BCE0, 0x0007AB8C, '0x3bbc4 trigger pool 0x3bce0 = 0x7ab8c'),
    ('f32', 0x7AB8C, 0x47C35000, 'P0461 trigger f32 ROM[0x7ab8c] = 100000.0'),
    ('w16', 0x3BBF8, 0xF305, '0x3bbc4 fcmp/gt fr0,fr3 (86ec vs 100000) at 0x3bbf8'),
    ('w16', 0x3BC0C, 0xE433, '0x3bbc4 mov #0x33,r4 (P0461 id) delay slot at 0x3bc0c'),
    ('w32', 0x3BCE4, 0x00066A00, '0x3bbc4 getFaultStatus pool 0x3bce4 = 0x66a00'),
    ('w16', 0x3BCCE, 0x86FC, '0x3bbc4 max-cell pool 0x3bcce = 0x86fc'),
    ('w16', 0x3BCD0, 0x86F4, '0x3bbc4 min-cell pool 0x3bcd0 = 0x86f4'),
    ('f32', 0x3BCE8, 0x42C80000, '0x3bbc4 min default mova pool 0x3bce8 = 100.0'),
    ('w32', 0x3BCEC, 0x0007AB90, '0x3bbc4 compare pool 0x3bcec = 0x7ab90'),
    ('f32', 0x7AB90, 0xC2C80000, 'P0461 compare f32 ROM[0x7ab90] = -100.0'),
    ('w16', 0x3BCD2, 0xC5AC, '0x3bbc4 in-range pool 0x3bcd2 = 0xc5ac'),
    ('w16', 0x3BCD4, 0xCF90, '0x3bbc4 reset-source pool 0x3bcd4 = 0xcf90'),
    ('w32', 0x3BCF0, 0x0003DCD0, '0x3bbc4 store pool 0x3bcf0 = 0x3dcd0'),
    # --- 0x3bf3c / 0x3bf68 set_fault ---------------------------------------------
    ('w32', 0x3C024, 0x0005FD38, 'set_fault trampoline pool 0x3c024 = 0x5fd38'),
    ('w16', 0x3BF4E, 0xE433, '0x3bf3c mov #0x33,r4 (P0461) delay slot at 0x3bf4e'),
    ('w16', 0x3BF7E, 0xE434, '0x3bf68 mov #0x34,r4 (P0462) delay slot at 0x3bf7e'),
    ('w16', 0x3BFA6, 0xE436, '0x3bf68 mov #0x36,r4 (P0463) delay slot at 0x3bfa6'),
    ('w16', 0x3BFCE, 0xE435, '0x3bf68 mov #0x35,r4 (P0462) delay slot at 0x3bfce'),
    ('w16', 0x3BFF6, 0xE437, '0x3bf68 mov #0x37,r4 (P0463) delay slot at 0x3bff6'),
    ('w16', 0x3C014, 0xC5B3, '0x3bf3c flag pool 0x3c014 = 0xc5b3'),
    ('w16', 0x3C016, 0xC5B4, '0x3bf3c flag pool 0x3c016 = 0xc5b4'),
    ('w16', 0x3C018, 0xC5AF, '0x3bf68 flag pool 0x3c018 = 0xc5af'),
    ('w16', 0x3C01A, 0xC5B2, '0x3bf68 flag pool 0x3c01a = 0xc5b2'),
    ('w16', 0x3C01C, 0xC5B0, '0x3bf68 flag pool 0x3c01c = 0xc5b0'),
    ('w16', 0x3C01E, 0xC5BB, '0x3bf68 flag pool 0x3c01e = 0xc5bb'),
    ('w16', 0x3C020, 0xC5BE, '0x3bf68 flag pool 0x3c020 = 0xc5be'),
    ('w16', 0x3C022, 0xC5BC, '0x3bf68 flag pool 0x3c022 = 0xc5bc'),
    # --- DTC id -> slot -> code tables -------------------------------------------
    ('w16', 0x7DFA8, 0x0032, 'id 0x33 (P0461) -> slot 0x32, id2slot table 0x7df42'),
    ('w16', 0x7DFAA, 0x0033, 'id 0x34 (P0462) -> slot 0x33'),
    ('w16', 0x7DFAC, 0x0033, 'id 0x35 (P0462) -> slot 0x33'),
    ('w16', 0x7DFAE, 0x0034, 'id 0x36 (P0463) -> slot 0x34'),
    ('w16', 0x7DFB0, 0x0034, 'id 0x37 (P0463) -> slot 0x34'),
    ('w16', 0x7E044, 0x0077, 'id 0x81 (comm timeout) -> slot 0x77'),
    ('w16', 0x7E5C4, 0x0461, 'slot 0x32 -> code 0x0461 (P0461), code table 0x7e560'),
    ('w16', 0x7E5C6, 0x0462, 'slot 0x33 -> code 0x0462 (P0462)'),
    ('w16', 0x7E5C8, 0x0463, 'slot 0x34 -> code 0x0463 (P0463)'),
    ('w16', 0x7E64E, 0xC155, 'slot 0x77 -> code 0xc155 (comm-lost code)'),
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
        elif kind == 'w32' or kind == 'f32':
            got = struct.unpack_from('>I', rom, target)[0]
        elif kind == 'byte':
            got = rom[target]
        elif kind == 'sym':
            got = symbols.get(target)
        else:  # pragma: no cover - table typo guard
            raise AssertionError(f'unknown check kind {kind}')
        ok = got == expected
        passed += ok
        if kind == 'f32' and ok:
            lines.append(f'PASS {desc} (f32 {struct.unpack(">f", struct.pack(">I", expected))[0]!r})')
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
