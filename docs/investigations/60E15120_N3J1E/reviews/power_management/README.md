# Power management / watchdog / main relay — review evidence (60E15120_N3J1E)

Evidence for [`docs/subsystem-logic/power_management_report.md`](../../../../subsystem-logic/power_management_report.md)
and the label record
[`data/labels/60E15120_N3J1E/power_management_labels.json`](../../../../../data/labels/60E15120_N3J1E/power_management_labels.json).

## What was checked

- **Internal WDT keyed access idiom.** TCSR/TCNT/RSTCSR write keys per
  `Sh7055h.pdf` §13.2.4 (TCNT key 0x5A, TCSR key 0xA5, both word-writes to
  0xffffec10; RSTCSR at 0xffffec12 with 0x5A for RSTE/RSTS, 0xA5+0x00 for WOVF).
  `wdt_keyed_reset` 0x572 (and the structurally identical 0x1364) writes
  RSTCSR=0x5a1f, then the word 0x5a00 to 0xffffec10 (a **TCNT** reload to 0,
  not a TCSR write), then the low word of a long pool (0xa53c) stored as a
  word write to TCSR in the rts delay slot. `wdt_disable`
  0x5024 writes TCSR=0xa518 (TME=0). TCSR bit layout per §13.2.2: bit7 OVF,
  bit6 WT/IT, bit5 TME, bits4-3 reserved-read-1, bits2-0 CKS; 0x3c =
  WT/IT=0 (interval timer mode), TME=1, CKS=100 → overflow interval 3.3 ms at
  φ=40 MHz (§13.2.2 clock table).
- **Poll service.** 0x31c and 0x11cc read TCSR, test bit 0x80 (OVF); on OVF
  they keyed-write 0xa53c (clear OVF, keep running) and XOR PBDR_W
  (0xfffff738) with 0x8000 — the PB15 toggle. 0x11cc additionally increments
  the u16 at 0xffffdfa0 (saturating at 0xffff, long pool 0x1290) and returns it
  in the rts delay slot. Callers from `callgraph.tsv`: 0x11a, 0x5b0, 0x6c8 →
  0x31c; 0x1378 (main loop) → 0x11cc every iteration.
- **Main-loop thresholds** in 0x1378: r8 = pool 0x143a = 0x5f6 (counter ≥ 0x5f6
  without the immobilizer-auth flag → `ref_handleException_` 0x16dc), r9 =
  0x2e (mov #0x2e at 0x1382; counter ≥ 0x2e with auth → drop auth + clear the
  counter via 0x11c4). Entry clears the counter (pool 0x1438 = 0x11c4).
- **WDT ITI vector attribution (correction).** VBR = 0x7fc50 (ldc at 0xd206,
  long pool 0xd2c0). IVT slot = VBR + 4·vec_no. `Sh7055h.pdf` table 7.3 lists
  WDT ITI at vec 224 (offset 0x380 → slot 0x7ffd0 = u32 0x3220 → trampoline
  0x3220 → 0x3238 ctx save → 0x5ec8, body `bra 0x5348` with r4 = 0xe0) and
  offset 0x358 (vec 214, slot 0x7ffa8 = 0x30b8 → 0x5e0c, r4 = 0xd6) as SCI3
  TXI3. The earlier docs said "WDT ITI = 0x7ffa8 / vec 214" — corrected: both
  slots are fatal traps, but only vec 224 is the WDT ITI. IPRL = 0x9909
  (written by `ref_setRegisters` 0x4d2e) leaves the WDT ITI priority
  bits[7:4] = 0, so the ITI is masked and OVF is serviced purely by polling; if it ever fired, 0x5ec8 →
  0x5348 deliberate halt.
- **External watchdog heartbeat PB15.** `external_wdt_heartbeat_pulse` 0xa850:
  SR mask 0xe0, PBDR |= 0x8000, busy-wait 0x96×8 (0x239c), PBDR &= 0x7fff,
  busy-wait, SR restore. Callers: 0x60c8 (sensor poll), 0x9ea2 (key-off wait
  loop), 0xb99c, 0xd2f6 (E2RAM/flash block writes), 0xd518 (shutdown RAM
  swap). Plus the OVF-driven toggles in 0x31c/0x11cc. Port setup: PBIOR =
  0xf484 (bit15 output), PBCRH = 0x1450 (bits[15:14]=00 → GPIO) — pools in
  0x50aa/0x51c8.
