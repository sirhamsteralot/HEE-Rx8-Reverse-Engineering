#!/usr/bin/env python3
"""Append reviewed emissions-monitor / readiness-framework aliases to the curated TSVs (idempotent).

Covers the OBD emissions monitor framework and the two monitors beyond the
already-reported O2 / misfire monitors:

  * readiness / MIL framework: Mode 01 PID 0x01 encoder 0x54dd2 (bytes from
    0x55278 / 0x552a0 / 0x552a6 / 0x552ac), readiness byte writers 0x5a020 /
    0x5a0a2 (RAM 0xffffd288/0xffffd289 from status 0xffffcd0c), the
    checksummed-cell primitive (write 0x3dc70 = ref_updateMemoryAtAddress_8bit_ADDR_VAL,
    atomic read 0x3db54 = ref_readValue_8bit_ADDRESS_VAL, change dispatch
    0x3de68 -> flag 0xffffc63c), MIL cell 0xffff8fd8, clear path
    0x558ac -> 0x55992 (0xffffd1c5) -> 0x5fd84;
  * catalyst efficiency monitor P0420 (id 0x2c): evaluate 0x43e64, enable
    0x43c08 / 0x43b2c / 0x43ba6, hosted in the SR-masked slow batch 0x390fc
    (task[11] 0x6584 -> 0x117ac); post-catalyst fuel-trim monitor P2096/P2097
    (ids 0x59/0x5a): 0x4a1fa -> 0x4a356 -> 0x4a3fc / 0x4a5aa -> 0x4a770 ->
    0x4a7fa -> 0x4a84e;
  * EVAP monitor: tank-pressure front-end batch 0x38e12 (task[8] 0x648e ->
    0x114d0) with 0x4e802 / 0x4f444 / 0x4f510 / 0x4f59a; leak-test
    sequencing batch 0x3957c (dtc_fault_service_batch 0x118d0 <- task[13]
    0x65b2) with 0x4fb54, 0x50c8c, 0x50d98, 0x50018, 0x50b58, 0x5104a (P0456),
    0x50250 (P0455), 0x504e0 (P0442), 0x522bc / 0x5243a (P0446), 0x518c4 /
    0x517ce (P0441), 0x52476 (P2401/P2402 FTP plausibility), dispatched by
    0x541f0; purge circuit monitor P0443 (id 0x2f) 0x3b1b2 <- 0x38e12 with the
    PADR (PA11) sense in 0x3ae50/0x3ae70 and the debounce in 0x3b02c;
  * purge actuator: ref_evapRelated 0x21b8a (slow batch 0x117ac) ->
    0x21d8a (enable), 0x21c14 (flow target), duty 0xffffb2f0 ->
    0x25120 -> PWM struct 0xffff9f38/0xffff9f3c -> ATU-II ch4 ISR 0x567a
    (GR4B 0xfffff4c4, TIO4B/PA9).

DTC id -> slot -> OBD code (id2slot u16 @ 0x7df42, code u16 @ 0x7e560,
ROM-verified): 0x2c->0x2b->P0420, 0x2d->P0441, 0x2e->P0442, 0x2f->P0443,
0x30->P0446, 0x31->P0455, 0x32->P0456, 0x59->P2096, 0x5a->P2097.

Writes data/labels/60E15120_N3J1E/emissions_monitor_labels.json.

Runs after review_misfire_detection_labels.py and before
annotate_source_review.py in scripts/rebuild.sh.
"""

from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'emissions_monitor'


