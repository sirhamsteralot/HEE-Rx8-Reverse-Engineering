#!/usr/bin/env python3
"""Append reviewed fuel-level / fuel-gauge-sender aliases to the curated TSVs (idempotent).

Covers the fuel level subsystem of the reference ROM 60E15120_N3J1E:

  * input path: CAN 0x430 (mailbox 36 / HCAN1, 7 data bytes, descriptor
    0x4e23c, buffer 0xffffbff8) -> can430_rx_main 0x32d24 -> can430_rx_unpack
    0x32d4e (shadow 0xffffc003-0xffffc009) -> fuel_level_bytes_activate 0x32d7c
    (active bytes 0xffffc000-0xffffc002) -> freshness 0x32d96/0x32da0
    (counter 0xffffbfff, cal byte ROM[0x6c183] = 0x10) -> comm-timeout check
    0xdf6a (flag 0xffffa403, DTC id 0x81 -> slot 0x77 -> code 0xc155);
  * scaling/filter: fuel_level_raw_to_percent 0x4e60a (0xffffcf8c =
    raw * 0.390625, mova pool 0x4e6fc = 0x3ec80000), snap 0x4e5f0, filter +
    E2RAM store 0x4e622 (gain = 1 - f32 ROM[0x7d4f8] = 0.99219, snap 1e-5,
    cell 0xffff867c via 0x3dcd0), window flags 0x4e692 (15/85 % with 0.3921
    hysteresis on 0xffffcf94/0xffffcf95);
  * OBD export: obd_pid2f_fuel_level_byte 0x5a2f4 -> RAM 0xffffd287, read by
    diag_read_d287 0x5562c (Mode 01 PID 0x2F) and diag22_pid002f_ram_d287_raw
    0x56ad2 (UDS 22 002F);
  * fault monitors (task[13] batch 0x3957c, init in 0x38a18, pacing in
    0x39ca8, accumulator in 0x38dca): range 0x3b6a0, sender-A circuit
    0x3b9ea / sender-B 0x3bd60 (P0462 ids 0x34/0x35, P0463 ids 0x36/0x37),
    P0461 plausibility 0x3bbc4 + set_fault 0x3bf3c/0x3bf68 (id 0x33),
    aggregates 0x3bc86/0x3bd20, pacing 0x3b854, min/max 0x3b906,
    consumed-fuel accumulator 0x3b7e8.

DTC id -> slot -> OBD code (id2slot u16 @ 0x7df42, code u16 @ 0x7e560,
ROM-verified): 0x33->0x32->P0461, 0x34->0x33->P0462, 0x35->0x33->P0462,
0x36->0x34->P0463, 0x37->0x34->P0463, 0x81->0x77->0xc155.

Writes data/labels/60E15120_N3J1E/fuel_level_labels.json.

Runs after review_emissions_monitor_labels.py and before
annotate_source_review.py in rebuild.sh.
"""

from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'fuel_level'


