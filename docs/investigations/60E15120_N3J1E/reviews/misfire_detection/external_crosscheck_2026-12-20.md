# Misfire detection — external cross-check findings (2026-12-20)

Binary-first validation of [`docs/subsystem-logic/misfire_detection_report.md`](../../../../subsystem-logic/misfire_detection_report.md)
and [`data/labels/60E15120_N3J1E/misfire_detection_labels.json`](../../../../../data/labels/60E15120_N3J1E/misfire_detection_labels.json)
against the external project `connorrigby/rx8-ecu` (`src/engine/misfire/`, GitLab
`gitlab.pressy4pie.dev/connorrigby/rx8-ecu`, related ROMs N3K1EU000/N3J1EM000/N3ZBEH000/N3Z2EU000).

ROM `60E15120_N3J1E.bin` SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`
(verified before and after; flat 512 KiB, address == file offset, big-endian).
Every claim below was re-read from the raw ROM bytes and the committed disassembly
(`reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm`); the external
project's ROM addresses do not apply to ours — only its functional descriptions transfer
(strong family correspondence: crank segment times at identical RAM `0xffffa390`, same
ratio-float order at `0xffffcb8c..cb98`, saturating-add helper `0x2460` =
`ref_add16bitSaturate_ADD1_ADD2`).

## Verdicts

| H | Topic | Verdict |
|---|-------|---------|
| H1 | primary path = external speed method | confirmed (cell-for-cell) |
| H2 | secondary path = external fdt method | confirmed (one constant-citation fix) |
| H3 | "threshold checks" = confirmation logic | confirmed in binary; report semantics refuted |
| H4 | noise counting `0x44436` | partial — function confirmed, report entry conditions wrong |
| H5 | window evaluation | partial — structure confirmed; scale/polarity/fail-count details wrong |
| H6 | DTC codes | partial — P0301/P0302 exist and are emittable; our `0x5f98a` mechanism refuted |
| H7 | high-rpm mode | H7a confirmed (drops offset); H7b partial (ISR reconfig exists, cal no-op) |
| H8 | CKP learn storage | partial — geometry/encoding/negation/reset confirmed; save timing refuted |
| H9 | secondary-air offset | confirmed (three flags, only when `ba60==0`) |

## Key binary evidence (selection; all addresses ROM offsets unless RAM `0xffff…`)

- **H1**: ring copy `0x26940` index-preserving (`0xffffa390+i*4 → 0xffffb664+i*4`); ISR `0xcf96`
  shifts with newest at ring[0] (`0xd096–0xd0d8`), so t0=`b664` (newest) … t7=`b680` (oldest);
  `ba2c = (b668-(b680-b668)/6.0)-b664` = `t1-(t7-t1)/6-t0` exactly (divisor 6.0 @ ROM `0x2841c`,
  `fdiv` `0x28346`); filter k=0.125 @ ROM `0x75760` (pool `0x28420`); arm `0x27fb4` =
  `(b53a==1 OR load>=ba28) && b69c==1 && b6c6==1 && ba40>ba78` (`fcmp/gt` `0x2800a`).
  Ring values are **rates** (`edges × 6666666.0 / period`, `0xd0b8–0xd0d8`; 6666666.0 @ ROM `0xd124`).
- **H2**: `0x2842c` computes `ba50 = max(0, b668-b664 [+ b67c-b680 when word@ba5c ≥ 60
  (u16 @ ROM `0x75750`, pool `0x284f8`, `cmp/hs` `0x28450`) or ba6c < 13.133 (float @ ROM `0x75758`)])`;
  `ba5c` = injectors-on timer (writer `0x28118`), `ba6c` = `max(b67c-b680,0)` — exactly the external
  trend gate; arm `0x28022` = `(ba50>ba80) && b69c==1`. Threshold tables exact: `0x6a630` cells
  3.75–45.86, `0x6a644` cells 6–125; coolant tbls `0x6a5e0/5f4/608/61c` are ECT u8×1/128 tables
  (all ×1.0 except `0x6a608` = 0.8516 at −7..20 °C).
- **H3**: `0x447e2`/`0x4489c` fmul ratio×prev, examine the **previous firing's flag**
  `ba24/ba26[1-(b660&1)]` (`mov.b @(0x1,r5)` `0x44828`), clear on `prev2 > ratio_a×prev ||
  current > ratio_b×prev` (`fcmp/gt` `0x44840`/`0x4484a`, `0x448fe`/`0x44908`), else bump
  saturating counters (`cb78/cb7a`, `cb7c/cb7e`) when `d1c5==0`. Speed-ratio tbls `0x6b9f4/0x6ba00`
  **all cells 0.0** (cells @ `0x7c46c`/`0x7c4cc`) → speed method cannot confirm; fdt-ratio tbls
  `0x6ba0c/0x6ba18` rpm-indexed 0.30–0.75 / 0.60–0.95. `0x4493a` snapshots only `cb78→cb80`, `cb7c→cb82`.
- **H4**: `0x44436` = noise counter: band `cb64 ≤ ba50 ≤ ba80` (`fcmp/gt` `0x44468`/`0x44472`;
  `cb64` = noise level from 3D tbl `0x6b9ac` via `0x4441e`), conditions `b69c==1`, `b53a==0`,
  and (rpm ≥ 4000.0 @ ROM `0x7bf58` OR vss `0xffffbbb4` < 0.0 @ `0x7bf5c` OR (event==0 AND
  `cb68==0`)); counters `cb60/cb62` sat 1000 (pool `0x44500`); hold `cb68` = 40 (u16 @ ROM `0x7bf54`,
  pool `0x44554`), guarded decrement (`cmp/pl` strict >0, `0x4452e`).
- **H5**: `0x44b46`/`0x445ba`: fail ⟺ count ≥ fail_count AND scaled ≥ noise_count (`cmp/ge`
  `0x44bf6`/`0x44c04`, `0x4464a`/`0x44658`); ratio scale **0.25** (float @ ROM `0x44cdc`/`0x446a0`,
  `mova` `0x44bd4`/`0x4462a`), tbls `0x6ba24`/`0x6b9c0` 23-cell rpm tables all cells 4 (effective
  ratio 1.0); detail share 0.9 @ ROM `0x44ce8`/`0x447a4`; `cb9d/cb6d` = window **passed**,
  `cb9e/cb6e` = window **failed**; `cba2` = `cb84` (min of `0x6b9e0`, cells 20–128; the 100 branch
  @ ROM `0x7c5bc` is dead, low-fuel cal 0.0 @ `0x7c5c0`); `cb72` = 100 (@ ROM `0x7c274`) / 255
  low-fuel (@ `0x7c276`) — **no 50 in this ROM**; high-rpm skip `cb87` on the 400 pass path only.
- **H6**: prefix table `0x7e55a` = [0x0300, 0x0301, 0x0302] (u16 BE J2012), slot table `0x7e560`
  (140 entries, slots 0/1 both 0x0300) — verified in raw bytes, shared by all 10 stock ROMs.
  `ref_lookupCodeTypeMisfire` `0x5f98a` is an inverse code→index lookup; sole caller
  `FUN_0005b13a` (pool `0x5b190`) = service-0x12 echo handler. Real selection: mask-bit loops in
  `FUN_000667c8` (`0x66810–0x66846`, pool `0x669f0` = `0x7e55a`) / `FUN_000609ae` over
  `0x7e55c..0x7e566` (bit0→P0301, bit1→P0302, multi-bit→P0300), mask accumulated at `0xffff8fa0`
  from the `dtc_set_fault` detail argument via `FUN_00060190` → `0x61092` → `FUN_64620` → `FUN_653e0`.
  The 4/2/1 immediates at `0x44724`/`0x44cec` are status selectors.
- **H7**: `0x280be`: rpm vs 5000.0 (float @ ROM `0x75754`, pool `0x28178`) → `ba70` → `ba60`;
  `0x44a1e` latches `cb87` (5000.0 @ ROM `0x7c30c`). In `0x2853c`/`0x28648`, `ba60!=0` → no-offset
  form (`fmul` `0x285ee`/`0x286fa`), `ba60==0` → offset + base×mult (`fmac` `0x285ce`/`0x286da`).
  ISR segment pair: config bytes ROM `0x7574c–0x7574f` = `09 09 0c 0c` → lo=(9,12), hi=(9,12)
  **identical** → `0x26934` → `0xcf30` writes key bytes `0xffffa3d6/a3d7`; the high-rpm ISR
  reconfiguration exists in code but is a calibration no-op in this ROM.
- **H8**: 17 rpm columns (descriptor `0x6a694`) × 4 load bands (0.4/0.65/3.0 @ ROM `0x755a4/a8/ac`)
  = 68 cells @ `0xffffb6c4`; bank stride 0x220, cell stride 8 = protected record {float, u16 check,
  u16 check}, flag separate at `0xffff8548+bank*0x88+cell*2`. EEPROM chip `0x20`, 68 bytes =
  **34 cells** × {value,flag} (save `0x279d8`: `mov #0x22` `0x27aba`, `mov #0x20` `0x27aca`,
  `mov #0x44` `0x27ac6`, flush pool `0x27b60` = `0x378dc`); encode `round(value×2+126)` by
  `0x24d0` (−63.0 @ `0x27b4c`, 0.5 @ `0x27b50`), decode `stored×0.5−63` by `0x2500`
  (−63.0 @ `0x27c80`, 0.5 @ `0x27c84`); bank 1 negated on load (`fneg` `0x27cb2` in `0x27b8e`).
  `0x27808` touches **no EEPROM** (RAM records only, sample counter ≥ 30 @ ROM `0x7559e`); the
  save is `0x279d8` on key-off (`0xffffaa68`) under the PD11 main-relay hold. Reset `0x27d06`:
  brake `0xffffad18` (PFDR `0xffff9ec8` bit 0x20), 20 presses (u8 @ ROM `0x75591`) in 1000
  slow-task ticks (u16 @ ROM `0x755a2`), key-on + engine-off gate, erase {0x7E,0x00}×34, gauge
  flash `0xffffb6c8` (128 ticks @ ROM `0x75592`) via `0x28c52` → `0x28be4` → CAN 0x420
  (descriptor @ ROM `0x4df6c`).
