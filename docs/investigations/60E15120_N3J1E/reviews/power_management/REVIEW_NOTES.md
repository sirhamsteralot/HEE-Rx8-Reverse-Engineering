# Power management — sceptical re-review notes (60E15120_N3J1E)

Re-review of the claims in
[`docs/subsystem-logic/power_management_report.md`](../../../../subsystem-logic/power_management_report.md),
looking for what could be wrong.

1. **"WDT ITI vector 0x7ffa8" (prior docs) — corrected.** `Sh7055h.pdf` table
   7.3: offset 0x358 (vec 214, slot 0x7ffa8) is SCI3 TXI3; WDT ITI is vec 224
   at offset 0x380 (slot 0x7ffd0). Both ROM slots point to 6-byte bodies that
   `bra 0x5348` with the vector number in r4 (0x5e0c: 0xd6; 0x5ec8: 0xe0), so
   behavior is unchanged — only the attribution was wrong. Folded back into
   [`docs/learnings.md`](../../../../learnings.md),
   [`docs/architecture/flash-memory-layout.md`](../../../../architecture/flash-memory-layout.md),
   [`os_scheduler_can_ivt_report.md`](../../os_scheduler_can_ivt_report.md),
   [`os_scheduling_deep_dive_report.md`](../../os_scheduling_deep_dive_report.md),
   `os_scheduling_labels.json` and the source-review TSV now carry the
   corrected attribution. The HCAN0 RM0 slot is 0x7ffc8 (offset 0x378,
   vec 222), not 0x7ffa0 — also fixed in
   [`docs/learnings.md`](../../../../learnings.md).
2. **"0x572 writes TCSR=0x5a00" — misread; it is a TCNT reload.** Both TCNT
   and TCSR are written at 0xffffec10 with keyed word writes; key 0x5A selects
   TCNT, 0xA5 selects TCSR (§13.2.4). The 0x5a00 word therefore reloads
   TCNT=0; the following 0xa53c (delay slot, a word write of the long pool's
   low half) sets TCSR=0x3c. The emulator's
   WDT model only honors the 0xA5 key, so under emulation the TCNT reload is
   invisible — noted so the dynamic tests do not depend on it.
3. **"0x31c is the watchdog interrupt handler" — wrong; it is a subroutine.**
   It ends in `rts` and clobbers r0-r4; the firmware polls TCSR OVF and calls
   it (0x11a/0x5b0/0x6c8) or calls 0x11cc from the main loop 0x1378. The real
   ITI (if ever unmasked) is the fatal trap 0x5ec8 → 0x5348. IPRL=0x9909 keeps
   the ITI masked (priority 0).
4. **0xffffdfa0 overloaded cell.** It is the initial SP (u32@ROM 0x4), the u16
   OVF counter incremented by 0x11cc, and the immobilizer "diag bit" read by
   0x16b20. Not renamed here (immobilizer owns the alias); the counter role is
   documented in the report. The 0x1378 thresholds (0x2e auth-drop, 0x5f6
   fatal) compare against this counter.
5. **0x1364 vs 0x572.** Structurally identical 20-byte bodies (same opcodes;
   only pool displacements differ), but an accepted alias for 0x1364 would
   cross-rename 0x572 because both export file stems are
   `ref_resetWatchdog_` — the integrator's rename carry-forward cannot tell
   them apart. Left unaliased on purpose; recorded as a code entry point.
6. **Relay vs DBW relay ambiguity (D2).** PD11 is the only firmware-level
   "relay hold" output in this trace; PF3 is set by 0x9e68 / cleared by 0x9ea2.
   Which package pin reaches terminal 4E (main relay) vs 4C/5H (DBW relay) is
   board routing — not traced; the pinout doc has no chip-pin data.
7. **Heartbeat caller inventory** (callgraph.tsv): 0xa850 ← 0x60c8, 0x9ea2,
   0xb99c, 0xd2f6, 0xd518. The last three are E2RAM/flash write paths that
   pulse the external watchdog per block — they belong to those subsystems,
   listed here only as heartbeat callers (report §4.6).
8. **0x4dee labelled "interrupt_priorities_app_default" — wrong peripheral.**
   The body (0x4dee-0x4e06) loads long pool 0x4e68 = 0x7fffffff and stores it
   to 0xffffec00 / 0xffffec04 (UBAR, UBAMR), stores word pool 0x4e4a = 0xe8 to
   0xffffec08 (UBBR) and 0 to 0xffffec0a (UBCR) — the user break controller,
   disabled at shutdown; it never writes 0xffffed00-0xffffed16. The IPR app
   defaults (incl. IPRL = 0x9909) are written by `ref_setRegisters` 0x4d2e.
   Renamed `ubc_setup_disable` (high), thunk 0x4e06 `jump_to_ubc_setup_disable`;
   the report, memory map, tests and raw-bin checks were re-attributed.