FUNCTIONS = [
    # address, alias, confidence, evidence
    ("00032d24", "can430_rx_main", "high",
     "CAN 0x430 RX handler (was inherited ref_CAN430RX_Main): jsr 0x9890 (can_rx_copy_mailbox_to_buffer, pool 0x32ddc) with r4 = pool 0x32dd8 = 0x4e23c, the mailbox descriptor (ROM bytes 00000430 01240700 ffffbff8 01000000: id 0x430, +4=0x01 receive, +5=0x24 mailbox 36 = HCAN1, +6=0x07 DLC 7, +8=0xffffbff8 buffer); on r0==0 (extu.b/tst at 0x32d2e-0x32d30) jsr 0xe048 (pool 0x32de0), bsr 0x32d4e (unpack, at 0x32d3c), bsr 0x32d7c (activate, at 0x32d40), bra 0x32d96 (freshness reload, at 0x32d44). Called from can_rx_main_key_gated 0xdbf6 (pool 0xdca8), itself from ref_CANHandler 0x2a266."),
    ("00032d4e", "can430_rx_unpack", "high",
     "Copies CAN 0x430 buffer 0xffffbff8..0xffffbffe (pool 0x32de4 = 0xffffbff8, mov.b @(0x1..0x6,r4) at 0x32d58-0x32d74) into shadow cells 0xffffc003..0xffffc009 (pools 0x32de8/0x32dec/0x32df0/0x32df4/0x32df8/0x32dfc/0x32e00). Called from 0x32d24 (bsr at 0x32d3c). Was inherited ref_can430rx_unpack."),
    ("00032d7c", "fuel_level_bytes_activate", "high",
     "Copies shadow 0xffffc003/0xffffc004/0xffffc005 (pools 0x32de8/0x32dec/0x32df0) to the active fuel-level bytes 0xffffc000/0xffffc001/0xffffc002 (mov.w pools 0x32dca/0x32dcc/0x32dce = 0xc000/0xc001/0xc002, stores at 0x32d82/0x32d8a/0x32d94). Called from 0x32d24 (bsr at 0x32d40)."),
    ("00032d96", "can430_rx_freshness_reload", "high",
     "Loads freshness counter 0xffffbfff (mov.w pool 0x32dd0 = 0xbfff) with the calibration byte ROM[0x6c183] = 0x10 (mov.l pool 0x32e04 = 0x0006c183; mov.b @r3,r2 at 0x32d9a; mov.b r2,@r1 at 0x32d9e). Tail-called from 0x32d24 (bra at 0x32d44) on every received 0x430 frame."),
    ("00032da0", "can430_rx_freshness_countdown", "high",
     "Per CAN-RX pass (called from 0x2a30e <- task[11] 0x117ac): if 0xffffa400 > 0 (mov.w pool 0x32dd2 = 0xa400, cmp/pl at 0x32da8) reload 0xffffbfff (pool 0x32dd0) with ROM[0x6c183] = 0x10 (pool 0x32e04); else decrement 0xffffbfff while non-zero (tst at 0x32dba, bt/s 0x32dc6)."),
    ("0000df6a", "can430_comm_timeout_check", "medium",
     "While engine_running 0xffffaa68 == 1 (pool 0xe016, cmp/eq at 0xdf72) and engine_stopped_latch 0xffffb578 != 1 (pool 0xe018): if freshness counter 0xffffbfff == 0 (pool 0xe022, tst at 0xdf8a) and no stored fault id 0x81 (mov.w pool 0xe024 = 0x0081; jsr ref_getFaultStatus__ 0x66a00 pool 0xe034) then 0xffffa403 = 1 (pool 0xe026), else 0xffffa403 = 0. id 0x81 -> slot 0x77 -> code 0xc155 (u16 @0x7df42+0x81*2, code @0x7e560+0x77*2). 0xffffa403 also read by 0x547ee. Called from 0x2a30e."),
    ("0005a2f4", "obd_pid2f_fuel_level_byte", "high",
     "Computes OBD PID 0x2F byte 0xffffd287 (mov.w pool 0x5a340 = 0xd287): if 0xffffc000 == 0xff (pool 0x5a342 = 0x00ff, cmp/eq r3,r5 at 0x5a306) and (0xffffc001 >= 0x80 (ROM byte 0x7ab7d via pool 0x5a360, cmp/ge at 0x5a314) or 0xffffc002 >= 0x80 (ROM byte 0x7ab83 via pool 0x5a364, cmp/ge at 0x5a322)) -> 0xff (ROM byte 0x7deea via pool 0x5a368, store at 0x5a32e); else if c000 == 0xff and (c001 < 0x80 or c002 < 0x80) -> 0 (pool 0x5a3aa = 0x00ff path); else d287 = c000 * 0xff >> 8. Called from dtc_fault_service_batch 0x118d0; read by 0x5562c/0x56ad2."),
    ("0004e5f0", "fuel_level_percent_snap", "high",
     "10-byte body: 0xffffcf90 = 0xffffcf8c (mov.w pool 0x4e6e2 = 0xcf8c -> r3, fmov.s @r3,fr3 at 0x4e5f2; mov.w pool 0x4e6e4 = 0xcf90 -> r2; rts; fmov.s fr3,@r2 at 0x4e5f8). Filter bypass used at init. Called from init batch 0x38a18 <- 0x1102a <- ref_mainInit__ 0x61a8."),
    ("0004e60a", "fuel_level_raw_to_percent", "high",
     "0xffffcf8c = rx8_decode_u8_affine 0x2500 (pool 0x4e700, jsr at 0x4e616) with scale fr4 = f32 0x3ec80000 = 0.390625 (mova pool 0x4e6fc, fmov.s @r0,fr4 at 0x4e610), offset fr5 = 0.0 (fldi0 at 0x4e60a), raw r4 = 0xffffc000 (mov.w pool 0x4e6e8 = 0xc000, mov.b @r3,r4 delay slot 0x4e618); result stored to 0xffffcf8c (mov.w pool 0x4e6e2 = 0xcf8c, fmov.s fr0,@r1 delay slot 0x4e620). Called from 0x38a18 (init) and 0x3957c (task[13] periodic)."),
    ("0004e622", "fuel_level_filter_and_store", "high",
     "Filter + E2RAM store: r13 = 0x11edc() (ref_getKnownBooleanValue__, pool 0x4e704, jsr at 0x4e62a); if 0xffffd1ad == 1 (pool 0x4e6ea, cmp/eq at 0x4e63a) snap cf90 = cf8c (fmov.s @r2,fr4 / @r14 paths 0x4e63e-0x4e642), else jsr 0x23b0 (pool 0x4e710) with fr4 = 0xffffcf8c (pool 0x4e6e2), fr5 = 0xffffcf90 (pool 0x4e6e4 -> r14), gain fr6 = 1 - coef where coef = f32 ROM[0x7d4f8] = 0.99219 (pool 0x4e708), snap fr7 = 1e-5 (mova pool 0x4e70c = 0x3727c5ac); result -> 0xffffcf90. Then if (0xffffcfb5 & 0x80) == 0 (pool 0x4e6ec, tst 0x80 at 0x4e65c) && r13 == 1 && 0xffffcf96 == 1 (pool 0x4e714): jsr 0x3dcd0 (ref_updateMemoryAtAddress_float_VAL_ADDR, pool 0x4e6f8) with r4 = 0x867c (pool 0x4e6e6 -> cell 0xffff867c) storing cf90; finally 0xffffcf96 = r13 (mov.b r13,@r2 at 0x4e688). Called from 0x3957c."),
    ("0004e692", "fuel_level_window_flags", "high",
     "EVAP enable window on the E2RAM fuel level cell 0xffff867c (read via 0x3dc22, pool 0x4e718, default 0): 0xffffcf94 = 1 when level >= 15.0 (f32 ROM[0x7d6bc], pool 0x4e71c; fcmp/gt at 0x4e6a6), cleared below 15.0 - 0.3921 (f32 ROM[0x7d6c8], pool 0x4e720; fcmp/gt at 0x4e6b6); 0xffffcf95 = 1 when level >= 85.0 (ROM[0x7d6c0], pool 0x4e724), cleared below 85.0 - 0.3921 (ROM[0x7d6cc], pool 0x4e728). Stores at 0x4e6ae/0x4e6bc/0x4e6cc/0x4e6da. Called from 0x3957c."),
    ("0003b564", "fuel_level_debounce_tick", "high",
     "22-byte body: if 0xffffc58f != 0 decrement it (pool for 0xffffc58f at 0x3b57a region; cmp/pl + add -1). Called first in the 0x3957c monitor section."),
    ("0003b614", "fuel_level_monitor_state_init", "high",
     "Init of the monitor state (called from init batch 0x38a18): 0xffffc5a4 = ROM[0x7ab80] = 0x1b (pool 0x3b714), 0xffffc5a5 = ROM[0x7ab7f] = 0x06 (pool 0x3b718), 0xffffc59c = 0xffffc5a0 = 0xffffcf8c (pools 0x3b6f8/0x3b6fc), 0xffffc5a6 = 0xffffc5a7 = ROM[0x7ab81] = 0x02 (pool 0x3b71c), 0xffffc5a8 = 0xffffc5a9 = ROM[0x7ab7e] = 0x27 (pool 0x3b71c/0x3b720), 0xffffc5aa = 0xffffc5ab = ROM[0x7ab84] = 0x27 (pool 0x3b724)."),
    ("0003b6a0", "fuel_level_range_check", "high",
     "Reads E2RAM cell 0xffff867c via 0x3dc22 (pool 0x3b734, r4 = 0x867c pool 0x3b712), default 0: 0xffffc5bf = 1 when level >= 100.0 (f32 ROM[0x7aba4], pool 0x3b738) else 0 below 100.0 - 0.1 (f32 ROM[0x7abac], pool 0x3b740); 0xffffc5c0 = 1 when level >= 0.0 else 0 below -0.1 (f32 ROM[0x7aba8]/0x7abb0, pools 0x3b744/0x3b748); 0xffffc5ac = c5c0 && !c5bf (in-range). When 0xffffd1c5 == 1 (pool 0x3b82c): reset E2RAM cells 0xffff86ec = 0, 0xffff86f4 = 100.0 (mova pool 0x3b848 = 0x42c80000), 0xffff86fc = 0 via 0x3dcd0 (pool 0x3b84c); else when c5ac: 0xffff86f4 = min(86f4, 0xffffcf90), 0xffff86fc = max(86fc, cf90) (0x3dc22 calls). Called from 0x3957c."),
    ("0003b7e8", "fuel_consumed_accumulate", "medium",
     "Was inherited misnomer ref_setFuelingRequestPointer: if 0xffffc5ac == 1 (pool 0x3b828) && 0xffffb0ca == 0 (pool 0x3b834) && 0xffffa914 == 0 (pool 0x3b836): 0xffff86ec (pool 0x3b82e) = read(0x3dc22, pool 0x3b850) + 0xffffbeb0 fuel_volume_final (pool 0x3b838), stored via 0x3dcd0 (pool 0x3b84c). Called from 0x38dca <- 0x11ba4 <- ref_engineControlTASK 0x661e."),
    ("0003b854", "fuel_level_pacing_counters", "high",
     "Pacing counters for the P0461 check: if 0xffffd1c5 (pool 0x3b948), 0xffffd1ad (pool 0x3b94a), 0xffffc5b1 (pool 0x3b94c) or 0xffffc5bd (pool 0x3b94e) == 1 -> 0xffffc5a4 = ROM[0x7ab80] = 0x1b (pool 0x3b964), 0xffffc5a5 = ROM[0x7ab7f] = 0x06 (pool 0x3b960); else compute span = 0xffffc5a0 - 0xffffc59c (pools 0x3b952/0x3b950, fsub at 0x3b89e) against 200.0 (f32 ROM[0x7ab9c], pool 0x3b968, fcmp/gt at 0x3b8a2); 0xffffc5a4 = 0x1b on the common path; 0xffffc5a5 = 0x06 while engine_running_timer 0xffffa424 <= 0x320 (w16 ROM[0x7ab8a], pool 0x3b96c, cmp/hi at 0x3b8b2) and vehicle speed 0xffffbbb4 <= 0 (pool 0x3b958, fcmp/gt at 0x3b8d6), else decremented by 0xff (pool 0x3b956, add at 0x3b8ca). Called from 0x39ca8 <- 0x11b08 <- task[15] 0x65da."),
    ("0003b906", "fuel_level_minmax_track", "high",
     "Tracks min 0xffffc59c / max 0xffffc5a0 of 0xffffcf8c (pools 0x3b95a/0x3b950/0x3b952/0x3b95c/0x3b95e): slew-limited by 0.0625 (f32 ROM[0x7aba0], pool 0x3ba8c) via 0x23f4 rx8_min_float (pool 0x3ba90) with 2-pass debounce counters 0xffffc5a6/c5a7 (init ROM[0x7ab81] = 0x02, pool 0x3b974); resets both to cf8c when 0xffffd1c5 or 0xffffd1ad == 1 (pools 0x3b948/0x3b94a). Called from 0x39ca8."),
    ("0003b9ea", "fuel_level_sender_a_fault_check", "high",
     "Sender-A (CAN 0x430 byte 1, 0xffffc001) circuit monitor: when 0xffffc000 == 0xff (pools 0x3ba76 = 0xc000, 0x3ba72 = 0x00ff, cmp/eq at 0x3ba16): 0xffffc5ad = c001 < 0x80 (ROM[0x7ab7d] via pool 0x3ba9c, cmp/ge at 0x3ba24), 0xffffc5ae = c001 > 0x80 (ROM[0x7ab7c] via pool 0x3ba98, cmp/gt at 0x3ba36). When 0xffffd1c5 == 1 (pool 0x3ba84): re-arm 0xffffc5a8/c5a9 = 0x27 = 39 (ROM[0x7ab7e] via pool 0x3baa0) and clear flags. Else if battery 0xffffb590 (pool 0x3ba74) outside [11.0, 16.0] (f32 ROM[0x7ab94]/[0x7ab98], pools 0x3bbb0/0x3bbb4) or 0xffffd1ad == 1 (pool 0x3bba6): re-arm counters. Else if c000 == 0xff: low branch (c5ad): if c5a8 == 0 and no stored fault id 0x34 (jsr 0x66a00 pool 0x3bbb8) -> 0xffffc5af = 1, else c5a8--; high branch (c5ae): id 0x36 (pool 0x3bbbc) -> 0xffffc5b0 = 1 else c5a9--. Else (c000 valid): re-arm, and if c001 is exactly 0x80-bounded band with no faults 0x34/0x36 -> 0xffffc5b2 = 1, c5af = c5b0 = 0, c5b1 = 0; finally if c5af || c5b0 -> 0xffffc5b1 = 1, c5b2 = 0. Called from 0x3957c."),
    ("0003bd60", "fuel_level_sender_b_fault_check", "high",
     "Sender-B (CAN 0x430 byte 2, 0xffffc002, pool 0x3bdfc) circuit monitor, same shape as 0x3b9ea: c000 == 0xff (pools 0x3bdfa/0x3bdfe) -> 0xffffc5b9 = c002 < 0x80 (ROM[0x7ab83] pool 0x3be14), 0xffffc5ba = c002 > 0x80 (ROM[0x7ab82] pool 0x3be10); battery gate 0xffffb590 (pool 0x3bdf8) in [11.0, 16.0] (pools 0x3bf28/0x3bf2c); fault ids 0x35 (pool 0x3bf30) and 0x37 (jsr 0x66a00 pool 0x3bf38) -> flags 0xffffc5bb/c5bc, aggregate 0xffffc5bd/c5be, debounce counters 0xffffc5aa/c5ab primed 0x27 (ROM[0x7ab84] pool 0x3be18). Called from 0x3957c."),
    ("0003bbc4", "fuel_level_p0461_plausibility_check", "high",
     "P0461 range/performance check: when 0xffff86ec (pool 0x3bcca, read via 0x3dc22 pool 0x3bcdc, default 0) >= 100000.0 (f32 ROM[0x7ab8c] via pool 0x3bce0, fcmp/gt at 0x3bbf8) and 0xffffc5b1 == 0 (pool 0x3bccc) and no stored fault id 0x33 (mov #0x33,r4 delay slot 0x3bc0c, jsr 0x66a00 pool 0x3bce4): compare 0xffff86fc (pool 0x3bcce, default 0) - 0xffff86f4 (pool 0x3bcd0, default 100.0 via mova pool 0x3bce8 = 0x42c80000) against -100.0 (f32 ROM[0x7ab90], pool 0x3bcec): if -100 <= diff -> 0xffffc5b4 = 1, c5b3 = 0 (when no fault), else 0xffffc5b3 = 1, c5b4 = 0; then if 0xffffc5ac == 1 (pool 0x3bcd2): reset 0xffff86ec = 0, 0xffff86f4 = 0xffff86fc = 0xffffcf90 (pool 0x3bcd4) via 0x3dcd0 (pool 0x3bcf0). Called from 0x3957c."),
    ("0003bc86", "fuel_level_fault_aggregate", "high",
     "Aggregates the monitor flags (called from 0x3957c): if 0xffffd1c5 == 1 (pool 0x3bcc8) -> 0xffffc5b5 = 0, 0xffffc5b6 = 0; else if none of 0xffffc5b1 (pool 0x3bcca)/0xffffc5bd (pool 0x3bcda)/0xffffc5b3 (pool 0x3bcda region) is set: return 0xffffc5b2, else 0xffffc5be, else 0xffffc5b4, else c5b5 = 0, c5b6 = 1; else 0xffffc5b5 = 1, 0xffffc5b6 = 0. Pools 0x3bcd6/0x3bcd8 for c5b5/c5b6."),
    ("0003bd20", "fuel_level_pacing_flags", "high",
     "Folds the pacing counters (called from 0x3957c): if 0xffffd1c5 == 1 (pool 0x3bdf2) -> 0xffffc5b7 = 0, 0xffffc5b8 = 0; else 0xffffc5b8 = (0xffffc5a5 == 0) (pool 0x3bdf4); if c5b8 -> 0xffffc5b7 = 0, elif 0xffffc5a4 == 0 (pool 0x3bdf6) -> 0xffffc5b7 = 1. Pools 0x3bdee/0x3bdf0 for c5b7/c5b8."),
    ("0003bf3c", "fuel_level_p0461_set_fault", "high",
     "Sets P0461 (id 0x33 -> slot 0x32 -> code 0x0461 via 0x7df42/0x7e560): if 0xffffc5b3 == 1 (pool 0x3c014) -> jmp 0x5fd38 (dtc_set_fault trampoline, pool 0x3c024) with r4 = 0x33 (mov #0x33 delay slot 0x3bf4e), r5 = 1; elif 0xffffc5b4 == 1 (pool 0x3c016) -> same with r5 = 2. Called from 0x3957c."),
    ("0003bf68", "fuel_level_circuit_set_fault", "high",
     "Sets the sender-circuit DTCs via 0x5fd38 (pool 0x3c024): 0xffffc5af -> id 0x34 x1 (mov #0x34 delay slot 0x3bf7e), 0xffffc5b2 -> id 0x34 x2 (pool 0x3c01a); 0xffffc5b0 -> id 0x36 x1 (mov #0x36 at 0x3bfa6); 0xffffc5bb -> id 0x35 x1 (mov #0x35 at 0x3bfce), 0xffffc5be -> id 0x35 x2 (pool 0x3c020); 0xffffc5bc -> id 0x37 x1. ids 0x34/0x35 -> slot 0x33 -> P0462 (low), 0x36/0x37 -> slot 0x34 -> P0463 (high). Called from 0x3957c."),
    ("0005562c", "diag_read_d287", "high",
     "Mode 01 PID 0x2F read: rts; mov.b @r3,r0 with r3 = 0xffffd287 (mov.w pool 0x5565e = 0xd287 at 0x5562c, load in delay slot 0x55630) returns the fuel-level byte; trailing clamp compares against 0x0100/0x00ff (pools 0x55660/0x55662, cmp/ge at 0x55640) and jsr 0x61d14 (pool 0x556a4)."),
    ("00056ad2", "diag22_pid002f_ram_d287_raw", "high",
     "UDS mode 22 PID 0x002F handler (dispatch record 0x5f208 -> 0x5f210): calls diag_read_d287 0x5562c (pool 0x56c40) and appends the returned byte via diag_append_u8."),
]

