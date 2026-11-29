# Emissions monitor framework — review evidence (60E15120_N3J1E)

Evidence for [`docs/subsystem-logic/emissions_monitor_framework_report.md`](../../../../subsystem-logic/emissions_monitor_framework_report.md)
and the label record
[`data/labels/60E15120_N3J1E/emissions_monitor_labels.json`](../../../../../data/labels/60E15120_N3J1E/emissions_monitor_labels.json).

## What was checked

- The shared framework was traced end to end and re-read in the raw disassembly:
  task table `0x4990` (task[8] `0x648e`, task[11] `0x6584`, task[13] `0x65b2`) →
  batches `0x117ac` / `0x118d0` `dtc_fault_service_batch` / `0x114d0` →
  `slow_monitor_eval_batch` `0x390fc`, `evap_monitor_eval_batch` `0x3957c`,
  `evap_pressure_frontend_batch` `0x38e12`; DTC id→slot→code via `0x7df42`/
  `0x7e560`; set-fault thunk `0x5fd38` → `0x5fe20`; Mode 01 PID 01 path
  `0x6581c` → `0x54d90` (table `0x5ea08`) → `0x54dd2` → `0x55278`/`0x552a0`/
  `0x552a6`/`0x552ac`; readiness bytes `0xffffd288`/`0xffffd289` (writers
  `0x5a020`/`0x5a0a2`), MIL flag `0xffffd286` (writer `0x5a130`), checksummed-cell
  primitive `0x3dc70`/`0x3db54`/`0x3de68` and the five readiness cells
  `0xffff8fc0`–`0xffff8fde` + MIL cell `0xffff8fd8`; clear path Mode 04
  `0x660d0` / UDS 0x14 `0x558ac` → `dtc_clear_begin` `0x55992` → `0x5fd84`.
- Catalyst monitor: `0x43c08`/`0x43b2c`/`0x43ba6` enable chain →
  `catalyst_efficiency_evaluate` `0x43e64` (P0420, id `0x2c`, jsr delay slots
  `0x4434c`/`0x4439e`) and post-cat trim `0x4a1fa`…`0x4a84e` (P2096/P2097, ids
  `0x59`/`0x5a`, delay slots `0x4a864`/`0x4a8b4`/`0x4a8c6`/`0x4a8dc`).
- EVAP monitor: front-end `0x4e802` (AN9 `0xffff9ef6`, `>>6` then ×5/1024) /
  `0x4f444` / `0x4f510` / `0x4f59a`; fuel window `0x4e692` (15–85 %, called from
  `0x3957c`); leak test `0x4fb54`, `0x50c8c`,
  `0x50d98`, `0x50018`, `0x50b58`, `0x5104a` (P0456), `0x50250` (P0455),
  `0x504e0` (P0442), `0x522bc`/`0x5243a` (P0446), `0x518c4`/`0x517ce` (P0441),
  `0x52476` (P2401/P2402); dispatcher `0x541f0` with delay-slot ids `0x2d`–`0x32`;
  purge circuit: PADR_W bit 0x800 (PA11) read by `0x3ae50`/`0x3ae70`, debounce
  `0x3b02c`, setter `0x3b1b2` (P0443); purge actuator
  `0x21b8a` → `0x21d8a`/`0x21c14` → `0xffffb2f0` → `0x25120` → `0xffff9f3c` →
  `atu_ch4_pwm_isr` `0x567a` → GR4B `0xfffff4c4`.
- Raw-bin re-verification of every cited pool word, instruction word, constant,
  table descriptor and peripheral symbol:
  [`rawbin_reverify_log.txt`](rawbin_reverify_log.txt) — 172/172 PASS, produced
  by
  [`utilities/scripts/rx8-pcm-pipeline/verify_emissions_monitor_chain.py`](../../../../../utilities/scripts/rx8-pcm-pipeline/verify_emissions_monitor_chain.py)
  (ROM SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`).
- Static label tests: `tests/test_emissions_monitor_framework.py` —
  function-index membership, TSV/JSON mirroring, ROM-byte verification of the
  cited anchors, and regeneration tests re-running the label generator and the
  verifier.
- Corrections recorded in the report §4.3: `0x22144` is fuel open-loop (not
  EVAP); `0x4d0d0` is not EVAP; set-fault mode 2 is heal, not confirm; the raw
  u16 `0xd288`/`0xd286` matches at `0x39170`-area addresses are opcode words,
  not pool references.
