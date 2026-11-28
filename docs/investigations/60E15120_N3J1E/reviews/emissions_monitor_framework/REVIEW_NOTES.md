# Emissions monitor framework — review notes

Method, in order:

1. Anchors: DTC slot tables `0x7df42` (id→slot) and `0x7e560` (slot→code) were
   dumped from the raw ROM to get the internal ids for the emissions codes:
   `0x2c`→P0420, `0x2d`→P0441, `0x2e`→P0442, `0x2f`→P0443, `0x30`→P0446,
   `0x31`→P0455, `0x32`→P0456, `0x59`→P2096, `0x5a`→P2097. Callers of the
   set-fault thunk `0x5fd38` came from `callgraph.tsv`; the id in `r4` was read
   from the jsr delay slot (`mov #imm,r4` after each `jsr @rN`) in the
   disassembly, cross-checked against the decompiled call arguments.
2. The monitor hosts were found by walking the callgraph upward: `0x43e64`
   (P0420) and `0x4a84e` (P2096/97) ← `0x390fc` ← `0x117ac` ← task[11] `0x6584`;
   `0x541f0` (EVAP dispatch) ← `0x3957c` ← `dtc_fault_service_batch` `0x118d0` ←
   task[13] `0x65b2`; `0x3b1b2` (P0443) ← `0x38e12` ← `0x114d0` ← task[8]
   `0x648e`. Task entries re-read from the ROM task table at `0x4990`.
3. Readiness/MIL: the Mode 01 service record (`0x5eb40`, service 0x01 →
   `0x6581c`) was followed to the PID jump dispatcher `0x54d90` (table base
   pool `0x54e34` = `0x5ea08`, 8-byte records); PID 0x01 → `0x54dd2`, whose four
   byte encoders `0x55278`/`0x552a0`/`0x552a6`/`0x552ac` were read instruction by
   instruction; their pool words resolve to `0x5fa74` (count), `0x3db54` (cell
   reader), `0xffff8fd8` (MIL cell), `0x0080`, `0xffffd288`/`0xffffd289` and the
   five byte-D cells. The cell primitive `0x3db54` was decoded with its callees
   (`0x3920` SR mask, `0x3de68` change dispatch → `0xffffc63c`, `0x3934`
   ref_setSR). Writers of the readiness bytes and MIL flag (`0x5a020`,
   `0x5a0a2`, `0x5a130`) were taken from the `0x118d0` batch call list and
   re-read; the clear path Mode 04/UDS 0x14 → `0x55992` → `0x5fd84` from
   `dtc_control_report.md` and re-verified at instruction level.
4. Catalyst and EVAP monitor bodies were read in the decompiled export and at
   instruction level (filters, window counters, thresholds via descriptor
   decode, fcmp polarity, jsr delay-slot ids); all cited constants and
   descriptors were re-read from the raw ROM into the verifier (142 checks).
5. Labels: new generator `review_emissions_monitor_labels.py` owns the
   `emissions_monitor` record; the two pre-existing `candidate_purge_*`
   labels were promoted via `review_candidate_promotions.py` after the record
   carried high-confidence evidence. Fold-back chain
   `annotate_source_review.py` → `integrate_reviewed_names.py` →
   `refine_comment_merge.py` re-run to the fixed point;
   `tests/test_reviewed_name_foldback.py` green.

Open questions: AN9 as fuel-tank-pressure input is dataflow-inferred (no wiring
doc); the vent-valve driver was not located (P0446 is pressure-response only);
the exact owners of readiness flags `0xffffd190`/`0xffffd19c`/`0xffffd1a8` and
of P0441's deviation floats were not individually traced; no emulator run
covers this subsystem (static analysis only).
