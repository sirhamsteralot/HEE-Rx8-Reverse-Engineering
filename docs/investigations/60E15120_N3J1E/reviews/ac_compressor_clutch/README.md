# A/C compressor clutch control — review evidence (60E15120_N3J1E)

Evidence for
[`docs/subsystem-logic/ac_compressor_clutch_report.md`](../../../../subsystem-logic/ac_compressor_clutch_report.md)
and the label record
[`data/labels/60E15120_N3J1E/ac_compressor_clutch_labels.json`](../../../../../data/labels/60E15120_N3J1E/ac_compressor_clutch_labels.json).

## What was checked

- The full A/C compressor task chain: `ac_compressor_control_main` `0x2f122`
  (called from `slow_task_batch_main` `0x117ac` via pool `0x11a00`, jsr at
  `0x11822`) calling `0x2eb1c` / `0x2ebda` / `0x2f04c` / `0x2f0c6` /
  `0x2e9a4` / `0x2e89c` / `0x2e840` under SR mask 0x10 (pools
  `0x2f164`–`0x2f184`, all read from the raw ROM).
- The on-gate `0x2e9a4`: every pool word (`0x2ea30`–`0x2ea64`,
  `0x2eb58`–`0x2eb80`), the float thresholds (600.0/7800.0/500.0/118.0/2.5 at
  ROM `0x774c0`/`0x774c4`/`0x774c8`/`0x774cc`/`0x774d0`, inner offsets encoded
  as `0xc3480000` = −200.0), the engine-on-time table descriptor `0x6a95c` and
  the lookup helper `0x20c4`.
- The drive decision `ref_calculateACClutchOn__` `0x2e89c`: pools
  `0x2e968`–`0x2e9a0` (cells `0xffffbd68`/`0xffffbd69`/`0xffffbd72`/`0xffffbd73`/
  `0xffffbd84`/`0xffffbd86`/`0xffffbd94`/`0xffffbd95`, thresholds ROM `0x774a8` =
  0xe and `0x774aa` = 0x5, helper `0x2460`), the fcmp/cmp instructions at
  `0x2e8c2`/`0x2e8d8`/`0x2e900`/`0x2e94a` and the store instructions at
  `0x2e934`/`0x2e950`.
- The condition calculators `0x2eb1c` (TP thresholds 60.06/45.045 at ROM
  `0x774d4`/`0x774d8`, counters `0x9c`/`0x5e` at ROM `0x774ac`/`0x774ae`, pool
  block `0x2eb58`–`0x2eb94` and `0x2ec94`–`0x2ecb8`), `0x2ebda` (table
  descriptors `0x6a934`/`0x6a948`, input block `0x2ec90`–`0x2eca8`), `0x2f04c`
  (110.0 °C at ROM `0x77500`, reload 0x138 at ROM `0x774be`, pool `0x2f0f0`–`0x2f10c`)
  and `0x2f0c6` (1.94 set / 1.94 + 0.145 clear thresholds at ROM
  `0x77508`/`0x7750c`, pool `0x2f0f2`–`0x2f118`; both `fcmp/gt` branches and
  the two stores checked for direction).
- The A/C request switch reader `0x2f868` (pool `0x2f888` = `0xbdb8`,
  `0x2f88c` = `0xffff9ecd` — SCI0 expander latch, bit 2, active low).
- The PJ7 output writers `0x2e800`/`0x2e840` (pool `0x2e882`–`0x2e898`: SR mask
  `0xe0`, cell `0xbd68`, PJDR `0xf76c`, mask `0x80`, helpers `0x2054`/`0x4bbc`/
  `0x2064`, diag gate `0x5c56c`, cmp/eq `0x1` at `0x2e812`/`0x2e85a`), the thunk
  `0x2f11c` (pool `0x2f160` = `0x2e800`, called from start-up `0x1102a` at
  `0x11128`, pool `0x11300` = `0x2f11c`).
- Raw-bin re-verification of every cited word:
  [`rawbin_reverify_log.txt`](rawbin_reverify_log.txt) — 121/121 PASS, produced
  by
  [`utilities/scripts/rx8-pcm-pipeline/verify_ac_compressor_clutch_chain.py`](../../../../../utilities/scripts/rx8-pcm-pipeline/verify_ac_compressor_clutch_chain.py)
  (ROM SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`).
- Static label tests: `tests/test_ac_compressor_clutch.py` — function-index
  membership, pool/instruction words, ROM thresholds, `symbols.tsv` port
  register, TSV mirroring of every alias, and a regeneration test that re-runs
  the verifier and compares the committed log.
- Dynamic (SH-2E emulator, harness calls) in `tests/test_ac_compressor_clutch.py`:
  `0x2e800`/`0x2e840` set/clear PJDR bit 0x80 following `0xffffbd68`
  (`test_pj7_drive_dynamic`); `0x2e9a4` is exercised with every gate condition
  flipped one at a time (`test_gate_dynamic`); `0x2eb1c` rising edge /
  release paths and `0x2f0c6` set/hold/clear thresholds are pinned by
  `test_wot_cut_dynamic` and `test_low_threshold_latch_dynamic`.

## Correction folded into other documents

- PJ7 was noted as a "fuel-pump relay candidate" in
  [`reviews/intake_solenoids/README.md`](../intake_solenoids/README.md); the
  drive source `0xffffbd68` is the A/C clutch drive from
  `ref_calculateACClutchOn__` `0x2e89c`, so the bit is the A/C clutch relay
  (harness candidate 5AA). Folded into
  [`docs/subsystem-logic/fuel_pump_control_report.md`](../../../../subsystem-logic/fuel_pump_control_report.md)
  §4.3/§4.6 and this report's §4.3.