RAM = [
    # address, alias, type, reader, evidence
    ("ffffc000", "fuel_level_raw_u8", "uint8", "0004e60a",
     "Active fuel level byte (0-255) from CAN 0x430 byte 0: written by 0x32d7c from shadow 0xffffc003 (mov.w pool 0x32dca = 0xc000); scaled by 0x4e60a (cf8c = c000 * 0.390625, mova pool 0x4e6fc = 0x3ec80000, jsr 0x2500 pool 0x4e700); 0xff = invalid marker tested by 0x3b9ea/0x3bd60 (cmp/eq 0xff, pools 0x3ba72/0x3bdfe) and 0x5a2f4 (pool 0x5a342 = 0x00ff, cmp/eq at 0x5a306)."),
    ("ffffc001", "candidate_fuel_sender_a_raw", "uint8", "0003b9ea",
     "CAN 0x430 byte 1 (via shadow 0xffffc004, mov.w pool 0x32dcc = 0xc001): used as low/high reference when the level byte is 0xff -- c001 < 0x80 (ROM[0x7ab7d], cmp/ge at 0x3ba24) -> low (P0462, id 0x34), c001 > 0x80 (ROM[0x7ab7c], cmp/gt at 0x3ba36) -> high (P0463, id 0x36) in 0x3b9ea; also feeds 0x5a2f4 (pool 0x5a33c = 0xc001). Sender-rheostat meaning is unproven from firmware alone (candidate_)."),
    ("ffffc002", "candidate_fuel_sender_b_raw", "uint8", "0003bd60",
     "CAN 0x430 byte 2 (via shadow 0xffffc005, mov.w pool 0x32dce = 0xc002): same role as c001 in 0x3bd60 with ROM[0x7ab82]/[0x7ab83] thresholds and fault ids 0x35/0x37 (P0462/P0463); also feeds 0x5a2f4 (pool 0x5a33e = 0xc002). candidate_."),
    ("ffffc003", "can430_rx_shadow_byte0", "uint8", "00032d7c",
     "Shadow of CAN 0x430 buffer byte 0 (0xffffbff8): written by 0x32d4e (pool 0x32de8), copied to the active 0xffffc000 by 0x32d7c."),
    ("ffffc004", "can430_rx_shadow_byte1", "uint8", "00032d7c",
     "Shadow of CAN 0x430 buffer byte 1 (0xffffbff9): written by 0x32d4e (pool 0x32dec), copied to 0xffffc001 by 0x32d7c."),
    ("ffffc005", "can430_rx_shadow_byte2", "uint8", "00032d7c",
     "Shadow of CAN 0x430 buffer byte 2 (0xffffbffa): written by 0x32d4e (pool 0x32df0), copied to 0xffffc002 by 0x32d7c."),
    ("ffffcf8c", "fuel_level_percent_raw", "float32", "0004e60a",
     "Fuel level in % before filtering: 0x4e60a sets cf8c = rx8_decode_u8_affine(0x3ec80000, 0, 0xffffc000) = raw * 0.390625 (range 0-99.6); consumed by 0x4e5f0/0x4e622 (filter input, pools 0x4e6e2), min/max tracking 0x3b906/0x3b614 (pool 0x3b6f8/0x3b95a)."),
    ("ffffcf90", "fuel_level_percent_filtered", "float32", "0004e622",
     "Filtered fuel level %: 0x4e622 sets cf90 = cf8c when 0xffffd1ad == 1, else first-order filter via 0x23b0 (gain = 1 - 0.99219 ROM[0x7d4f8], snap 1e-5 pool 0x4e70c); 0x4e5f0 snaps at init (pools 0x4e6e2/0x4e6e4). Consumers: window flags 0x4e692, P0461 check 0x3bbc4, min/max E2RAM cells 0x3b6a0, misfire windows 0x26d70/0x4458a/0x44b16, EVAP leak tables via 0xffff867c."),
    ("ffffcf94", "fuel_level_ge15_flag", "uint8", "0004e692",
     "EVAP enable lower window flag: 1 when the E2RAM fuel level >= 15.0 % (f32 ROM[0x7d6bc], fcmp/gt at 0x4e6a6), cleared below 15.0 - 0.3921 = 14.608 (f32 ROM[0x7d6c8], fcmp/gt at 0x4e6b6); stores at 0x4e6ae/0x4e6bc; cell pool 0x4e6ee = 0xcf94."),
    ("ffffcf95", "fuel_level_ge85_flag", "uint8", "0004e692",
     "EVAP enable upper window flag: 1 when level >= 85.0 % (f32 ROM[0x7d6c0], fcmp/gt at 0x4e6c4), cleared below 84.608 (f32 ROM[0x7d6cc], fcmp/gt at 0x4e6d4); cell pool 0x4e6f0 = 0xcf95."),
    ("ffffcf96", "fuel_level_known_latch", "uint8", "0004e622",
     "Latch of the ref_getKnownBooleanValue__ 0x11edc result: stored each 0x4e622 pass (mov.b r13,@r2 at 0x4e688, pool 0x4e714 = 0xffffcf96); together with (0xffffcfb5 & 0x80) == 0 (tst 0x80 at 0x4e65c) it gates the E2RAM store of the filtered level."),
    ("ffffd287", "inferred_ram_d287_ffffd287", "uint8", "0005a2f4",
     "OBD PID 0x2F (fuel level input) byte: 0x5a2f4 sets d287 = c000*0xff>>8 normally; 0xff when c000 == 0xff and (c001 > 0x7f || c002 > 0x7f) (cmp/ge at 0x5a314/0x5a322 against ROM[0x7ab7d]/[0x7ab83], store of ROM[0x7deea] = 0xff at 0x5a32e); 0 when c000 == 0xff and (c001 < 0x80 || c002 < 0x80). Read by diag_read_d287 0x5562c (Mode 01 PID 0x2F) and diag22_pid002f_ram_d287_raw 0x56ad2 (UDS 22 002F)."),
    ("ffffbff8", "can430_rx_buffer", "uint8", "00032d4e",
     "CAN 0x430 mailbox 36 (HCAN1) data buffer, 7 bytes: descriptor 0x4e23c +8 = 0xffffbff8 (ROM bytes at 0x4e244), filled by can_rx_copy_mailbox_to_buffer 0x9890 (called from 0x32d24 with r4 = 0x4e23c, pool 0x32dd8), unpacked by 0x32d4e (pool 0x32de4)."),
    ("ffffbfff", "can430_rx_freshness_counter", "uint8", "00032d96",
     "Freshness countdown for CAN 0x430: reloaded with cal byte ROM[0x6c183] = 0x10 by 0x32d96 on each frame (and by 0x32da0 when 0xffffa400 > 0), decremented by 0x32da0 (pool 0x32dd0 = 0xbfff); 0xdf6a flags a comm timeout (0xffffa403) when it reaches 0 while the engine runs and no fault id 0x81 is stored."),
    ("ffff867c", "fuel_level_e2ram_cell", "float32", "0004e622",
     "E2RAM checksummed float cell holding the filtered fuel level %: written by 0x4e622 via 0x3dcd0 (r4 = 0x867c pool 0x4e6e6, jsr pool 0x4e6f8) when (0xffffcfb5 & 0x80) == 0 && known-bool == 1 && 0xffffcf96 == 1; read by 0x4e692 (pool 0x4e6e6), 0x3b6a0 (pool 0x3b712), 0x3bbc4, 0x52f44, 0x4fe9c and the EVAP leak-test threshold tables (0x6b404-0x6b4bc, 0x6b4b0...)."),
    ("ffff86ec", "fuel_consumed_accumulator", "float32", "0003b7e8",
     "E2RAM cell accumulating fuel_volume_final 0xffffbeb0 (0x3b7e8, when in-range 0xffffc5ac and !0xffffb0ca && !0xffffa914): when it reaches 100000.0 (f32 ROM[0x7ab8c]) the P0461 plausibility check 0x3bbc4 fires and the cell is reset to 0 (jsr 0x3dcd0 pool 0x3bcf0)."),
    ("ffff86f4", "fuel_level_window_min_e2ram", "float32", "0003b6a0",
     "E2RAM cell tracking the min of 0xffffcf90 since the last plausibility check (0x3b6a0: cf90 < 86f4 -> store, pool 0x3b82a region); default/reset value 100.0 (mova pool 0x3b848 = 0x42c80000); compared against 0xffff86fc in 0x3bbc4 (pool 0x3bcd0)."),
    ("ffff86fc", "fuel_level_window_max_e2ram", "float32", "0003b6a0",
     "E2RAM cell tracking the max of 0xffffcf90 since the last plausibility check (0x3b6a0: 86fc < cf90 -> store); default/reset 0; compared in 0x3bbc4 (pool 0x3bcce)."),
    ("ffffc58f", "fuel_level_debounce_counter", "uint8", "0003b564",
     "Single countdown ticked by 0x3b564 (decrement when non-zero) each 0x3957c pass; pool at 0x3b57a region."),
    ("ffffc59c", "fuel_level_tracked_min", "float32", "0003b906",
     "Running min of 0xffffcf8c, slew-limited to 0.0625/pass (f32 ROM[0x7aba0], pool 0x3ba8c) with 2-pass debounce 0xffffc5a6; init 0x3b614 pool 0x3b6fa."),
    ("ffffc5a0", "fuel_level_tracked_max", "float32", "0003b906",
     "Running max of 0xffffcf8c, slew-limited to 0.0625/pass with 2-pass debounce 0xffffc5a7; init 0x3b614 pool 0x3b6fc; span vs c59c compared against 200.0 in 0x3b854 (f32 ROM[0x7ab9c])."),
    ("ffffc5a4", "fuel_level_pace_counter_a", "uint8", "0003b854",
     "Pacing counter primed 0x1b = 27 (ROM[0x7ab80], pools 0x3b714/0x3b964) by 0x3b614/0x3b854; re-armed whenever d1c5/d1ad/c5b1/c5bd is set; folded into 0xffffc5b7 by 0x3bd20."),
    ("ffffc5a5", "fuel_level_pace_counter_b", "uint8", "0003b854",
     "Pacing counter primed 0x06 (ROM[0x7ab7f], pools 0x3b718/0x3b960); held at 6 while engine_running_timer 0xffffa424 <= 0x320 (w16 ROM[0x7ab8a]) and vehicle speed 0xffffbbb4 <= 0, else counts down; folded into 0xffffc5b8 by 0x3bd20."),
    ("ffffc5a6", "fuel_level_min_slew_counter", "uint8", "0003b906",
     "2-pass debounce counter for the min slew in 0x3b906; init 0x02 (ROM[0x7ab81], pool 0x3b71c), pool 0x3b95c."),
    ("ffffc5a7", "fuel_level_max_slew_counter", "uint8", "0003b906",
     "2-pass debounce counter for the max slew in 0x3b906; init 0x02, pool 0x3b95e."),
    ("ffffc5a8", "fuel_level_sender_a_debounce_lo", "uint8", "0003b9ea",
     "Sender-A low debounce counter, primed 0x27 = 39 (ROM[0x7ab7e], pools 0x3b71c/0x3baa0); counted down in 0x3b9ea while c000 == 0xff and battery 0xffffb590 in [11.0, 16.0] (f32 ROM[0x7ab94]/[0x7ab98]); pool 0x3ba80."),
    ("ffffc5a9", "fuel_level_sender_a_debounce_hi", "uint8", "0003b9ea",
     "Sender-A high debounce counter, primed 0x27 (ROM[0x7ab7e]); counted down in the c5ae branch of 0x3b9ea; pool 0x3ba7e."),
    ("ffffc5aa", "fuel_level_sender_b_debounce_lo", "uint8", "0003bd60",
     "Sender-B low debounce counter, primed 0x27 (ROM[0x7ab84], pool 0x3b724); counted down in 0x3bd60; pool 0x3be08."),
    ("ffffc5ab", "fuel_level_sender_b_debounce_hi", "uint8", "0003bd60",
     "Sender-B high debounce counter, primed 0x27; counted down in 0x3bd60; pool 0x3be06."),
    ("ffffc5ac", "fuel_level_in_range", "uint8", "0003b6a0",
     "1 when the E2RAM fuel level cell is in range (0xffffc5c0 && !0xffffc5bf, set in 0x3b6a0; pool 0x3b828): gates the consumed-fuel accumulation 0x3b7e8 and the E2RAM reset in 0x3bbc4."),
    ("ffffc5ad", "fuel_level_sender_a_low", "uint8", "0003b9ea",
     "c001 < 0x80 flag computed in 0x3b9ea when c000 == 0xff (ROM[0x7ab7d], cmp/ge at 0x3ba24); pool 0x3ba7c."),
    ("ffffc5ae", "fuel_level_sender_a_high", "uint8", "0003b9ea",
     "c001 > 0x80 flag computed in 0x3b9ea (ROM[0x7ab7c], cmp/gt at 0x3ba36); pool 0x3ba7a."),
    ("ffffc5af", "fuel_level_sender_a_low_fault", "uint8", "0003bf68",
     "Set by 0x3b9ea after the low debounce when no fault id 0x34 is stored; drives dtc_set_fault id 0x34 (P0462) in 0x3bf68 (mov #0x34 at 0x3bf7e); pool 0x3c018."),
    ("ffffc5b0", "fuel_level_sender_a_high_fault", "uint8", "0003bf68",
     "Set by 0x3b9ea after the high debounce when no fault id 0x36 is stored; drives dtc_set_fault id 0x36 (P0463) in 0x3bf68 (mov #0x36 at 0x3bfa6); pool 0x3c01c."),
    ("ffffc5b1", "fuel_level_circuit_fault_active", "uint8", "0003b9ea",
     "Aggregate set by 0x3b9ea when c5af || c5b0 (sender-A fault pending); also set by 0x3bd60 path (c5bb || c5bc); pool 0x3c01a region / 0x3ba68."),
    ("ffffc5b2", "fuel_level_circuit_in_band", "uint8", "0003b9ea",
     "Set by 0x3b9ea when c000 is valid and c001 sits in the 0x80 band with no stored faults 0x34/0x36; cleared on fault; pool 0x3ba6c."),
    ("ffffc5b3", "fuel_level_p0461_fault", "uint8", "0003bf3c",
     "Set by the P0461 plausibility check 0x3bbc4 when the window min/max comparison fails; drives dtc_set_fault id 0x33 (P0461) x1 in 0x3bf3c (pool 0x3c014); also read by 0x3bc86."),
    ("ffffc5b4", "fuel_level_p0461_ok", "uint8", "0003bf3c",
     "Set by 0x3bbc4 when the plausibility check passes; drives dtc_set_fault id 0x33 x2 in 0x3bf3c (pool 0x3c016)."),
    ("ffffc5b5", "fuel_level_fault_aggregate_a", "uint8", "0003bc86",
     "Aggregate output of 0x3bc86 (set when any monitor fault flag is active); pool 0x3bcd6."),
    ("ffffc5b6", "fuel_level_fault_aggregate_b", "uint8", "0003bc86",
     "Aggregate output of 0x3bc86 (set when no fault is active and the in-band flag returned); pool 0x3bcd8."),
    ("ffffc5b7", "fuel_level_pacing_flag_a", "uint8", "0003bd20",
     "Set by 0x3bd20 when pace counter 0xffffc5a4 reaches 0 (and c5a5 != 0); pool 0x3bdee."),
    ("ffffc5b8", "fuel_level_pacing_flag_b", "uint8", "0003bd20",
     "Set by 0x3bd20 when pace counter 0xffffc5a5 reaches 0; pool 0x3bdf0."),
    ("ffffc5b9", "fuel_level_sender_b_low", "uint8", "0003bd60",
     "c002 < 0x80 flag computed in 0x3bd60 when c000 == 0xff (ROM[0x7ab83], pool 0x3be14); pool 0x3be02."),
    ("ffffc5ba", "fuel_level_sender_b_high", "uint8", "0003bd60",
     "c002 > 0x80 flag computed in 0x3bd60 (ROM[0x7ab82], pool 0x3be10); pool 0x3be00."),
    ("ffffc5bb", "fuel_level_sender_b_low_fault", "uint8", "0003bf68",
     "Set by 0x3bd60 after the low debounce (fault id 0x35 -> P0462); drives dtc_set_fault id 0x35 in 0x3bf68 (mov #0x35 at 0x3bfce); pool 0x3c01e."),
    ("ffffc5bc", "fuel_level_sender_b_high_fault", "uint8", "0003bf68",
     "Set by 0x3bd60 after the high debounce (fault id 0x37 -> P0463); drives dtc_set_fault id 0x37 in 0x3bf68; pool 0x3c022."),
    ("ffffc5bd", "fuel_level_circuit_fault_active_b", "uint8", "0003bd60",
     "Aggregate set by 0x3bd60 when c5bb || c5bc; read by 0x3b854/0x3bc86; pool 0x3be0c."),
    ("ffffc5be", "fuel_level_circuit_in_band_b", "uint8", "0003bd60",
     "Set by 0x3bd60 when c002 is in the 0x80 band with no faults; pool 0x3bdea."),
    ("ffffc5bf", "fuel_level_full_flag", "uint8", "0003b6a0",
     "1 when the E2RAM fuel level >= 100.0 (f32 ROM[0x7aba4]), cleared below 100.0 - 0.1; set in 0x3b6a0 (pool 0x3b740); part of the in-range computation 0xffffc5ac."),
    ("ffffc5c0", "fuel_level_not_below_zero_flag", "uint8", "0003b6a0",
     "1 when the E2RAM fuel level >= 0.0, cleared below -0.1 (f32 ROM[0x7aba8]/[0x7abb0]); set in 0x3b6a0 (pool 0x3b74c); part of the in-range computation 0xffffc5ac."),
    ("ffffa403", "can430_comm_timeout_flag", "uint8", "0000df6a",
     "Set to 1 by 0xdf6a while the engine runs, the CAN 0x430 freshness counter 0xffffbfff == 0, and no fault id 0x81 (slot 0x77, code 0xc155) is stored; cleared otherwise (pools 0xe022/0xe024/0xe026); also read by 0x547ee."),
]