- **H9**: offset cells ROM `0x74d38/3c/40` (primary) and `0x74d44/48/4c` (secondary) =
  40.0/40.0/0.0, selected by **three** flags `0xffffa6b7/a6b8/a6b9` (sec-air phase1/phase2/driving;
  sole writer `FUN_00012ed0`, driven by `secondary_air_pump_request` `0xffffbf6c`), applied only
  when `ba60==0` (`fmac` `0x285ce`/`0x286da`). `0x74d50` (−40.0) is a coolant-axis value, not an
  add term.

## Applied in the correction pass (2026-12-20)

All of the above that is binary-verified was folded into the report, the label-record evidence
strings (generator + accepted TSVs + regenerated JSON), and `verify_misfire_chain.py`
(extended 214 → 277 checks, all PASS; log regenerated). Alias **identifiers were deliberately
left unchanged**: renames ripple through the generated export (`integrate_reviewed_names.py`)
and other subsystems' artifacts/tests (e.g. `tests/test_eeprom_content_map.py`,
`eeprom_content_map_report.md`), so they are deferred to a dedicated labeling work unit.
Proposed renames (not applied): `misfire_threshold_check_rpm→misfire_confirm_speed`,
`…_load→misfire_confirm_fdt`, `misfire_sustained_window→misfire_noise_count`,
`misfire_dtc_pending/confirmed→misfire_emis_passed/failed`, `misfire_sustained_counter_a/b→
misfire_noise_count_cat/emis`, `misfire_sustained_decay→misfire_noise_hold`,
`misfire_threshold_rpm_a/b→misfire_speed_ratio_a/b`, `misfire_threshold_load_a/b→
misfire_fdt_ratio_a/b`, `misfire_rpm_counter_a/b→misfire_speed_count_cat/emis`,
`misfire_load_counter_a/b→misfire_fdt_count_cat/emis`, `sector_period_ring→
misfire_sector_rate_ring`, `misfire_counter_delay→misfire_cat_count_snapshot`,
`misfire_threshold_rpm_lookup→misfire_speed_ratio_lookup`, `misfire_threshold_load_lookup→
misfire_fdt_ratio_lookup`, `misfire_type_count_lookup→misfire_noise_level_lookup`.

