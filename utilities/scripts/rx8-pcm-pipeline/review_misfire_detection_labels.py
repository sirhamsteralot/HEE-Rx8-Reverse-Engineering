#!/usr/bin/env python3
"""Append reviewed misfire-detection / monitor aliases to the curated TSVs (idempotent).

Covers the crank-fluctuation misfire monitor: the per-crank-tick
dispatch 0x287aa (posted from the CMI10B sector path 0xcf96 -> 0xa156 ->
0x11c98), the sector-period ring copy, the learned-roughness baseline residual
(0x28198/0x2837c), the per-rotor event arm/count chain (0x27fb4/0x28022 ->
0x447e2/0x4489c -> 0x26a42/0x26b34), the sustained window (0x44436) and the two
DTC evaluation windows (0x44b46 -> 0x44cec at 400 ticks, 0x445ba -> 0x44724 at
2000 ticks -> dtc_set_fault_xdefault 0x5fd3c slots 0/1 = P0300/P0301/P0302).
Writes data/labels/60E15120_N3J1E/misfire_detection_labels.json and moves the
misfire_* entries out of the eeprom_content record (storage layer stays there).

Runs after review_eeprom_content_labels.py and before annotate_source_review.py
in scripts/rebuild.sh.
"""
from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'misfire_detection'