def read_rows(path, fields):
    """Return list of dicts; rows keep their raw line in '_raw' for byte-exact rewrite."""
    if not path.exists():
        return []
    with path.open(newline='', encoding='utf-8', errors='surrogateescape') as f:
        text = f.read()
    lines = text.split('\n')
    rows = []
    rdr = csv.DictReader(lines, delimiter='\t')
    for raw, row in zip(lines[1:], rdr):
        if raw == '' and all(v in (None, '') for v in row.values()):
            continue
        row = {k: (v if v is not None else '') for k, v in row.items()}
        row['_raw'] = raw
        rows.append(row)
    return rows


def write_rows(path, fields, rows):
    """Rewrite preserving untouched lines byte-exactly; rendered rows keep their EOL."""
    with path.open('w', newline='', encoding='utf-8', errors='surrogateescape') as f:
        f.write('\t'.join(fields) + '\n')
        for r in rows:
            raw = r.get('_raw')
            if raw is not None:
                f.write(raw + '\n')
            else:
                f.write('\t'.join(r.get(k, '') for k in fields) + r.get('_eol', '') + '\n')


def refresh_owned(rows, fields, owned):
    """Re-render the rows this generator owns when the table text changed."""
    changed = 0
    by_addr = {r['address']: r for r in rows}
    for a, *rest in owned:
        r = by_addr.get(a)
        if r is None:
            continue
        want = [a, *rest]
        if any(r.get(k, '') != v for k, v in zip(fields[1:], want[1:])):
            raw = r.get('_raw', '')
            r.update({k: v for k, v in zip(fields, want)})
            r['_raw'] = None
            r['_eol'] = '\r' if raw.endswith('\r') else ''
            changed += 1
    return changed