## Not applied (disputed or out of scope)

- §2.7 mark-to-fire span (18 sectors): disputed by the slot-key decode `0xffffa3d7` = 12
  (config bytes ROM `0x7574e/0x7574f`); 18 is the inter-slot spacing. The window-to-revolution
  mapping (400 ticks = 200 revs) is corroborated independently by the external project.
  Left in the report with a §4.6 limit note; needs a focused re-verification.
- "Reference notches at sectors 13 and 31" (`0xd76c` map): unconfirmed by decode.
- `0xffffd1c5` naming (engine-stop latch vs DTC-clear-busy): conflicting readings; left unchanged.
- `o2_sensor_monitor_report.md:225` states the opposite `fcmp/gt` operand convention from the
  Renesas manual / repo emulator (`sh2e.py:688`) / in-ROM physical sense — its derivations
  should be re-checked (different subsystem, not touched here).
- Cross-artifact nits found but not applied (owned by other work units):
  `eeprom_content_map_report.md:102` live-cell bank stride (0x44 → 0x110),
  `dtc_control_report.md:63` (add the prefix-loop emission), `symbols.tsv` `ffffaa68`
  (`engine_running_flag` is actually the key-on flag), decompiled comment for arm `0x27fb4`
  (AND vs OR — generated file, rule 6d).
- Actual on-wire occurrence of P0301/P0302 vs the P0300 collapse needs a dynamic emulator run.

## Reading conventions established this pass

- `fcmp/gt` as printed in the committed disassembly sets T = (second operand > first operand)
  (Renesas manual + `utilities/scripts/emu/sh2e.py:688` + in-ROM physical sense).
- The disassembly prints `0x4n15` as `cmp/pl` but it is **strict > 0** (`sh2e.py:422`);
  `0x4n11` `cmp/pz` is ≥ 0. Reading `cmp/pl` as ≥ 0 makes several gates look inert.
