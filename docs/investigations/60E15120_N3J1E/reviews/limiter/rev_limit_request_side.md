# Rev-limit / fuel-cut REQUEST side — ROM 60E15120_N3J1E

Scope: request side of the limiter subsystem only (who computes the limit, who
requests cut, how params flow). Consumers (injector/spark execution) are out of
scope except where they read the request flags. All addresses are ROM 0x
addresses in 60E15120_N3J1E unless noted. Label strength per the ladder:
existing `ref_`/accepted-TSV labels keep their strength; new names below are
`candidate_` unless already in `accepted_ram_aliases.tsv` /
`accepted_function_aliases.tsv`.

Evidence files (same dir):
- `disasm_rev_limit.txt` — annotated disassembly: 0xeefa, 0xedc4, 0xe2d4, 0x20df0,
  0x11b7e, 0x20e40 call site, 0xf960, 0x84c2, 0xff04.
- `disasm_e910_decision.txt` — annotated disassembly of 0xe910 (0xe910–0xed70).
- `tables_limiter.md` — table/descriptor layouts + constant dumps.
- `ram_map_request_side.md` — RAM cell map (writers/readers).

## Request-side dataflow (top-down)

```
LIMIT (written by 0xe560, called from fueling_condition_flags_task 0x211fe @0x211fe):
  0xffffa448 = a458 + a46c      (a458 = 2D tbl 0x68f48 on engine-running-timer
                                 a424 + modifiers +5000/+10000/+1500...;
                                 a46c = 2D tbl 0x68f80 (neutral, by coolant a98c)
                                 or 3D tbl 0x68fa8 (in gear, coolant x gear a461))
  0xffffa44c = a454 + a45c      (a454 = 300.0 not cranking / 500.0 cranking below
                                 a448; a45c = 3D tbl 0x68fc4 in-gear margin,
                                 min-clamped 200.0)
  (0xe560 also writes candidate_ a461 gear byte, a462, a48c, a468, a499, a496)

REV-LIMIT STATE (0xeefa = ref_ calculateRevLimiterFuelCut, label addr 0xeefe,
  entry 0xeefa, called from fueling_main_task 0x20e40 @0x20e78 via pool 0x21020):
  reads rpm 0xffffb548 (float); hysteresis flags:
    0xffffa4ab = rpm >= 5500.0 (clear < 5300.0)   [ROM 0x6c744/0x6c748: 5500/200]
    0xffffa4ac = rpm >= 9000.0 (clear < 8800.0)   [ROM 0x6c74c/0x6c750: 9000/200]
  writes rev_limit_state_a/b/c = 0xffffa4a4 / 0xffffa4a5 / 0xffffa4a8
  (a4a8 u16 saturate+1 via 0x2460 when over limit; thresholds 275/450 at
  ROM 0x6c736/0x6c738), gated on coolant_below_18c_flag a4a6,
  rev_limit_countdown_active a4aa, neutral b53a.
  (0xee64 rev_limit_fuel_cut_init clears a4a4/a4a5/a4a8 when 0xffff9f8c==1;
   0xee82 rev_limit_conditionals computes a4a6/a4aa/a4ae — accepted TSV.)

LIMITER DECISION (0xe910 FUN_0000e910, 946 B, called from 0x2114a @0x2114a,
  called from dbw_task9_batch 0x1150e @0x1150e, from knock_sensor_fault_task
  0x64ba):
  limit = 0xffffa44c + 0xffffa448 (fr12+fr13 at 0xe996)
  coolant margins: 0xffffa484 = 3D tbl 0x68fe0 (coolant a98c x gear-decode a461),
                   0xffffa488 = 3D tbl 0x68ffc (same axes)   [0xe9a4-0xe9c0]
  hysteresis flags: a450 (load vs tbl 0x68f34(rpm) + 0.015), a49a/a49b
  (rpm/predicted-rpm b55c vs limit, clear at a448), a49c/a49d (vs limit -
  a484/a488), a49e (b41c vs a470*a474, 2D tbls 0x6a4dc on predicted rpm b55c,
  0x6a4f0 on IAT addc), a49f/a4a0 (rpm >= 3000/2800, ROM 0x6c2d8/0x6c2e0)
  a463 = engine_running a428 && !d26a && (cranking aa62 || a450)
  mode r12 = 2 if (a463==0 || a49b==0) else 1 if a49a==1 else 0
  a48e = threshold word: AT (b534==0 && ca4c==1) ? word[0x6c29a] : word[0x6c29e]
        (0 if the a49f/a4a0 rpm>=3000 flag is clear; 0xffff fallback at 0x6c2a0)
  REQUESTS (the writes this task is about):
    0xffffa465 fuel_cut_request_b (accepted label) =
      0 if (r12==2 && (neutral b53a || a49d==0 || (a49e && (cranking==0 || a49b))))
           || fuel_cut_allowed a964 || 0xffffcc71 || dsc_torque_limit_active b2cf
      1 if (r12==1 && a48e <= a490)
           || (in gear && ((a49e==0 && a48e<=a492) || (cranking && a48e<=a494 && a49a==0)) && a49c)
    0xffffa464 fuel_cut_request_a (accepted label) =
      0 if r12==2; else 1 if (r12==1 && a465==1 && a460 <= a498)
  counters: a498 sat+1 while a465; a490 sat+1 u16 while r12==1;
            a492 sat+1 while a49e==0; a494 sat+1 while cranking. (0xed12-0xed6e)

ARBITRATION (0xedc4 fuel_cut_arbitration, called ONLY from 0x20df0):
  reads requests a464/a465, param r4 (phase), prev mirrors a4a2/a4a3:
    a464==1            -> a444=a445=1 (both, unconditional)      [0xedd6-0xede4]
    else a465==1       -> param in {6,18}: a444=1,a445=0;
                          param in {0,12}: a444=0,a445=1
                          (gated additionally on a4a3 / a4a2 mirrors)
  stores mirrors a4a2=a464, a4a3=a465, then tail-jmp 0xe2d4 (pool 0xee60).

BITMASK (0xe2d4 fuel_cut_bitmask_build, tail-called by 0xedc4; also called by
  0x1de6c, 0x2ca10, 0x4737a, 0x34a04):
  bit0 of 0xffffa430 = OR of {a444, a4a4, a964, c99c, cc71, bc86, cc72, ca45,
                              cdbe, cdbf, cdc0, cdc1, c1d0}
  bit1 of 0xffffa430 = OR of {a445, a4a5, a964, c99c, cc71, bc87, cc73, ca45,
                              cdbe, cdbf, cdc0, cdc1, c1d0}
  stores word r4 to 0xffffa430 (0xe434-0xe438).

PHASE SCHEDULER (0x20df0 FUN_00020df0, 80 B; called ONLY from 0x11b7e @0x11b8e,
  called from ref_task1_ 0x65f6 @0x65f6 with param = ref_getRotorNumberForControl_(0)
  (0xa266); task entries have no callgraph callers — dispatched from the OS task
  table):
  raises interrupt mask (jsr 0x3920, r4=0x10), then IF param in {0,6,12,18}
  (tst/cmp at 0x20e00-0x20e1a) jsr 0xedc4 via POOL WORD 0x20ffc = 0x0000edc4,
  r4=param  [0x20e1e-0x20e22]; then jsr 0x4737a (ref_fuelCutSomethingSomething,
  per-rotor cut levels cc70/cc74/cc75 + 0x2cb08), jsr 0x2ca10 (bc83->bc84/bc85,
  calls 0xe2d4), jsr 0xf4d8 (phase bookkeeping 0xffffa570..., reads 0xff04);
  restores mask (0x3934).

EXECUTION (apply cut per phase) — 0xf960 ref_somethingFuelCutRelated(146 B),
  callers: 0xf91e (loops param 0..1) <- 0x21106 <- 0x11c78; and 0x21124
  <- 0x11c84 (no callgraph caller; likely task-dispatched):
  mask = 0xff04() = word 0xffffa430 (0xff04 is 6-B rts reading 0xffffa430);
  if (mask & u16[0x4e27c + 2*param])  [bitmask 1<<param, 0x4e27c.. = 0001,0002,0004,...]
    for i in 0..2: if byte[0x4e2ce + 3*param + i] == 1:
        0x84c2 (4-B thunk: bra 0x8b4c) with r4 = byte[0x4e2c8 + 3*param + i]
        (channel id 0..5), r5 = int(fr4 / 0.25)  [f960 divisor const ROM 0xfa90 = 0.25]
    0x8b4c FUN_00008b4c = per-channel ATU-II injector pulse scheduler
    (DCNT8A/TIER8/TSR8/DSTR, arrays 0xffffa010/a014/a018, latency 0xffffa094)
    -> schedules/cancels the injection pulse for that channel.
  then 0xffffa56c = 1 (via tail 0xfa06).

DECEL-CUT REQUESTS (separate request source feeding a964, which clears a465 in
  0xe910 and feeds the 0xe2d4 bitmask directly):
  0x188a4 (called from fueling_slow_task 0x21246 @0x21246 <- slow_task_batch_main
  0x117ac): hysteresis flags a978 (vss>=3), a979 (coolant>=105), a97a (rpm>=5000),
  a97b (rpm>=1000); writes decel_cut_request_a 0xffffa96a (accepted label).
  0x18aea (called from 0x21434 @0x21434 <- dtc_fault_service_batch 0x118d0):
  flags a980 (rpm>=8500/8400), a981 (3000/2900), a982/a983 (1300/1200);
  writes decel_cut_request_b 0xffffa96c.
  0x18db8 (also from 0x21434): countdown a968 (0x36ef when a966), writes a965.
  0x18cfe fuel_cut_rpm_condition (called from fueling_slow_task @0x21246):
  a97c = rpm>=2500 (clear <1700... actually 2500/1700 hyst), a97d = rpm>=1700
  (clear <1100); writes fuel_cut_allowed 0xffffa964 =
  (a96a && a97c) || (a96c && a97d).  [accepted TSV: a964 = (a96a && rpm>=2500) ||
  (a96c && rpm>=1700)]
```