FUNCTIONS = [
    # address, alias, confidence, evidence
    ("000287aa", "misfire_monitor_tick", "high",
     "Per-crank-tick misfire pass, SR-masked (jsr 0x3920 at 0x287b0, tail jmp @r3 at 0x28994 to the SR restore): 44 jsr calls in body 0x287aa-0x288be in the order 0x2711a, 0x26940, 0x26982, 0x280be, 0x28118, 0x28198, 0x2842c, 0x44a78, 0x44a9e, 0x26934, 0x2853c, 0x28648, 0x26bda, 0x26d04, 0x26d5c, 0x26d70, 0x26f38, 0x26fc0, 0x28b10, 0x28b50, 0x271b0, 0x27306, 0x27390, 0x273d4, 0x27520, 0x276ec, 0x2837c, 0x27fb4, 0x28022, 0x447e2, 0x4489c, 0x4493a, 0x26a42, 0x26aa0, 0x4499c, 0x449e4, 0x44a1e, 0x4441e, 0x44436, 0x44b16, 0x44b46, 0x4458a, 0x445ba (pool-resolved targets verified in the disassembly). Called from crank_tick_message_handler 0x11c98 (group-1 rec[9] @ ROM 0xd98c, posted by 0xcf96 via 0xa156)."),
    ("00026940", "misfire_sector_ring_copy", "high",
     "8-float copy: DAT_ffffb664..0xffffb680 = DAT_ffffa390..0xffffa3ac (sector-period ring written by crank_edge_period_update 0xcf96). 66-byte body, all mov.l pairs; called from 0x287aa."),
    ("00026982", "sector_parity_latch", "high",
     "DAT_ffffb660 = DAT_ffffa3b0 = crank sector slot index 0..5 latched in the CMI10B sector path (0xcf96 writes 0xffffa3b0); &1 selects the rotor bank everywhere in the monitor. Called from 0x287aa."),
    ("000280be", "misfire_high_rpm_flag", "high",
     "DAT_ffffba70 = (5000.0 <= engine_speed_rpm_ffffb548) (5000.0 float @ ROM 0x75754 via pool 0x28178, hysteresis 0.0 @ ROM 0x7575c via 0x2817c); DAT_ffffba60 = (ba70 != 0); DAT_ffffba5e/ba5f = ISR segment config bytes loaded from ROM 0x7574c-0x7574f = 09 09 0c 0c (lo=(9,0xc) via pools 0x2816c/0x28170, hi=(9,0xc) via 0x28184/0x28188 — identical, so the high-rpm ISR reconfiguration is a calibration no-op in this ROM; applied to the ISR key bytes 0xffffa3d6/a3d7 by 0x26934 -> 0xcf30). Called from 0x287aa."),
    ("00028118", "misfire_sector_counter", "high",
     "While engine_stopped_latch 0xffffa41c == 0: DAT_ffffba5c saturates up at 0x8000 (rx8_add_u16_saturate 0x2460) and DAT_ffffba6c = max(DAT_ffffb67c - DAT_ffffb680, 0.0) (rx8_max_float 0x23e4). Called from 0x287aa."),
    ("00026934", "misfire_aux_pool_update", "medium",
     "12-byte body: calls FUN_0000cf30(DAT_ffffba5e, DAT_ffffba5f) with ba5e=9/ba5f=0xc from 0x280be. Called from 0x287aa."),
    ("0002853c", "misfire_threshold_a_calc", "high",
     "DAT_ffffba78 = DAT_ffffba74 (one-tick delay, store at 0x2854c); base = lookup_3d(load 0xffffc0b4, rpm 0xffffb548, tbl 0x6a630 [10x17, x 0.16..1.1, y 780..8500, data 3.75..45.86]) x coolant multiplier lookup_2d(coolant 0xffffa98c, tbl 0x6a5e0 when 0xffffb53a==1 else 0x6a5f4 [9 cells, -40..120 C, raw 128 = x1.0, both constant in this ROM]). When DAT_ffffba60==0 a secondary-air offset is added (fmac at 0x285ce): ba94 = 40.0 (float @ ROM 0x74d38 via pool 0x28638) when 0xffffa6b7 (sec-air phase 1), 40.0 (ROM 0x74d3c via 0x2863c) when 0xffffa6b8 (phase 2), 0.0 (ROM 0x74d40 via 0x28640) when 0xffffa6b9 (driving), else 0.0 — ba74 = ba94 + ba84*base; when ba60!=0 the offset is dropped (fmul at 0x285ee, mult -> ba88). Flags a6b7/a6b8/a6b9 written by FUN_00012ed0. Pools verified: 0x2861c=0x6a630, 0x2862c=0x6a5e0, 0x28630=0x6a5f4, 0x28610=0xa6b7, 0x28612=0xa6b8, 0x28614=0xa6b9, 0x28638=0x74d38, 0x2863c=0x74d3c, 0x28640=0x74d40. Called from 0x287aa."),
    ("00028648", "misfire_threshold_b_calc", "high",
     "Same shape as 0x2853c for the secondary (fdt) threshold: DAT_ffffba80 = DAT_ffffba7c (delay, store at 0x28658); 3D tbl 0x6a644 (10x17, data 6..125) x coolant tbl 0x6a608 (neutral — the only table with real ECT variation, x0.8516 below ~30 C) / 0x6a61c (drive, x1.0); when ba60==0 offset ba98 added (fmac at 0x286da) from ROM 0x74d44/0x74d48/0x74d4c by flags 0xffffa6b7/a6b8/a6b9, when ba60!=0 dropped (fmul at 0x286fa, mult -> ba90). Pools verified: 0x28720=0x6a644, 0x28730=0x6a608, 0x28734=0x6a61c, 0x2873c=0x74d44, 0x28740=0x74d48, 0x28744=0x74d4c. Called from 0x287aa."),
    ("00026bda", "misfire_load_delta_gate", "medium",
     "DAT_ffffb6b0 = lookup_2d(rpm, tbl 0x6a658 when DAT_ffffba5c < 0x33 else 0x6a66c [18 cells, 500..9000 rpm, raw 26 = x0.203]); if engine_load_delta 0xffffc150 < b6b0: b6aa pulse (set 1 when b6b8==0, else b6b8-- and clear), else b6b8=0, b6aa=0. Called from 0x287aa."),
    ("00026d04", "misfire_persistence_count", "medium",
     "If DAT_ffffb6ad==1: clears b6ab/b6a8/b6ad; else b6a8 = saturate(b6a8+1, 0xff) (0x2460) and b6ab = (b6a8 != 0). Called from 0x287aa."),
    ("00026d5c", "misfire_load_floor_lookup", "high",
     "DAT_ffffb698 = lookup_2d_descriptor_scaled(rpm 0xffffb548, tbl 0x6a680 [18 cells, 1000..9000 rpm, 20..71 raw]). Called from 0x287aa; consumed by the enable window 0x26d70."),
    ("00026d70", "misfire_enable_window", "high",
     "DAT_ffffb6ac = 1 only when b6aa!=0 && DAT_ffffb6a0 >= 3000.0 (pool 0x75450) && b6ab!=0 && DAT_ffffb0ca==0 && coolant 0xffffa98c > 0.0 && DAT_ffffa92c > 0.0 && 660.0 <= rpm < 4500.0 && load 0xffffc0b4 >= b698 && engine_stopped_latch 0xffffa41c == 0 && DAT_ffffd1c5 == 0; else 0. Also bumps b6bc when b6c0==0 && d1c5==0 && b6bf==ba60. Pools verified: 0x26e08=0x75450 (3000.0), 0x26e14=0xffffb6c0, 0x26e18=0xffffb6bf. Called from 0x287aa."),
    ("00026f38", "misfire_fault_persistence", "medium",
     "If rpm >= 660.0: b6be = 0. If engine not stopped (a41c==0) && b6be==1: b6a4 = 4, b6a6 = 0xf; else if b6ac==0: b6a4 = 0xff, b6a6 = 0xf; else if b6a4!=0: b6a4--. b6a4/b6a6 feed the supply gate 0x26fc0. Called from 0x287aa."),
    ("00026fc0", "misfire_supply_gate", "high",
     "DAT_ffffb69c = 0 when inferred_battery_voltage 0xffffb590 < 11.0 (float pool 0x75474 = 11.0) or (DAT_ffffb6a4 != 0 && DAT_ffffb6a6 != 0), else 1. Pools verified: 0x27020=0x75474, 0x26ff8=0xb590, 0x2700c=0xffffb6a4, 0x27008=0xffffb6a6. Gates the 400/2000-tick counters and both event arms. Called from 0x287aa."),
    ("00028b10", "misfire_window_400_tick", "high",
     "DAT_ffffba9c = 0 when DAT_ffffd1c5==1; else wraps at 400 (0x190) and increments (rx8_add_u16_saturate 0x2460) only while b69c==1. Pools: 0x28ba0=0x0190, 0x28ba8=0x2460. Called from 0x287aa."),
    ("00028b50", "misfire_window_2000_tick", "high",
     "DAT_ffffba9e = 0 and DAT_ffffbaa0 = 1 when DAT_ffffd1c5==1; else wraps at 2000 (0x7d0) and increments while b69c==1. The 400/2000 evaluations fire at ba9c==400 / ba9e==2000 (0x26aa0, 0x44b16/0x44b46, 0x4458a/0x445ba). Called from 0x287aa."),
    ("00027306", "misfire_learn_hold_decay", "medium",
     "If sector_parity_bank 0xffffb660 == 1 and DAT_ffffba04 != 0: DAT_ffffba04-- (learn-hold counter decays once per odd sector). Called from 0x287aa."),
    ("00027390", "misfire_ol_fuel_gate", "medium",
     "DAT_ffffba0c = lookup_2d(open_loop_fuel_target 0xffffb120, tbl 0x6a6ac [5 cells, axis 0..0.5, data 1.25]); DAT_ffffba08 = 0 when DAT_ffffaa70 < ba0c || DAT_ffffb0ca != 0 || DAT_ffffba18 == 0, else 1. Called from 0x287aa."),
    ("000273d4", "misfire_sustained_gate", "medium",
     "DAT_ffffba09 = 1 when (DAT_ffffba80 <= DAT_ffffba50 || ba08==1 || 1 < DAT_ffffcb60) && (1 < DAT_ffffb688 || 1 < DAT_ffffb68a || (DAT_ffffc928 < 0.85 || 1.15 < DAT_ffffc928)) && DAT_ffffba04 != 0. Called from 0x287aa."),
    ("00027520", "misfire_learn_steady_state", "high",
     "DAT_ffffba0a = 1 (learn allowed) only when b69c==1 && engine_running_timer 0xffffa424 >= 0x9c4 (2500) && injectors not off (0xffffa42c==0) && DAT_ffffba19 < 8 && |DAT_ffffad50| within tolerance band && engine_load_delta 0xffffc150 < 1.05 && DAT_ffffb0ca==0 && DAT_ffffba1a < 0x10 && coolant 0xffffa98c >= 70.0 && 660.0 <= rpm < 8500.0 && DAT_ffffaa81==0 && DAT_ffffba1c==0 && DAT_ffffba1b < 8 && DAT_ffffb2f0 > 0.0 (else 0.2 < DAT_ffffb220) && DAT_ffffb2f4 >= 0x271; on fail ba06 = 8, on pass ba06 decays. Pools: 0x2765c=0x2440, 0x27660=0x23dc, 0x27664=0xffffba0a, 0x27668=0xffffba06. Called from 0x287aa."),
    ("00026a42", "misfire_event_count", "high",
     "Per rotor bank (sector_parity_bank_ffffb660&1): passes DAT_ffffba24/25 and DAT_ffffba26/27 to 0x26b34 with counter addresses 0xffffb688 (cat) + 0xffffb68c (emis) for parity 1, or 0xffffb68a (cat) + 0xffffb68e (emis) for parity 0; clears all counters and DAT_ffffb694 when DAT_ffffd1c5==1. Pools verified: 0x26b08=0xb688, 0x26b0a=0xb68a, 0x26b0c=0xb68c, 0x26b0e=0xb68e, 0x26b10=0xb694, 0x26b28=0xffffba26, 0x26b2c=0xffffba24. Called from 0x287aa."),
    ("00026b34", "misfire_counter_bump", "high",
     "If either event flag == 1: increments both u16 counters (saturate 0xff, mov.w 0x26b8e=0x00ff, helper 0x2460) and sets DAT_ffffb694 = 1, else DAT_ffffb694 = 0 (pools 0x26b90=0xb694). Called from 0x26a42."),
    ("0002842c", "misfire_deviation_delay_line", "high",
     "DAT_ffffba58 = DAT_ffffba54; DAT_ffffba54 = DAT_ffffba50; DAT_ffffba4c = DAT_ffffb668 - DAT_ffffb664 (+ DAT_ffffb67c - DAT_ffffb680 when word@DAT_ffffba5c >= 60 (u16 @ ROM 0x75750 via pool 0x284f8, cmp/hs at 0x28450) or DAT_ffffba6c < 13.133 (float @ ROM 0x75758 via pool 0x284fc)); DAT_ffffba50 = max(0, DAT_ffffba4c) (rx8_max_float 0x23e4). Full-data-time value: ba5c is the injectors-on timer (writer 0x28118, saturates 0x8000 while 0xffffa41c==0) and ba6c = max(b67c-b680, 0) is the segment trend, so the trend term is skipped only when the engine just started. Delay line of the fdt value (ring copies 0xffffb664-0xffffb680 from 0xffffa390-0xffffa3ac via 0x26940). Pools verified: 0x284e4=0xba54, 0x284e6=0xba58, 0x284e8=0xba50, 0x284ea=0xba4c, 0x284ec=0xb664, 0x284ee=0xb668, 0x284f0=0xba5c, 0x284f8=0x75750, 0x284fc=0x75758, 0x28500=0xffffba6c, 0x28504=0x23e4. Called from 0x287aa."),
    ("00027fb4", "misfire_event_arm", "high",
     "DAT_ffffba28 = lookup_2d_scaled(rpm 0xffffb548, tbl 0x6a6b8 [17 cells, 700..8500 rpm]); per rotor bank (DAT_ffffb660&1) sets (&DAT_ffffba24)[parity] = 1 when (DAT_ffffb53a==1 || engine_load 0xffffc0b4 >= DAT_ffffba28) && DAT_ffffb69c==1 && DAT_ffffb6c6==1 && DAT_ffffba40 > DAT_ffffba78, cleared otherwise. Arm asm: cmp/eq 0x1 on b53a at 0x27fda, bt/s 0x27fea skips the load compare (fcmp/gt at 0x27fe4, T = ba28 > load) when neutral; b69c/b6c6 compared at 0x27ff0/0x27ffc; final fcmp/gt at 0x2800a requires ba40 > ba78. Pools verified: 0x28058=0xb660, 0x2805c=0xb53a, 0x2805e=0xc0b4, 0x28060=0xb69c, 0x28062=0xb6c6, 0x28064=0xba78, 0x28066=0xba40, 0x2806c=0x6a6b8, 0x28070=0x2068, 0x28074=0xffffba28, 0x28078=0xffffba24. Called from 0x287aa. Corrects the earlier evidence string: the neutral flag and the load floor are OR-ed, not AND-ed."),
    ("00028022", "misfire_event_arm_secondary", "high",
     "Per rotor bank: if DAT_ffffba50 <= DAT_ffffba80 || DAT_ffffb69c != 1 -> (&DAT_ffffba26)[parity] = 0 else 1. Pools verified: 0x28058=0xb660, 0x2807c=0xffffba26, 0x28068=0xba80, 0x2806a=0xba50, 0x28060=0xb69c. Called from 0x287aa."),
    ("000447e2", "misfire_threshold_check_rpm", "high",
     "Speed-method confirmation of the PREVIOUS firing flag DAT_ffffba24[1-(b660&1)] (mov.b @(0x1,r5) at 0x44828): clears it when DAT_ffffba48 > DAT_ffffcb8c*DAT_ffffba44 (fcmp/gt 0x44840) or DAT_ffffba40 > DAT_ffffcb90*DAT_ffffba44 (0x4484a) — before/after-neighbor isolation around the flagged firing; on survival keeps the flag and bumps counters DAT_ffffcb78/0xffffcb7a (0x2460) when DAT_ffffd1c5==0 (d1c5==1 zeroes them at entry, 0x447f4-0x447fc). cb8c/cb90 = speed ratios from tbl 0x6b9f4/0x6ba00 via 0x44a78 — all cells 0.0 in this ROM (cells @ 0x7c46c/0x7c4cc), so the speed method cannot confirm here. Pools verified: 0x4487e=0xcb78, 0x44880=0xcb7a, 0x44886=0xba44, 0x44888=0xcb8c, 0x4488a=0xcb90, 0x44894=0xffffba24, 0x4488c=0xb660, 0x4488e=0xba48, 0x44890=0xba40, 0x44898=0x2460. Called from 0x287aa."),
    ("0004489c", "misfire_threshold_check_load", "high",
     "Same shape on the secondary (fdt) flags DAT_ffffba26[1-(b660&1)]: clears when DAT_ffffba58 > DAT_ffffcb94*DAT_ffffba54 (fcmp/gt 0x448fe) or DAT_ffffba50 > DAT_ffffcb98*DAT_ffffba54 (0x44908); on survival bumps counters DAT_ffffcb7c/0xffffcb7e when d1c5==0. cb94/cb98 = fdt ratios from tbl 0x6ba0c/0x6ba18 via 0x44a9e — rpm-indexed 12-cell maps, 0.30..0.75 / 0.60..0.95. Pools verified: 0x4494e=0xba54, 0x44950=0xcb94, 0x44952=0xcb98, 0x44954=0xcb7e, 0x44956=0xcb7c, 0x44964=0xffffba26, 0x4495a=0xba58, 0x4495c=0xba50, 0x44968=0x2460. Called from 0x287aa."),
    ("00044a78", "misfire_threshold_rpm_lookup", "high",
     "DAT_ffffcb8c = lookup_2d(rpm 0xffffb548, tbl 0x6b9f4 [12 cells, rpm axis 0x7c43c = 780..8500]) — speed ratio A, all cells 0.0 in this ROM; DAT_ffffcb90 = lookup_2d(rpm, tbl 0x6ba00 [12 cells, axis 0x7c49c]) — speed ratio B, all cells 0.0. Pools verified: 0x44ac4=0xb548, 0x44ad0=0x6b9f4, 0x44ad4=0x2068, 0x44ac6=0xcb8c, 0x44ad8=0x6ba00, 0x44ac8=0xcb90. Called from 0x287aa."),
    ("00044a9e", "misfire_threshold_load_lookup", "high",
     "DAT_ffffcb94 = lookup_2d(rpm, tbl 0x6ba0c [12 cells, rpm axis 0x7c4fc, data 0.30..0.75]) — fdt ratio A; DAT_ffffcb98 = lookup_2d(rpm, tbl 0x6ba18 [12 cells, axis 0x7c55c, data 0.60..0.95]) — fdt ratio B. Both rpm-indexed (input 0xffffb548 via pool 0x44ac4). Used by 0x4489c as cb94*ba54 < ba58 || cb98*ba54 < ba50. Called from 0x287aa."),
    ("0004493a", "misfire_counter_delay", "high",
     "DAT_ffffcb80 = DAT_ffffcb78; DAT_ffffcb82 = DAT_ffffcb7c — snapshot of only the cat counters (cb7a/cb7e are not copied). Pools: 0x4495e=0xcb78, 0x44960=0xcb80, 0x44962=0xcb82, 0x44956=0xcb7c. Called from 0x287aa."),
    ("00026aa0", "misfire_window_snapshot", "high",
     "At DAT_ffffba9c == 400 (0x190): DAT_ffffb690 = max(DAT_ffffcb78, DAT_ffffcb7c); at DAT_ffffba9e == 2000 (0x7d0): DAT_ffffb692 = max(DAT_ffffcb7a, DAT_ffffcb7e); max helper 0x23e4. Pools verified: 0x26b14=0xba9c, 0x26b16=0x0190, 0x26b18=0xcb7c, 0x26b1a=0xcb78, 0x26b30=0x23e4, 0x26b1c=0xb690, 0x26b1e=0xba9e. Called from 0x287aa."),
    ("0004499c", "misfire_count_floor_lookup", "high",
     "When b69c==1 && d1c5==0: DAT_ffffcb84 = min(DAT_ffffcb84, rx8_lookup_3d_raw_u16(load 0xffffc0b4, rpm 0xffffb548, tbl 0x6b9e0 [10x8, x 0.125..1.2, y 500..4000])); init 1000 on d1c5. Called from 0x287aa."),
    ("000449e4", "misfire_load_ceiling_lookup", "medium",
     "DAT_ffffcb88 = lookup_2d_scaled(rpm, tbl 0x6b9cc [13 cells, 700..6500 rpm, raw 58..96]); DAT_ffffcb86 = 0 when cb88 < load 0xffffc0b4 || rpm > 3910.0, else 1. Called from 0x287aa."),
    ("00044a1e", "misfire_high_rpm_latch", "medium",
     "DAT_ffffcb87 = 1 when 5000.0 <= rpm 0xffffb548; 0 when d1c5==1. Called from 0x287aa; gates the 400-tick fault branch 0x44b46."),
    ("0004441e", "misfire_type_count_lookup", "high",
     "DAT_ffffcb64 = lookup_3d(load 0xffffc0b4, rpm 0xffffb548, tbl 0x6b9ac [10x17, x load 0.16..1.1, y rpm 780..8500, data 5..79.7]) — the noise level cal_misfire_noise_level(load,rpm). Called from 0x287aa; feeds the noise counter 0x44436 (band lower bound)."),
    ("00044436", "misfire_sustained_window", "high",
     "Noise counter (countMisfireNoise): counts a tick as noise when the fdt value sits in the band cb64 <= DAT_ffffba50 <= DAT_ffffba80 (fcmp/gt at 0x44468/0x44472; cb64 = noise level from tbl 0x6b9ac via 0x4441e) while DAT_ffffb69c==1, in gear (DAT_ffffb53a==0), and (rpm >= 4000.0 (float @ ROM 0x7bf58 via pool 0x44514) or vehicle_speed 0xffffbbb4 < 0.0 (ROM 0x7bf5c via pool 0x44518) or (DAT_ffffb694==0 and DAT_ffffcb68==0)); bumps DAT_ffffcb60 (cat) / DAT_ffffcb62 (emis) saturating at 1000 (pool 0x44500=0x03e8, helper 0x2460); on event ticks sets the noise hold DAT_ffffcb68 = 40 (u16 @ ROM 0x7bf54 via pool 0x44554), else decrements while > 0 (cmp/pl strict >0 at 0x4452e); DAT_ffffd1c5==1 resets all three. Pools verified: 0x444ec=0xcb60, 0x444ee=0xcb62, 0x44504=0xffffcb68, 0x444e8=0xd1c5, 0x444f4=0xba50, 0x444f6=0xb694, 0x44510=0xffffcb64, 0x444f8=0xba80, 0x444fa=0xb69c, 0x444fc=0xb53a, 0x44514=0x7bf58, 0x44518=0x7bf5c, 0x444fe=0xbbb4, 0x44554=0x7bf54, 0x4451c=0x2460. Called from 0x287aa."),
    ("00044b16", "misfire_400_threshold", "medium",
     "At DAT_ffffba9c == 400: DAT_ffffcba2 = DAT_ffffcb84 (min over the window of 3D tbl 0x6b9e0 via 0x4499c) when fuel DAT_ffffcf90 >= 0.0, else 100 (u16 @ ROM 0x7c5bc via pool 0x44b9c) — the low-fuel branch is dead in this ROM because the low-fuel cal is 0.0 (float @ ROM 0x7c5c0, fcmp/gt at 0x44b2e). Pools: 0x44b94=0xffffcba2, 0x44b92=0xcb84, 0x44b9c=0x7c5bc. Called from 0x287aa."),
    ("00044b46", "misfire_dtc_evaluate_400", "high",
     "400-tick evaluation (DAT_ffffba9c==400): fail iff b690 >= cba2 AND scaled >= cb60 (cmp/ge at 0x44bf6/0x44c04), where scaled = b690 * 0.25 * lookup_raw_u16(rpm, tbl 0x6ba24 [23 cells, 400..9200 rpm, all cells 4]) — the 0.25 float @ ROM 0x44cdc (mova at 0x44bd4), so the effective ratio is 1.0. Pass -> cb9d=1, cb9e=0 unless the high-rpm latch cb87==1 (skip, 0x44c0a-0x44c1e); fail -> cb9e=1, cb9d=0 plus detail bits cb9c from share = b690*0.9 (float @ ROM 0x44ce8) vs counters b688/b68a (cb9f/cba0). Then calls 0x44cec; resets cb9c, b688, b68a, cb78, cb7c, cb60, cb84=1000, cb87, cb9f, cba0. Pools verified: 0x44cb2=0xb690, 0x44cd0=0x6ba24, 0x44cdc=0.25f, 0x44ce4=0xffffcba2, 0x44cb6=0xcb60, 0x44cb8=0xcb87, 0x44ce8=0.9f. Called from 0x287aa."),
    ("00044cec", "misfire_dtc_set_400", "high",
     "Calls dtc_set_fault_xdefault (pool 0x44d54 = 0x5fd3c, ROM-verified) with slot 0: status selector 4 (or 2 when ref_driveCycleDetectMAYBE_ 0x65690 detects a drive cycle) on the pass flag DAT_ffffcb9d==1, else status 1 with the detail bits (cb9c&3) on cb9e==1 — the immediates are status selectors, not DTC numbers; P0301/P0302 selection happens response-side via the mask-bit loops in FUN_000667c8/FUN_000609ae over 0x7e55c..0x7e566. Pools verified: 0x44d54=0x5fd3c, 0x44d50=0xcb9d, 0x44d58=0x65690, 0x44d52=0xcb9e, 0x44d4e=0xcb9c. DTC slot table 0x7e560 slots 0/1 = 0x0300 (P0300). Called from 0x44b46."),
    ("0004458a", "misfire_2000_threshold", "high",
     "At DAT_ffffba9e == 2000 (0x7d0): DAT_ffffcb72 = 100 (u16 @ ROM 0x7c274) when fuel DAT_ffffcf90 >= 0.0, else 255 (u16 @ ROM 0x7c276 via pool 0x4468c). Pools: 0x44674=0xba9e, 0x44676=0x07d0, 0x44680=0xffffcb72, 0x44678=0xcf90, 0x4468c=0x7c276. Called from 0x287aa."),
    ("000445ba", "misfire_dtc_evaluate", "high",
     "Misfire DTC evaluation on the 2000-tick window (DAT_ffffba9e == 2000, mov.w 0x445f4=0x07d0): clears cb6d/cb6e/cb6c/cb6f/cb70 when d1c5==1; else fail iff b692 >= cb72 AND scaled >= cb62 (cmp/ge at 0x4464a/0x44658), scaled = b692 * 0.25 * lookup_raw_u16(rpm, tbl 0x6b9c0 [23 cells, 400..9200 rpm, all cells 4]) — the 0.25 float @ ROM 0x446a0 (mova at 0x4462a), effective ratio 1.0. Pass -> cb6d=1, cb6e=0; fail -> cb6e=1, cb6d=0 plus detail bits cb6c from share = b692*0.9 (float @ ROM 0x447a4) vs counters b68c/b68e (cb6f/cb70); the report call bsr 0x44724 (asm 0x446ea) is unconditional (no high-rpm skip); resets cb6c, b68c, b68e, cb7a, cb7e, cb62, baa0, cb6f, cb70. Pools verified: 0x4466a=0xcb6d, 0x4466e=0xcb6c, 0x44670=0xcb6f, 0x44672=0xcb70, 0x44666=0xd1c5, 0x4466c=0xcb6e, 0x44674=0xba9e, 0x44676=0x07d0, 0x4467a=0xb692, 0x44690=0x24c0, 0x4467c=0xb548, 0x44694=0x6b9c0, 0x44698=0x20c4, 0x4469c=0xffffcb74, 0x446a4=0x2490, 0x446a0=0.25f, 0x44680=0xffffcb72, 0x4467e=0xcb62, 0x4478e=0xcb6e, 0x44790=0xb68c, 0x447a4=0.9f. Called from 0x287aa."),
    ("00044724", "misfire_dtc_set", "high",
     "Calls dtc_set_fault_xdefault (pool 0x447ac = 0x5fd3c, ROM-verified) with slot 1: status selector 4 (or 2 if drive-cycle detected via 0x65690) on the pass flag DAT_ffffcb6d, else status 1 with the detail bits bVar4 = DAT_ffffcb6c&3 on cb6e — status selectors, not DTC numbers; P0301/P0302 selection is response-side (mask-bit loops in FUN_000667c8/FUN_000609ae over 0x7e55c..0x7e566, mask struct 0xffff8fa0), NOT via ref_lookupCodeTypeMisfire 0x5f98a (that is an inverse code->index lookup whose sole caller is the service-0x12 echo handler FUN_0005b13a, pool 0x5b190). Pools verified: 0x447ac=0x5fd3c, 0x4479c=0xcb6c, 0x4479a=0xbaa0, 0x4479e=0xbaa1, 0x447a0=0xcb6d, 0x447b0=0x65690, 0x4478e=0xcb6e. DTC slot table 0x7e560 slots 0/1 = 0x0300 (P0300). Called from 0x445ba."),
]