- **Main relay hold PD11.** `relay_hold_output_pd11` 0x251d0: 0xffffb574 =
  (0xffffccc1 != 1); under SR mask 0xe0 drives PDDR_W (0xfffff746) bit 0x800
  via 0x4bbc. Callers 0x22f54 (init batch from 0x1102a) and 0x22f86 (slow task
  0x1150e, which also computes 0x48cc0 shutdown_allowed and 0x487d6
  engine-stop conditions). Port setup: PDIOR = 0x29ff (bit11 output),
  PDCRH/PDCRL = 0 (GPIO). Connector-terminal assignment (4E main relay
  control) is board routing, unresolved (D2).
- **Shutdown quiesce.** 0x9e68 `recovery_finalize_set_pf3_halt` → 0x4c80
  `shutdown_peripheral_quiesce`: `ubc_setup_disable` 0x4dee, port setup
  0x50aa, and 0x5024 `wdt_disable` — the internal WDT is stopped before the
  halt; 0x9e68 itself then zeroes all interrupt priorities (0x4cf0, called at
  0x9e94). The external WDT keeps being pulsed by 0x9ea2 while the key pin is
  low.
- **0x4dee is not IPR app defaults.** Its 24-byte body programs the user
  break controller: long pool 0x4e68 = 0x7fffffff to 0xffffec00 (UBARH/UBARL)
  and 0xffffec04 (UBAMRH/UBAMRL), word pool 0x4e4a = 0xe8 to 0xffffec08
  (UBBR), and 0 to 0xffffec0a (UBCR = 0, controller disabled). The IPR app
  defaults incl. IPRL = 0x9909 are written by `ref_setRegisters` 0x4d2e
  (pools 0x4e30–0x4e66), so 0x4dee is `ubc_setup_disable` (high) and its
  thunk 0x4e06 `jump_to_ubc_setup_disable`.
- **Reset-cause path.** 0x624 `boot_clean_marker_check` = (byte 0xffffdfec ==
  0x55); 0x5b0 `wdt_overflow_reset_check(n)` loops n times: reset_cause
  0xffffdfa8 = 0x624(), dispatch 0x364, ring 0x3e0/0x3b0/0x636, and counts
  TCSR OVF via 0x31c; called from 0x4e0 with r4=7 — any overflow selects the
  warm entry (watchdog reset = warm).
- **Dynamic verification** in the SH-2E emulator
  (`tests/test_power_management_dynamic.py`, 8 passed): boot logs PB15
  heartbeat toggles; 0x31c clears OVF + toggles PB15 only when OVF set; 0x11cc
  counts (saturates 0xffff) and returns the counter; 0x11c4 clears it; 0x5024
  reads back TCSR=0x18 (TME=0); 0x572/0x1364 re-key TCSR=0x3c; 0xa850 pulses
  PB15 high→low; 0x5ec8 reaches `fatal_interrupt_trap` 0x5348 with r4=0xe0.
- **Raw-bin re-verification**: every pool word / instruction word / symbol
  above re-read from the ROM by
  [`verify_power_management_chain.py`](../../../../../utilities/scripts/rx8-pcm-pipeline/verify_power_management_chain.py)
  — log [`rawbin_reverify_log.txt`](rawbin_reverify_log.txt) (89/89 pass).
- **Static tests**: `tests/test_power_management.py` (22 tests) — ROM hash,
  IVT slots, trap bodies, pool words, callgraph edges, labels-JSON↔TSV
  coverage, export integration.

## Unresolved

- PB15 → external watchdog chip → power-cut routing is board-level, unverified
  (design doc §5.6 note; discrepancy D2 for pin↔terminal routing). The firmware
  only establishes the PBDR bit 0x8000 toggles/pulses.
- Wall-clock periods: the 3.3 ms OVF interval and the 0x2e/0x5f6 counter
  thresholds are computed at φ=40 MHz (manual table value); the PCM's φ is not
  pinned in this repo, and emulator cycles are not real time.
- 0xffffdfa0 is multi-purpose: initial SP (u32@ROM 0x4), u16 WDT OVF event
  counter (0x11cc), and the immobilizer diag bit read by 0x16b20 — kept under
  the existing `immo_diag_bit` alias (immobilizer subsystem owns it); the WDT
  counter role is documented here and in the report.
- 0x1364 (warm-path duplicate of 0x572) is intentionally not aliased in the
  TSVs: its export file stem `ref_resetWatchdog_` is shared with 0x572 and an
  alias would cross-rename 0x572's body. Tracked as a code entry point in
  `power_management_labels.json`.
