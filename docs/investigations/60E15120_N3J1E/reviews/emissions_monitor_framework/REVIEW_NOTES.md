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
   descriptors were re-read from the raw ROM into the verifier (172 checks).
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

## Re-verification from the raw bytes

Every address, pool word, immediate, table descriptor and float cited by the
report and the label record was decoded again from
`Stock_ROMs/60E15120_N3J1E.bin` with a standalone SH-2E reader (register-aware
resolution of pc-relative pools, `jsr`/`jmp` targets and store bases), without
going through `firmware_disassembly.asm` or the decompiled export. Findings that
differed from the first draft, each fixed in the report, the label record,
the accepted TSVs and the export:

- `0x4e802` scale: the pool at `0x4e894` holds `0x3ba00000` = 0.0048828125
  (5/1024 per count after three `shlr2` at `0x4e810`-`0x4e814`), not 1/256.
- Checksummed-cell primitive: `0x3dc70` is a single 16-bit `{value, ~value}`
  store with no SR access; the IMASK 0x10 masking belongs to the reader
  `0x3db54` (`0x3920` mask, `0x3934` restore).
- EVAP evaluators call the DTC-status query `ref_getFaultStatus__` `0x66a00`
  with the id in the delay slot; the set-fault calls sit in the dispatcher
  `0x541f0` at `0x5421a`-`0x542cc` (ids `0x2d`, `0x2e`, `0x30`, `0x31`, `0x32`,
  `0x77`).
- `0x4e692` is called from `0x3957c`, not from the front-end batch `0x38e12`.
- PA11 feedback: PADR `0xfffff726` bit 0x800 is read in `0x3ae50`/`0x3ae70`
  (word pool `0x3af5e`/`0x3af60`), which write `0xffffd18c`/`0xffffd18d`/
  `0xffffc583`; `0x3b02c` only debounces the counters `0xffffc57c`-`0xffffc580`
  against 250 (bytes `0x7abe0`/`0x7abe1`).
- Purge enable: no ROM constant backs the earlier "warm-up ≥ 45 s" wording;
  `0x21cde` compares coolant against 65.0 (pool `0x21d3c`) and the engine-on
  timer `0xffffb32c` supplies the warm-up state for `0xffffb318`.

Confirmed unchanged by the re-check: the task-table entries and every batch
chain, the nine id→slot→code words, the 26-call `0x118d0` batch, the readiness
byte writers (`0x5a020` values 7/6/0, `0x5a0a2` values 0x6d/0x69/0x68/0), the
MIL flag writer, the clear prologue `0x55992`, the PID 01 byte encoders with
the byte-D bit map and the AND with byte C, the catalyst decision sites
(`0x4434a`/`0x4439c` with id `0x2c`), the four post-cat trim set-fault sites
(`0x4a864`/`0x4a8b4` id `0x59`, `0x4a8c6`/`0x4a8dc` id `0x5a`), the catalyst
threshold/scale/window tables (`0x6b978`, `0x6b998`, `0x6b984`), the purge PWM
formula (`0x25120` -> `0xffff9f3c`) and the ch4 ISR `0x567a` GR4B writes
(`0x577c`).