FUNCTIONS = [
    # address, alias, confidence, evidence
    ("00055278", "pid01_byte0_mil_dtc_count", "high",
     "PID 01 byte A: r14 = 0x5fa74() stored-DTC count (jsr pool @0x553a8 = 0x5fa74; clamps to 0x7f, word @0x5faf2); then jsr pool @0x553ac = 0x3db54 with r4 = [0x5538e] = 0xffff8fd8 (MIL cell), r5 = 0 (mov #0x0,r5 at 0x5528a); if result == 1 (cmp/eq at 0x5528e) OR word @0x55390 = 0x0080 into r14 (0x55294-0x55296). Byte A = 0x80 (MIL) | DTC count."),
    ("000552a0", "pid01_byte1_readiness_supported", "high",
     "PID 01 byte B thunk: mov.w @(0x55392,pc),r3 -> r3 = 0xffffd288; rts; mov.b @r3,r0 (delay slot 0x552a4). Returns RAM 0xffffd288."),
    ("000552a6", "pid01_byte2_readiness_mask", "high",
     "PID 01 byte C thunk: mov.w @(0x55394,pc),r2 -> r2 = 0xffffd289; rts; mov.b @r2,r0 (delay slot 0x552aa). Returns RAM 0xffffd289."),
    ("000552ac", "pid01_byte3_readiness_incomplete", "high",
     "PID 01 byte D: loops over 5 checksummed cells, pools 0x55396/0x55398/0x5539a/0x5539c/0x5539e = 0xffff8fc4 / 0xffff8fd0 / 0xffff8fc0 / 0xffff8fc8 / 0xffff8fde, each read via 0x3db54 (pool @0x553ac) with r5 = 0; when the read returns 0 the bit 0x01 / 0x04 / 0x08 / 0x20 / 0x40 is accumulated into r14 (0x552c4 mov #1,r14; 0x552d4 add 0x4; 0x552e4 add 0x8; 0x552f4 add 0x20; ...); result ANDed with byte @0xffffd289 (pool @0x55394). Bit set = monitor not complete."),
    ("0005a020", "readiness_supported_byte_update", "high",
     "Writes 0xffffd288 (pool @0x5a12a): 7 if 0xffffcd0c (pool @0x5a12c) has any of bits 0x40/0x20/0x10/0x08/0x04 set, else 6 if bit 0x80, else 0. Called from dtc_fault_service_batch 0x118d0 (jsr at 0x1190a) and boot init 0x1102a."),
    ("0005a0a2", "readiness_mask_byte_update", "high",
     "Writes 0xffffd289 (pool @0x5a12e): 0x6d if 0xffffcd0c & 0x60, else 0x69 if & 0x1c, else 0x68 if & 0x80, else 0. Same callers as 0x5a020 (jsr at 0x11910)."),
    ("0003de68", "checksum_cell_change_dispatch", "high",
     "8-byte body: mov.w @(0x3df84,pc),r2 -> r2 = 0xffffc63c (word @0x3df84 = 0xc63c sign-extended); mov #0x1,r3; rts; mov.b r3,@r2. Sets 0xffffc63c = 1 and returns 1; called by the atomic cell reader 0x3db54 (jsr pool @0x3dd9c) when byte@cell != ~byte@(cell+1)."),
    ("00055992", "dtc_clear_begin", "high",
     "Mode 04 / UDS 0x14 clear prologue: sets 0xffffd1c5 = 1 (DTC setting disabled), 0xffffd1c4 = 0x17 (countdown), byte @0xffffd1c9 = arg, then calls 0x5fd84 (RAM-zeroing chain 0x5ff30/0x6004a/0x601b2/0x6028c). Called from uds_service_14_clear_diagnostic_information 0x558ac."),
    ("000117ac", "slow_task_batch_main", "high",
     "task[11] body (entry 0x6584, task table 0x4990 rec[11]; jsr at 0x6588, pool @0x66b8 = 0x117ac): 32-call slow batch hosting FUN_000390fc (jsr at 0x1180a, pool @0x119f0 = 0x390fc), ref_evapRelated 0x21b8a (purge actuator), fueling_slow_task, fan_control_task, ref_acCompressorControlMain___ etc."),
    ("000390fc", "slow_monitor_eval_batch", "high",
     "634-byte SR-masked (0x3920/0x3934, mask 0x10) monitor evaluation batch in 4 sections, called from 0x117ac. Section 1 hosts the post-cat-trim chain (0x4a1fa, 0x4a356, 0x4a3fc, 0x4a5aa, 0x4a770, 0x4a7fa, 0x4a84e, jsr at 0x391f4); section 3 hosts the catalyst chain (0x3ec48, 0x3ec88, 0x3eefc, 0x3f11e, 0x3f210, 0x4220c, 0x42270, 0x4228e, 0x43b2c, 0x43ba6, 0x43c08, 0x43e64, jsr at 0x392d8, pool @0x39480 = 0x43e64)."),
    ("00043e64", "catalyst_efficiency_evaluate", "high",
     "P0420 evaluate (DTC id 0x2c -> slot 0x2b -> code 0x0420): filters front AFR word 0xffffaa6c -> 0xffffcad4 and rear O2 0xffffad20 -> 0xffffcae0 (k=0.25, jsr 0x23b0 at 0x43e94/0x43eac); accumulates front/rear amplitudes every 2nd run; per 938-count window (u16 @0x7bc8c = 0x3aa) computes time-weighted ratio cac4 = sum(caf0[i]*32*cb20[i])/(32*cb1c) (0x44296-0x442f4, helper 0x3db24); threshold cb50 = lookup_2d(0xffffc6ec, tbl 0x6b978, data all 1.0) at 0x4431a; fcmp/gt at 0x44326: ratio >= thr -> jsr 0x5fd38 at 0x4434a (delay slot 0x4434c mov #0x2c,r4, r5=1), ratio < thr -> jsr at 0x4439c (delay slot 0x4439e mov #0x2c,r4, r5=2). Sets 0xffffcacc = 1 (test-done) at 0x442fc."),
    ("00043c08", "catalyst_monitor_enable_calc", "high",
     "Catalyst monitor enable: computes cac8 = 1 only if P0420 not stored (getFaultStatus 0x66a00 with r4=0x2c, jsr at 0x43c7c), latch cb3a, closed-loop 0xffffb07d, coolant 0xffffa98c >= 70.0 (f32 @0x7bc90), cat temp 0xffffc648 in [400,1200) (f32 @0x7bc94/0x7bc98), |lambda err| < 0.0996 (f32 @0x7bc9c) for cb56 >= 31 (u16 @0x7bc80), speed >= 0, load/rpm window tbl 0x6b984 >= 128, steady state |dRPM| < 50, |dLoad| < 0.05, O2 monitor OK 0xffffc702, 0xffffcacc == 0, 0xffffd1c5 == 0; then cac9 = cac8 && cb58 >= 38 (u16 @0x7bc84) written to 0xffffcac9 at 0x43e1e/0x43e2a."),
    ("00043b2c", "catalyst_monitor_latch_calc", "medium",
     "Computes latch cb3a from 0xffffb0ca / 0xffffb07c (rear-O2 front-end flags) and a 313-count (u16 @0x7bc7e) dwell; called from 0x390fc section 3 before 0x43c08."),
    ("00043ba6", "catalyst_temp_steady_calc", "medium",
     "Reads catalyst temperature model 0xffffc648 into 0xffffcad0 and tracks delta rpm (0xffffcab8) / delta load (0xffffcabc); called from 0x390fc section 3 before 0x43c08."),
    ("0004a84e", "post_cat_trim_dtc_set", "high",
     "P2096/P2097 setter (ids 0x59/0x5a -> slots 0x53/0x54): jsr 0x5fd38 with mov #0x59,r4 in delay slots 0x4a864/0x4a8b4 and mov #0x5a,r4 in 0x4a8c6/0x4a8dc (r5 = 1 fail / 2 pass); called from 0x390fc section 1 (jsr at 0x391f4)."),
    ("0004a1fa", "post_cat_trim_enable_calc", "medium",
     "Post-cat-trim monitor enable 0xffffcd9c: requires P2096/P2097 not stored, 0xffffb108 == 1, coolant in [70,120), IAT < 110, warm-up counter 0xffffcda8 >= 126 (0x7e), not cranking, 0xffffd1c5 == 0; called from 0x390fc section 1."),
    ("0004a356", "post_cat_trim_filter", "medium",
     "While enabled: 0xffffcd78 = first_order_filter(0xffffb074 inferred_trim_b074, 0xffffcd78, k = 0.03) (jsr 0x23b0); counts enabled time 0xffffcd88; called from 0x390fc section 1."),
    ("0004a3fc", "post_cat_trim_lean_latch", "medium",
     "Lean-side latch: if 0xffffcd78 > -0.034 (f32 @0x7ca60) for > 469 counts (u16 @0x7ca42) clears 0xffffcd7c/0xffffcd7d, else two-stage latch (0xffffcd8c > 312 -> cd7d, then cdaa > 312 && 0xffffb2f6 == 0 -> cd7c); called from 0x390fc section 1."),
    ("0004a5aa", "post_cat_trim_rich_latch", "medium",
     "Mirror of 0x4a3fc on the rich side with +0.034 (f32 @0x7ca64) setting 0xffffcd7e; called from 0x390fc section 1."),
    ("0004a770", "post_cat_trim_threshold_calc", "medium",
     "Time-indexed thresholds: cda0 = lookup_2d(32*cd88, tbl 0x6bac8), cda4 = lookup_2d(·, tbl 0x6bad4); fcmp at 0x4a7b2/0x4a7be: cd78 < cda0 -> 0xffffcd80 = 1, cd78 >= cda4 -> 0xffffcd81 = 1; called from 0x390fc section 1."),
    ("0004a7fa", "post_cat_trim_fault_aggregate", "medium",
     "Aggregates cd83 = cd7d|cd7f, cd84 = cd7c|cd7e; called from 0x390fc section 1 before 0x4a84e."),
    ("0003957c", "evap_monitor_eval_batch", "high",
     "SR-masked EVAP monitor sequencing batch (0x3920 mask 0x10) called from dtc_fault_service_batch 0x118d0 (task[13] 0x65b2): hosts the tank-pressure leak test 0x4e398-0x541f0 (0x4fb54 test start, 0x50c8c band timestamps, 0x50d98 decay rates, 0x50018 total drop, 0x50b58 thresholds, 0x5104a/0x50250/0x504e0/0x522bc/0x5243a/0x518c4/0x517ce per-code evaluators, 0x52476 FTP plausibility) plus readiness publishers 0x537d4/0x53b34 and the DTC dispatcher 0x541f0."),
    ("000541f0", "evap_dtc_dispatch", "high",
     "EVAP DTC dispatcher: reads pending/confirmed flag pairs 0xffffd0f4/0xffffd0f5 (P0441), 0xffffd045/0xffffd046 (P0442), 0xffffd115/0xffffd116 (P0446), 0xffffd042/0xffffd043 (P0455), 0xffffd0a9/0xffffd0aa (P0456) and calls dtc_set_fault_x0 0x5fd38 (mode 1 pending / 2 confirmed); called from 0x3957c."),
    ("0004fb54", "evap_test_start", "high",
     "Sets 0xffffd040 = EVAP test running when enable conditions hold (0xffffcfb5 & 0x80 clear, 0xffffd00e == 1, 0xffffd010 == 0, shadow bytes 0xffff86a4/0xffff86a6/0xffff86a0 == 0, 0xffffcfb1 != 0, 0xffffd0a8); on 0->1 edge clears P0455/P0442 latches (0xffffd042/d043/d045/d046) and floats 0xffff8684/0x868c/0x8694; called from 0x3957c."),
    ("00050c8c", "evap_pressure_band_timestamps", "medium",
     "During the sealed phase (0xffffd0ab) records counter 0xffffcfaa timestamps when filtered pressure 0xffffcfe4 crosses bands cfe4-0.00035 / cfe4-0.0007 into 0xffffd08c/0xffffd090/0xffffd0a0/0xffffd0a6/0xffffd0a2/0xffffd0a4; called from 0x3957c."),
    ("00050d98", "evap_decay_rate_calc", "medium",
     "Computes decay rates 0.35/dt into E2RAM floats 0xffff86a8/0xffff86b0 and percent ratio 0xffffd094 = rate1/rate2*100; called from 0x3957c."),
    ("00050018", "evap_pressure_drop_calc", "medium",
     "When test running && elapsed >= lookup_2d(fuel level 0xffff867c, tbl 0x6b4b0) && 0xffffcf85 < 0x28: 0xffff8684 = 0xffffcfe0 - 0xffffcfe8 (total pressure drop during the sealed test); called from 0x3957c."),
    ("00050b58", "evap_purge_threshold_calc", "medium",
     "Thresholds from fuel level: 0xffffd0bc = 2d(0x6b4f8), 0xffffd0c0 = 2d(0x6b50c), 0xffffd0b8 = 2d(0xffffd014, 0x6b4e4); during purge (0xffffd0a8) writes 0xffff86b8 = d0b8*d0bc and 0xffffd09c = d0b8*d0c0; called from 0x3957c."),
    ("0005104a", "evap_p0456_evaluate", "high",
     "P0456 (0.02-inch leak, id 0x32 -> slot 0x31): thresholds 2d(0x6b5c0)/2d(0x6b4d0)/raw 2d(0x6b520)/raw 2d(0x6b52c) on fuel level; sets shadow 0xffff86c0/0xffff86c2 and pending/confirmed 0xffffd0a9/0xffffd0aa; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slots 0x51270/0x5129a (jsr at 0x5126e/0x51298); called from 0x3957c."),
    ("00050250", "evap_p0455_evaluate", "high",
     "P0455 (large leak, id 0x31 -> slot 0x30): shadow bytes 0xffff86a0/0xffff86a2 -> pending 0xffffd042 / confirmed 0xffffd043; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slots 0x502bc/0x502e8/0x50a84; called from 0x3957c."),
    ("000504e0", "evap_p0442_evaluate", "high",
     "P0442 (small leak, id 0x2e -> slot 0x2d): shadow 0xffff86a4/0xffff86a6 -> pending 0xffffd045 / confirmed 0xffffd046; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slots 0x50536/0x5057a/0x50974; called from 0x3957c."),
    ("000522bc", "evap_p0446_vent_evaluate", "high",
     "P0446 (vent control, id 0x30 -> slot 0x2f): compares pressure drop 0xffffcfe4 - 0xffffcfe8 against 0.0019/0.002 thresholds -> shadow 0xffff86d2/0xffff86d4 -> pending/confirmed 0xffffd115/0xffffd116; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slot 0x52460; called from 0x3957c."),
    ("0005243a", "evap_p0446_vent_check", "medium",
     "Second P0446 check: 0xffffcf86 == 1 && cfe4 - cfe8 < 0.002 -> 0xffffd115 = 1; called from 0x3957c."),
    ("000518c4", "evap_p0441_pending", "high",
     "P0441 (incorrect purge flow, id 0x2d -> slot 0x2c): when purge phase flag 0xffffd0f2 == 1 && counter 0xffffcfaa == 0x88 && flow deviation |d0ec - d0e8| < 10.0098 and P0441 not stored -> 0xffffd0f4 = 1 (pending), 0xffffd0fa = 1; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slots 0x51814/0x51968 (jsr at 0x51812/0x51966); called from 0x3957c."),
    ("000517ce", "evap_p0441_confirmed", "medium",
     "P0441 confirm: 0xffffd0f2 == 1 && 0xffffcfaa > 0x3e && 0xffffcfe0 <= 0xffffd0dc and no stored fault -> 0xffffd0f5 = 1 (confirmed), 0xffffd0fb = 1; called from 0x3957c."),
    ("00052476", "evap_ftp_plausibility", "medium",
     "Fuel-tank-pressure sensor plausibility during the sealed test: 0xffffcfe0 < 0.001 -> shadow 0xffff86d6, > 0.03207 -> 0xffff86d8, else 0xffff86da -> pending/confirmed flags 0xffffd10f/d110/d111 (ids 0x75/0x76 -> P2401/P2402); called from 0x3957c."),
    ("0004e802", "ftp_adc_to_volts", "high",
     "Fuel tank pressure ADC scale: 0xffffcfa4 = 0xffff9ef6 >> 6 (10-bit, AN9 raw from the 0x6884 sweep ADDR9H -> 0xffff9ee4+18), 0xffffcfa0 = cfa4 * 0.0048828125 (f32 0x3ba00000 @pool 0x4e894 = 5/1024 per count; the >>6 is three shlr2 at 0x4e810-0x4e814); called from 0x38e12."),
    ("0004f444", "ftp_battery_comp_integrator", "medium",
     "ref_interestingFunc1: integrates 0xffffcfd8 += cfa0 * cffc/33/4 where cffc = lookup_2d(battery 0xffffb590, tbl 0x6b3f0); after 10 samples (0xffffcff9) averages into 0xffffcfdc; called from 0x38e12."),
    ("0004f510", "ftp_pressure_filter", "medium",
     "When sealed (0xffffcfbe == 1) && 10 samples done: 0xffffcfe0 = first_order_filter(0xffffcfdc, 0xffffcfe0, 0.03125/0.07422); the filtered tank pressure; called from 0x38e12."),
    ("0004f59a", "ftp_pressure_latch_min", "medium",
     "Same gate: 0xffffcfe4 = latched sample of 0xffffcfe0, 0xffffcfe8 = running minimum; called from 0x38e12."),
    ("0004e692", "fuel_level_window_flags", "high",
     "EVAP enable window: 0xffffcf94 = fuel level >= 15 %, 0xffffcf95 = level >= 85 % (hysteresis 14.608 / 84.608 on 0xffffcf90, filtered from u8@0xffffc000 * 0.390625 by 0x4e60a/0x4e622); called from 0x3957c."),
    ("00038e12", "evap_pressure_frontend_batch", "high",
     "210-byte SR-masked batch in task[8] (0x648e -> 0x114d0 -> jsr 0x38e12): hosts the tank-pressure front-end 0x4e802, 0x4f444, 0x4f510, 0x4f59a, 0x4f640, 0x52890, 0x4f730, 0x4f79e, 0x4e7aa, 0x4e828, 0x4ede2, ... and the purge-circuit monitor 0x3b1b2; also sensor-fault checks 0x4591a/tp_correlation_fault_check/0x45d90/0x45e96/0x45b3c/0x45c42."),
    ("0003b1b2", "purge_circuit_dtc_set", "high",
     "P0443 (purge valve circuit, id 0x2f -> slot 0x2e): reads flags 0xffffc581/0xffffc582, queries ref_getFaultStatus__ 0x66a00 with mov #0x2f,r4 in the delay slots 0x3b160/0x3b198 and calls dtc_set_fault_x0 0x5fd38 with mov #0x2f,r4 in the delay slots 0x3b1c4/0x3b1d8 (r5 = 1|2); called from 0x38e12."),
    ("0003b02c", "purge_feedback_debounce", "medium",
     "Derives 0xffffc584-0xffffc589 from debounce counters 0xffffc57c-0xffffc580 (> 0xfa = 250); counters incremented in 0x3aeae/0x3af10 when commanded purge duty 0xffffb2f0 (bands 92.0/8.0, pools 0x3af80/0x3af84) disagrees with the output feedback read from PADR 0xfffff726 bit 0x800 (PA11/TIO4D) at 0x3ae52/0x3ae72 -> 0xffffd18c/d18d -> 0xffffc583; called from 0x38e12 chain."),
    ("00021d8a", "purge_enable_calc", "medium",
     "Purge enable 0xffffb2f6 = 1 iff warm-up flag 0xffffb318 (set by 0x21cde from coolant >= 65.0 C @pool 0x21d3c and the engine-on-time timer 0xffffb32c), closed loop 0xffffae1f, not EVAP-test-in-progress (0xffffd040/0xffffd0a8), not (rpm >= 4500 && load < 10), not cranking at speed; ramp counter 0xffffb328; called from ref_evapRelated 0x21b8a."),
    ("00021c14", "purge_flow_target_calc", "medium",
     "Purge flow target 0xffffb31c from 3D tbl 0x6a1fc by (MRP 0xffffbe08, 0xffffb1dc) when enabled, else 0; then 0xffffb2f0 = FUN_0005c0f0(b31c) = commanded purge duty %; called from ref_evapRelated 0x21b8a."),
    ("00025120", "purge_pwm_duty_write", "high",
     "Writes the software-PWM duty: u16[0xffff9f3c] = sat_mul_shift16(int(clamp(0xffffb2f0,0,100)/100*65536.0) (f32 @pool 0x25194, 100.0 @0x2518c), u16[0xffff9f38]) into the ch4 channel struct at 0xffff9f38 (period u16 @0xffff9f38, init 0x61a8 = 25000 by 0x2508c); called from ref_evapRelated 0x21b8a."),
    ("00006584", "task11_entry", "high",
     "task[11] entry (task table 0x4990 rec[11] u32 entry @0x4a48 = 0x6584): jsr pool @0x66b8 = 0x117ac slow_task_batch_main, then tail jmp pool @0x66bc = 0x3d58 ref_taskEndRoutine_."),
    ("0000648e", "task8_entry", "high",
     "task[8] entry (task table 0x4990 rec[8] u32 entry @0x4a18 = 0x648e): vehicle_inputs_sticky_update, 0x759e, 0xb3aa, ref_readECMVoltage__, ref_getRearO2Voltage, 0x114d0, tail jmp ref_taskEndRoutine_."),
    ("000114d0", "task8_sub_batch", "high",
     "task[8] sub-batch called from 0x648e: 0x19950, 0x38e12 evap_pressure_frontend_batch, 0x1447a, alternator_control_main_batch, 0x2374e, ref_CANHandler, immo_eeprom_key_read_kick, 0x5e5f4, candidate_immo_diag_bit_check, 0x38082."),
    ("0005a188", "dtc_distance_mil_accumulator", "high",
     "Distance-while-MIL-on accumulator (name already used by dtc_control_report.md): reads MIL cell 0xffff8fd8 via 0x3db54 (jsr at 0x5a1b0, pool @0x5a220 = 0x3db54) and mil_lamp_flag 0xffffd286 (mov.w @(0x5a202,pc) read at 0x5a1e0-0x5a1e2); accumulates odometer delta 0xffffd280 into distance_mil_on 0xffff90f4 when MIL on; called from dtc_fault_service_batch 0x118d0 (jsr at 0x11922, pool @0x11aa8 = 0x5a188)."),
    ("0000567a", "atu_ch4_pwm_isr", "high",
     "ATU-II ch4 software-PWM ISR (IVT 0x204): services struct 0xffff9f38 (period/counter/duty/phase), writes compare GR4B 0xfffff4c4 (pool @0x57fc), reads TCNT4 0xfffff4c0, pokes TIOR4A 0xfffff4cb (0x5718-0x5744). Output TIO4B = PA9 (pkg pin 136); harness terminal 2P (purge solenoid) is the documented connection, chip-pin hop board-level."),
]