## Key facts confirmed from disassembly

- 0x20df0 calls 0xedc4 through pool word **0x20ffc = 0x0000edc4**, only for
  param ∈ {0,6,12,18} (0x20e00 tst, 0x20e08 cmp 0xc, 0x20e10 cmp 0x6,
  0x20e18 cmp 0x12), with r4 = param (0x20e22). Caller chain:
  ref_task1_ 0x65f6 -> 0x11b7e -> 0x20df0. (The patcher spec's "call site
  0x20df0 via pool word 0x20ffc" is confirmed byte-exact.)
- 0xeefe vs 0xeefa: the `ref_` label `calculateRevLimiterFuelCut` sits at
  **0x0000eefe**, which is the *second* instruction of the function whose entry
  is **0x0000eefa** (`mov #0,r4` at 0xeefa; body 372 B per function_index).
  The label address is 4 bytes into the prologue — keep both addresses tied.
- Writers of the request cells: 0xffffa464/0xffffa465 written **only** by
  0xe910 (0xece2-0xed10); read by 0xedc4 (0xedcc/0xedd0) and mirrored to
  0xffffa4a2/a4a3 at 0xee3a/0xee3c. Writers of the limit cells:
  0xffffa44c/0xffffa448 written **only** by 0xe560 (0xe560 decompile:
  a448 = a458+a46c, a44c = a454+a45c); read by 0xe910 (0xe94a/0xe992).
- Writers of decel requests: 0xffffa96a by 0x188a4, 0xffffa96c by 0x18aea;
  combined into 0xffffa964 by 0x18cfe. 0xa964 is read by 0xe910 (clears a465)
  and by 0xe2d4 (bitmask) and 0x1de6c.
- Limp/MIL-ish flags feeding the shared bitmask 0xffffa430 via 0xe2d4:
  0xffffc99c, 0xffffcc71, 0xffffbc86/0xffffbc87, 0xffffcc72/0xffffcc73,
  0xffffca45, 0xffffcdbe/cdbf/cdc0/cdc1, 0xffffc1d0 (writers incl. 0x1de6c,
  0x429dc, 0x470d0, 0x2c654, 0x2cb08, 0x470b8, 0x474b2, 0x433c2, 0x434ac,
  0x2bdae, 0x4a924 ref_fuelCutVariableInit, 0x10b38, 0x34ae2, 0x34e68) —
  mostly unlabeled (`candidate_`); only 0xffffc1d0 has an accepted
  inferred_ label (PID 0xc124 -> 0x40). Plus rev_limit_state_a/b
  0xffffa4a4/a4a5 (written by 0xee64/0xeefa/0x1de6c) and fuel_cut flags
  0xffffa444/a445 (written by 0xedc4).
- Spark-side consumer of the same flags: 0x12938 reads a444/a445 ->
  0xffffa68a (-> 0x128ac -> 0xffffa689 -> 0x129c0 zeroes per-rotor timing);
  see existing reviews/limiter/README.md.

## Label-strength notes

- `calculateRevLimiterFuelCut` @0xeefe is `ref_` (inherited); body verified
  against ROM at entry 0xeefa. No upgrade proposed.
- `fuel_cut_arbitration` @0xedc4, `fuel_cut_bitmask_build` @0xe2d4,
  `ref_somethingFuelCutRelated` @0xf960, `fuel_cut_rpm_condition` @0x18cfe are
  existing labels; behavior descriptions above match the accepted TSVs.
- New descriptive names used above only for cells already in
  accepted_ram_aliases.tsv (a464/a465 requests, a4a2/a4a3 mirrors, a444/a445
  flags, a96a/a96c decel requests, a964 allowed, a4a4/a4a5/a4a6/a4aa/a4ae,
  b548 rpm). Everything else (a450, a49a..a4a0, a460..a499, a56c, a570...) is
  `candidate_`-strength naming in the decompiled output only — not proposed as
  accepted labels here.