def main():
    index = {r['address'] for r in read_rows(b / 'decompiled/function_index.tsv',
                                             ['address', 'name', 'body_bytes', 'status', 'file'])}
    for a, alias, conf, ev in FUNCTIONS:
        assert a in index, 'function %s not in index' % a
    for a, alias, typ, reader, ev in RAM:
        assert list((b / 'decompiled/functions').glob(reader + '_*')), 'reader %s has no function file' % reader

    added_fn = added_ram = 0
    conflicts = []

    p = b / 'source_review/accepted_function_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'confidence', 'evidence'])
    existing = {r['address']: r for r in rows}
    owned_fn = []  # only rows this pass added/owns get refreshed; shared rows keep their owner's evidence
    for a, alias, conf, ev in FUNCTIONS:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('function %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'confidence': conf, 'evidence': ev, '_raw': None})
        owned_fn.append((a, alias, conf, ev))
        added_fn += 1
    fields_fn = ['address', 'alias', 'confidence', 'evidence']
    refreshed_fn = refresh_owned(rows, fields_fn, owned_fn)
    if not conflicts and (added_fn or refreshed_fn):
        write_rows(p, fields_fn, rows)

    p = b / 'source_review/accepted_ram_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'type', 'reader', 'evidence'])
    existing = {r['address']: r for r in rows}
    owned_ram = []
    for a, alias, typ, reader, ev in RAM:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('ram %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'type': typ, 'reader': reader, 'evidence': ev, '_raw': None})
        owned_ram.append((a, alias, typ, reader, ev))
        added_ram += 1
    fields_ram = ['address', 'alias', 'type', 'reader', 'evidence']
    refreshed_ram = refresh_owned(rows, fields_ram, owned_ram)
    if not conflicts and (added_ram or refreshed_ram):
        write_rows(p, fields_ram, rows)

    if conflicts:
        for c in conflicts:
            print('CONFLICT:', c, file=sys.stderr)
        raise SystemExit('alias conflicts; resolve before rerunning')

    vp = b / 'source_review/validation.json'
    val = json.loads(vp.read_text()) if vp.exists() else {
        'date': '', 'function_annotations': 0, 'ram_aliases': 0,
        'ghidra_database_updated': False, 'sources': []}
    val['function_annotations'] = len(read_rows(b / 'source_review/accepted_function_aliases.tsv',
                                                ['address', 'alias', 'confidence', 'evidence']))
    val['ram_aliases'] = len(read_rows(b / 'source_review/accepted_ram_aliases.tsv',
                                       ['address', 'alias', 'type', 'reader', 'evidence']))
    if BASIS not in val.get('sources', []):
        val.setdefault('sources', []).append(BASIS)
    vp.write_text(json.dumps(val, indent=2) + '\n', encoding='utf-8', errors='surrogateescape')

    record = {
        'date': '2026-12-04',
        'pass': BASIS,
        'basis': BASIS,
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1). Report: docs/subsystem-logic/fuel_level_report.md. Rule-7 re-verification: utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py -> docs/investigations/60E15120_N3J1E/reviews/fuel_level/rawbin_reverify_log.txt.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in FUNCTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in RAM},
        'rom_unchanged': True,
        'ghidra_database_updated': False,
    }
    (b / 'metadata/fuel_level_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'ram_rows_added': added_ram,
        'function_rows_refreshed': refreshed_fn,
        'ram_rows_refreshed': refreshed_ram,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