RAM = [
    # address, alias, type, reader, evidence
    ("ffffd288", "readiness_supported_byte", "u8", "0005a020",
     "PID 01 byte B source: read by 0x552a0 (pool @0x55392), written by 0x5a020 = 7/6/0 from status 0xffffcd0c (pool @0x5a12a)."),
    ("ffffd289", "readiness_mask_byte", "u8", "0005a0a2",
     "PID 01 byte C source: read by 0x552a6 (pool @0x55394) and masked into byte D by 0x552ac; written by 0x5a0a2 = 0x6d/0x69/0x68/0 from 0xffffcd0c (pool @0x5a12e)."),
    ("ffff8fd8", "mil_status_cell", "u8pair", "00053c64",
     "MIL checksummed cell {v,~v}: read by 0x55278 (pool @0x5538e) for PID 01 byte A bit 0x80 and by 0x5a188 (0x5a1ae) for the distance-while-MIL-on accumulator; written via 0x3dc70 by 0x53c64 = 0 when byte@0xffff8780 == 0 or 0xffffd1c5 == 1, else 1."),
    ("ffff8fc4", "readiness_cell_d_bit0", "u8pair", "000537d4",
     "Byte-D bit0 cell: written via 0x3dc70 by 0x537d4 (EVAP/O2 group: 0 if 0xffffd1c5 == 1, else 1 if 0xffffd194 == 1 || 0xffffcaca == 1); read by 0x552ac (pool @0x55396)."),
    ("ffff8fd0", "readiness_cell_d_bit2", "u8pair", "00053b34",
     "Byte-D bit2 cell: written via 0x3dc70 by 0x53b34 (1 if any of P0420/P0441/P0446 active per 0x5f9f0(0x2c/0x2d/0x30), else 0 when 0xffffd045 set); publishes 0xffffd046 -> 0xffff8fd2, 0xffffd0f5 -> 0xffff8fd4; read by 0x552ac (pool @0x55398)."),
    ("ffff8fc0", "readiness_cell_d_bit3", "u8pair", "00053698",
     "Byte-D bit3 cell: written via 0x3dc70 by 0x53698/0x536d0/0x536d8 (0 if 0xffffd1c5, else 1 if 0xffffd190 || 0xffffc543); read by 0x552ac (pool @0x5539a)."),
    ("ffff8fc8", "readiness_cell_d_bit5", "u8pair", "000538e0",
     "Byte-D bit5 cell: written via 0x3dc70 by 0x538e0/0x53984/0x5398c (flag 0xffffd19c); read by 0x552ac (pool @0x5539c)."),
    ("ffff8fde", "readiness_cell_d_bit6", "u8pair", "00053e60",
     "Byte-D bit6 cell: written via 0x3dc70 by 0x53e60/0x53e98/0x53ea0 (flag 0xffffd1a8); read by 0x552ac (pool @0x5539e)."),
    ("ffffcd0c", "monitor_support_status", "u8", "0005a020",
     "Monitor support status byte read by 0x5a020/0x5a0a2 to derive readiness bytes 0xffffd288/0xffffd289; written by 0x49308 (jsr at 0x3922a in 0x390fc section 2) via helpers 0x495e0/0x4963e/0x496c6 scanning readiness descriptor tables 0x4e374/0x4e354."),
    ("ffffc63c", "checksum_error_flag", "u8", "0003de68",
     "Set to 1 by 0x3de68 (mov.b #1 -> [0x3df84] = 0xffffc63c) whenever a checksummed cell read (0x3db54) finds byte@cell != ~byte@(cell+1)."),
    ("ffffcacc", "catalyst_test_done_latch", "u8", "00043e64",
     "Catalyst test-done latch: set to 1 at 0x442fc when the weighted ratio 0xffffcac4 is computed; blocks re-arming (0x43c08 requires cacc == 0 at 0x43db0); read by 0x43e64 at 0x43ec4/0x44308."),
    ("ffffcac9", "catalyst_monitor_active", "u8", "00043e64",
     "Catalyst monitor-active gate: written by 0x43c08 at 0x43e1e/0x43e2a (cac9 = cac8 && cb58 >= 38); read by 0x43e64 at 0x43e7c (pool @0x43f3a)."),
    ("ffff9ef6", "adc_an9_raw", "u16", "0004e802",
     "AN9 raw ADC result: 0x6884 sweep copies ADDR9H -> 0xffff9ee4+18 = 0xffff9ef6; consumed by 0x4e802 as the fuel-tank-pressure input (>>6, *0.0048828125 = 5/1024). Wiring of AN9 is not documented in pcm_connections.tsv - inferred from dataflow."),
    ("ffff867c", "fuel_level_e2ram_cell", "floatpair", "00050018",
     "E2RAM-backed checksummed float cell holding filtered fuel level %: written from 0xffffcf90 when (0xffffcfb5 & 0x80) == 0 by 0x4e60a/0x4e622; X axis of the leak thresholds (0x50018 tbl 0x6b4b0, 0x50b58, 0x5104a, ...)."),
    ("ffffad20", "rear_o2_voltage_scaled", "float", "00043e64",
     "Rear O2 (sensor 2) scaled voltage: decode_u16_affine(7.63e-5, raw 0xffffad1c) produced by 0x1ae40; filtered by 0x43e64 into 0xffffcae0 (k=0.25) as the catalyst monitor's rear-sensor input."),
    ("ffffc6ec", "o2_ratio_threshold_index", "float", "00043e64",
     "Threshold index for the catalyst compare: = (o2_monitor_ratio_ch0 0xffffc6f0 + ch1 0xffffc6f4) * 0.5, written by the O2 response monitor 0x4128e at 0x41590-0x41594 (f32 0.5 @pool 0x415e0); indexes tbl 0x6b978 in 0x43e64 at 0x4431a."),
    ("ffffcd78", "post_cat_trim_filtered", "float", "0004a770",
     "Filtered post-catalyst (rear-O2) fuel trim: 0x4a356 writes first_order_filter(0xffffb074 inferred_trim_b074, 0xffffcd78, k=0.03); compared against time-indexed thresholds by 0x4a770 (fcmp at 0x4a7b2/0x4a7be)."),
    ("ffff9f38", "pwm_ch4_period", "u16", "0000567a",
     "ATU-II ch4 software-PWM channel struct: period u16 @0xffff9f38 (init 0x61a8 = 25000 by boot 0x2508c), duty u16 @+4 = 0xffff9f3c, serviced by ISR 0x567a writing GR4B 0xfffff4c4."),
    ("ffff9f3c", "pwm_ch4_duty", "u16", "00025120",
     "Purge PWM duty: written by 0x25120 = sat_mul_shift16(clamp(0xffffb2f0,0,100)/100*65536.0, period 0xffff9f38); drives GR4B -> TIO4B/PA9 (terminal 2P purge solenoid)."),
    ("ffffd0a9", "evap_p0456_pending", "u8", "000541f0",
     "P0456 pending flag (id 0x32): set by 0x5104a via shadow 0xffff86c0; read by dispatcher 0x541f0 -> dtc_set_fault_x0(0x32, 1)."),
    ("ffffd0aa", "evap_p0456_confirmed", "u8", "000541f0",
     "P0456 confirmed flag: set by 0x5104a via shadow 0xffff86c2; read by 0x541f0 -> dtc_set_fault_x0(0x32, 2)."),
    ("ffffd042", "evap_p0455_pending", "u8", "000541f0",
     "P0455 pending flag (id 0x31): set by 0x50250 via shadow 0xffff86a0; read by 0x541f0 -> dtc_set_fault_x0(0x31, 1)."),
    ("ffffd043", "evap_p0455_confirmed", "u8", "000541f0",
     "P0455 confirmed flag: set by 0x50250 via shadow 0xffff86a2; read by 0x541f0 -> dtc_set_fault_x0(0x31, 2)."),
    ("ffffd045", "evap_p0442_pending", "u8", "000541f0",
     "P0442 pending flag (id 0x2e): set by 0x504e0 via shadow 0xffff86a4; read by 0x541f0 -> dtc_set_fault_x0(0x2e, 1)."),
    ("ffffd046", "evap_p0442_confirmed", "u8", "000541f0",
     "P0442 confirmed flag: set by 0x504e0 via shadow 0xffff86a6; published to 0xffff8fd2 by 0x53b34; read by 0x541f0 -> dtc_set_fault_x0(0x2e, 2)."),
    ("ffffd115", "evap_p0446_pending", "u8", "000541f0",
     "P0446 pending flag (id 0x30): set by 0x522bc/0x5243a via shadow 0xffff86d2; read by 0x541f0 -> dtc_set_fault_x0(0x30, 1)."),
    ("ffffd116", "evap_p0446_confirmed", "u8", "000541f0",
     "P0446 confirmed flag: set via shadow 0xffff86d4; read by 0x541f0 -> dtc_set_fault_x0(0x30, 2)."),
    ("ffffd0f4", "evap_p0441_pending", "u8", "000541f0",
     "P0441 pending flag (id 0x2d): set by 0x518c4; read by 0x541f0 -> dtc_set_fault_x0(0x2d, 1)."),
    ("ffffd0f5", "evap_p0441_confirmed", "u8", "000541f0",
     "P0441 confirmed flag: set by 0x517ce; published to 0xffff8fd4 by 0x53b34; read by 0x541f0 -> dtc_set_fault_x0(0x2d, 2)."),
    ("ffffd040", "evap_test_running", "u8", "0004fb54",
     "EVAP leak-test-running flag: set by 0x4fb54 when enable conditions hold; on 0->1 edge clears the P0455/P0442 latches and resets floats 0xffff8684/0x868c/0x8694; gates purge enable (0x21d8a)."),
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
    for a, alias, conf, ev in FUNCTIONS:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('function %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'confidence': conf, 'evidence': ev, '_raw': None})
        added_fn += 1
    fields_fn = ['address', 'alias', 'confidence', 'evidence']
    refreshed_fn = refresh_owned(rows, fields_fn, FUNCTIONS)
    if not conflicts and (added_fn or refreshed_fn):
        write_rows(p, fields_fn, rows)

    p = b / 'source_review/accepted_ram_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'type', 'reader', 'evidence'])
    existing = {r['address']: r for r in rows}
    for a, alias, typ, reader, ev in RAM:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('ram %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'type': typ, 'reader': reader, 'evidence': ev, '_raw': None})
        added_ram += 1
    fields_ram = ['address', 'alias', 'type', 'reader', 'evidence']
    refreshed_ram = refresh_owned(rows, fields_ram, RAM)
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
        'date': '',
        'pass': BASIS,
        'basis': BASIS,
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1). Report: docs/subsystem-logic/emissions_monitor_framework_report.md.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in FUNCTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in RAM},
        'rom_unchanged': True,
        'ghidra_database_updated': False,
    }
    (b / 'metadata/emissions_monitor_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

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