RAM = [
    # address, alias, type, reader, evidence
    ("ffffa390", "sector_period_ring", "float[8]", "0000cf96",
     "8-entry ring of crank sector RATES (values proportional to 1/period, not periods): crank_edge_period_update 0xcf96 shifts ring[i]->ring[i+1] and writes the newest entry to ring[0] DAT_ffffa390 = (DAT_ffffa3d7 edges * 6666666.0) / period_ticks (fmul/fdiv at 0xd0c4-0xd0d8), period = ICR0AH 0xfffff434 (pool 0xd00a=0xf434) difference stored at 0xffffa3cc; 6666666.0 float at ROM 0xd124 (bits 0x4acb7354). Copied index-preserving to 0xffffb664-0xffffb680 by 0x26940; temporal order t0=b664 (newest) .. t7=b680 (oldest)."),
    ("ffffa3b0", "crank_sector_slot", "uint8", "0000cf96",
     "Sector slot index iVar5 (0..5) of the matched edge, written by 0xcf96 (pool 0xd11c=0xffffa390 ring base); latched to sector_parity_bank 0xffffb660 by 0x26982."),
    ("ffffb664", "misfire_sector_ring_copy", "float[8]", "00026940",
     "Copy of the crank sector-period ring 0xffffa390..0xffffa3ac made by misfire_sector_ring_copy 0x26940; read by the deviation math 0x28198/0x2842c/0x28118 (cells 0xffffb664..0xffffb680)."),
    ("ffffb660", "sector_parity_bank", "uint16", "00026982",
     "DAT_ffffb660 = DAT_ffffa3b0 = crank sector slot 0..5; &1 selects the rotor bank in the learned table (0x271b0/0x276ec/0x28198) and the event/counter indexing (0x27fb4/0x28022/0x26a42/0x447e2/0x4489c): bank 0 reads value_pos 0xffff8108, bank 1 reads value_neg 0xffff8328."),
    ("ffffb688", "misfire_counter_bank1_a", "uint16", "00026a42",
     "Per-rotor misfire event counters bumped by 0x26a42/0x26b34 when the event flags are set (saturate 0xff); bank1 pair 0xffffb688/0xffffb68c, bank0 pair 0xffffb68a/0xffffb68e; DAT_ffffb694 = any event this tick; snapshotted into b690/b692 by 0x26aa0 and consumed by the DTC evaluations 0x44b46/0x445ba."),
    ("ffffb68a", "misfire_counter_bank0_a", "uint16", "00026a42",
     "Bank0 counterpart of 0xffffb688 (parity 0 pair 0xffffb68a/0xffffb68e); rotor-bit source for P0301/P0302 in 0x44b46 (cba0) and reset there."),
    ("ffffb68c", "misfire_counter_bank1_b", "uint16", "00026a42",
     "Bank1 second counter; rotor-bit source in 0x445ba (cb6f) and reset there."),
    ("ffffb68e", "misfire_counter_bank0_b", "uint16", "00026a42",
     "Bank0 second counter; rotor-bit source in 0x445ba (cb70) and reset there."),
    ("ffffb694", "misfire_any_event_tick", "uint8", "00026b34",
     "Set by 0x26b34 when any per-rotor event flag fired this tick; gates the sustained window 0x44436 (DAT_ffffcb68)."),
    ("ffffb69c", "misfire_supply_enable", "uint8", "00026fc0",
     "0 when battery 0xffffb590 < 11.0 (pool 0x75474) or fault persistence b6a4/b6a6 set, else 1 (0x26fc0). Gates the 400/2000-tick counters 0x28b10/0x28b50, both event arms 0x27fb4/0x28022 and the count-floor lookup 0x4499c."),
    ("ffffb6c6", "misfire_cell_learned", "uint8", "000271b0",
     "Set by e2ram_learned_table_learn_gate 0x271b0 only when the current cell flag (0xffff8548+cell*2+bank*0x88, pool 0x27270) is set and a learned neighbour cell covers the current RPM; gates the residual filter 0x2837c and the event arm 0x27fb4."),
    ("ffffba04", "misfire_learn_hold", "uint8", "00027306",
     "Learn-hold counter: decremented by 0x27306 once per odd sector (b660==1); gates the learn 0x276ec (ba04!=0 && ba06==0) and the sustained gate 0x273d4."),
    ("ffffba24", "misfire_event_flag_a", "uint8[2]", "00027fb4",
     "Per-rotor (sector parity) misfire event flags: set by 0x27fb4 when (b53a==1 || load >= ba28) && b69c==1 && b6c6==1 && ba40 > ba78; checked/cleared by 0x447e2; counted by 0x26a42 into 0xffffb688-0xffffb68e; DTC-evaluated by 0x44b46/0x445ba -> P0300/P0301/P0302."),
    ("ffffba26", "misfire_event_flag_b", "uint8[2]", "00028022",
     "Secondary per-rotor event flags on the DAT_ffffba50/0xffffba80 path (0x28022); checked/cleared by 0x4489c (load-limit thresholds)."),
    ("ffffba28", "misfire_load_floor", "float", "00027fb4",
     "DAT_ffffba28 = lookup_2d(rpm, tbl 0x6a6b8 [17 cells, 700..8500 rpm]) — all 17 cells are 0 in this ROM (cells @ 0x75738), so the arm load floor is 0.0 and the load condition is vacuous outside neutral. Load floor for the primary event arm 0x27fb4 (bypassed in neutral b53a==1). Pool 0x28074=0xffffba28."),
    ("ffffba30", "misfire_residual", "float", "00028198",
     "DAT_ffffba30 = DAT_ffffba2c - learned value (DAT_ffffba64+4*parity): excess sector-speed deviation above the learned baseline, per rotor bank (0x28198)."),
    ("ffffba34", "misfire_residual_filtered_bank0", "float", "0002837c",
     "Filtered DAT_ffffba30 for rotor bank 0 (0x2837c, rx8_first_order_filter k=0.125) when b6c6==1 (cell learned), else 0."),
    ("ffffba38", "misfire_residual_filtered_bank1", "float", "0002837c",
     "Filtered DAT_ffffba30 for rotor bank 1 (0x2837c)."),
    ("ffffba40", "misfire_excess_deviation", "float", "0002837c",
     "DAT_ffffba40 = max(0, DAT_ffffba3c): the excess deviation above the learned baseline; thresholded by 0x447e2 (RPM thresholds) and armed via 0x27fb4 against ba78."),
    ("ffffba44", "misfire_excess_deviation_delayed", "float", "00028198",
     "DAT_ffffba48 = DAT_ffffba44; DAT_ffffba44 = DAT_ffffba40 (0x28198): one-tick delay of the excess deviation used by the 0x447e2 threshold check."),
    ("ffffba50", "misfire_deviation_now", "float", "0002842c",
     "DAT_ffffba50 = max(0, DAT_ffffba4c): current sector-speed deviation (0x2842c); secondary arm threshold vs ba80 (0x28022) and sustained window bound (0x44436)."),
    ("ffffba54", "misfire_deviation_d1", "float", "0002842c",
     "One-tick-delayed copy of DAT_ffffba50 (0x2842c: ba54 = ba50, ba58 = ba54); load-threshold check operand in 0x4489c."),
    ("ffffba58", "misfire_deviation_d2", "float", "0002842c",
     "Two-tick-delayed copy of DAT_ffffba50 (0x2842c); load-threshold check operand in 0x4489c (cb94*ba54 < ba58)."),
    ("ffffba60", "misfire_high_rpm_active", "uint8", "000280be",
     "Set by 0x280be when rpm >= 5000.0 (compare result ba70, 5000.0 float @ ROM 0x75754); in 0x2853c/0x28648 it selects the NO-OFFSET threshold form (the secondary-air offset ba94/ba98 is dropped; the coolant multiplier feeds both forms), and 0x26d70 zeroes the enable-window persistence counter 0xffffb6bc while set."),
    ("ffffba78", "misfire_threshold_a", "float", "0002853c",
     "Speed-method per-tick threshold (one-tick delayed ba74): 3D tbl 0x6a630 (load x rpm) x coolant multiplier (tbl 0x6a5e0/0x6a5f4) plus the secondary-air offset ba94 (40.0/40.0/0.0 by flags 0xffffa6b7/a6b8/a6b9, ROM 0x74d38/3c/40) when ba60==0, offset dropped when ba60!=0; computed by 0x2853c (fmac 0x285ce / fmul 0x285ee). Arm comparison ba40 > ba78 in 0x27fb4."),
    ("ffffba80", "misfire_threshold_b", "float", "00028648",
     "Fdt-method threshold (delayed ba7c): 3D tbl 0x6a644 x coolant tbl 0x6a608/0x6a61c plus offset ba98 (ROM 0x74d44/48/4c) when ba60==0, dropped when ba60!=0; computed by 0x28648 (fmac 0x286da / fmul 0x286fa); compared against ba50 in 0x28022."),
    ("ffffba9c", "misfire_window_400", "uint16", "00028b10",
     "400-tick window counter (wraps at 400 = 0x190) counted while b69c==1, zeroed on d1c5; the 400-tick evaluation fires at ==400 (0x26aa0/0x44b16/0x44b46)."),
    ("ffffba9e", "misfire_window_2000", "uint16", "00028b50",
     "2000-tick window counter (wraps at 2000 = 0x7d0) counted while b69c==1; the 2000-tick evaluation fires at ==2000 (0x26aa0/0x4458a/0x445ba)."),
    ("ffffb690", "misfire_event_count_400", "uint16", "00026aa0",
     "Snapshot at ba9c==400: max(cb78, cb7c) (0x26aa0); compared in the 400-tick DTC evaluation 0x44b46."),
    ("ffffb692", "misfire_event_count_2000", "uint16", "00026aa0",
     "Snapshot at ba9e==2000: max(cb7a, cb7e) (0x26aa0); compared in the 2000-tick DTC evaluation 0x445ba against cb72 and the rpm-lookup product."),
    ("ffffcb60", "misfire_sustained_counter_a", "uint16", "00044436",
     "Noise count cat, bumped by 0x44436 (saturate 1000) on ticks where the fdt value ba50 lies in the noise band cb64 <= ba50 <= ba80 with the enable/gear/rpm-vss conditions; consumed by 0x273d4, 0x44b46 (scaled >= cb60) and reset at the 400-tick window end."),
    ("ffffcb62", "misfire_sustained_counter_b", "uint16", "00044436",
     "Noise count emis (0x44436, saturate 1000); compared in the 2000-tick evaluation 0x445ba (scaled >= cb62) and reset at the 2000-tick window end."),
    ("ffffcb68", "misfire_sustained_decay", "uint8", "00044436",
     "Noise hold: set to 40 (u16 @ ROM 0x7bf54 via pool 0x44554) by 0x44436 when any event fired this tick (b694), decrements while > 0 otherwise (cmp/pl strict >0 at 0x4452e); part of the noise-count gate."),
    ("ffffcb6c", "misfire_dtc_rotor_bits", "uint8", "000445ba",
     "Emis detail bits assembled in 0x445ba from cb70<<1 | cb6f (>90% share rule: share = b692*0.9, float @ ROM 0x447a4); passed to 0x44724 as the dtc_set_fault detail argument and accumulated response-side into the mask struct 0xffff8fa0 (bit0 -> P0301, bit1 -> P0302, multi-bit -> P0300)."),
    ("ffffcb6d", "misfire_dtc_pending", "uint8", "000445ba",
     "Set by 0x445ba on window PASS (b692 < cb72 or scaled < cb62); 0x44724 then reports slot 1 with status 4 (or 2 on drive cycle). Not a pending flag."),
    ("ffffcb6e", "misfire_dtc_confirmed", "uint8", "000445ba",
     "Set by 0x445ba on window FAIL (b692 >= cb72 and scaled >= cb62); 0x44724 then reports slot 1 with status 1 and the detail bits cb6c. Not a confirmed flag."),
    ("ffffcb72", "misfire_threshold_2000", "uint16", "0004458a",
     "Emissions fail count: 100 (u16 @ ROM 0x7c274) when fuel 0xffffcf90 >= 0.0, else 255 (@ ROM 0x7c276), written by 0x4458a at ba9e==2000; compared against b692 in 0x445ba."),
    ("ffffcb78", "misfire_rpm_counter_a", "uint16", "000447e2",
     "Speed-method confirmation counter cat, bumped by 0x447e2 while the previous firing flag survives the neighbor isolation (speed ratios cb8c/cb90 are all 0.0, so this counter effectively never bumps); snapshotted to cb80 by 0x4493a and into b690 by 0x26aa0."),
    ("ffffcb7a", "misfire_rpm_counter_b", "uint16", "000447e2",
     "Speed-method confirmation counter emis (0x447e2); snapshotted into b692 by 0x26aa0 at ba9e==2000."),
    ("ffffcb7c", "misfire_load_counter_a", "uint16", "0004489c",
     "Fdt-method confirmation counter cat, bumped by 0x4489c while the previous firing flag survives (fdt ratios cb94/cb98 nonzero); snapshotted to cb82 by 0x4493a and into b690 by 0x26aa0."),
    ("ffffcb7e", "misfire_load_counter_b", "uint16", "0004489c",
     "Fdt-method confirmation counter emis (0x4489c); snapshotted into b692 by 0x26aa0 at ba9e==2000."),
    ("ffffcb8c", "misfire_threshold_rpm_a", "float", "00044a78",
     "Speed ratio A from tbl 0x6b9f4 (12-cell rpm map, axis 0x7c43c = 780..8500) — all cells 0.0 in this ROM, so the speed method cannot confirm; used by 0x447e2 as cb8c*ba44 vs ba48. Second ratio DAT_ffffcb90 from tbl 0x6ba00 (also all-zero)."),
    ("ffffcb90", "misfire_threshold_rpm_b", "float", "00044a78",
     "Speed ratio B from tbl 0x6ba00 (12-cell rpm map, axis 0x7c49c) — all cells 0.0; used by 0x447e2 as cb90*ba44 vs ba40."),
    ("ffffcb94", "misfire_threshold_load_a", "float", "00044a9e",
     "Fdt ratio A lookup (tbl 0x6ba0c, 12-cell rpm map, data 0.30..0.75) -> DAT_ffffcb94; used by 0x4489c as cb94*ba54 vs ba58. (The upstream defs name these 'Load Limit A/B', but the axis is rpm and the cells are dimensionless neighbor ratios.)"),
    ("ffffcb98", "misfire_threshold_load_b", "float", "00044a9e",
     "Fdt ratio B lookup (tbl 0x6ba18, 12-cell rpm map, data 0.60..0.95) -> DAT_ffffcb98; used by 0x4489c as cb98*ba54 vs ba50."),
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
    """Rewrite preserving original lines byte-exactly; only appended rows are new."""
    with path.open('w', newline='', encoding='utf-8', errors='surrogateescape') as f:
        f.write('\t'.join(fields) + '\n')
        for r in rows:
            raw = r.get('_raw')
            if raw is not None:
                f.write(raw + '\n')
            else:
                f.write('\t'.join(r.get(k, '') for k in fields) + '\n')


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
    if not conflicts and added_fn:
        write_rows(p, ['address', 'alias', 'confidence', 'evidence'], rows)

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
    if not conflicts and added_ram:
        write_rows(p, ['address', 'alias', 'type', 'reader', 'evidence'], rows)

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
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1). Report: docs/subsystem-logic/misfire_detection_report.md.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in FUNCTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in RAM},
        'rom_unchanged': True,
        'ghidra_database_updated': False,
    }
    (b / 'metadata/misfire_detection_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'ram_rows_added': added_ram,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
