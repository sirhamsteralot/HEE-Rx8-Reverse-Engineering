# 60E15120_N3J1E.bin — reconstructed C

The export contains **3,355 identified functions** decompiled from the target ROM.
This is reverse-engineering analysis C, **not the original source or a buildable
replacement ROM**. A set of small routines has also been rewritten as compilable
C — see [`reverse-engineered/reimplementation/`](../../../reverse-engineered/reimplementation/README.md).

## Wiring-assisted extension

See [the series-1 wiring review](../../architecture/hardware/README.md) for 35 documented component
connections, 16 firmware annotations and three additional compilable APV-candidate
helpers. Physical pin associations remain explicitly distinguished from firmware
dataflow and unverified board routing.

## Denso and RomRaider extension

See [the cross-ECU and RX8Defs review](labeling/cross_ecu/README.md) for descriptor matches,
diagnostic/RAM candidates and assembly corrections. This extension annotates the
C export; the saved Ghidra database has not received these new annotations.
The cross-ROM passes are documented at
[cross_ecu/cross_rom_differential_labeling.md](labeling/cross_ecu/cross_rom_differential_labeling.md)
(function byte-matches across all 14 ROMs) and
[cross_ecu/cross_rom_mode22_pid_handlers.md](labeling/cross_ecu/cross_rom_mode22_pid_handlers.md)
(Mode 22 PID handlers mapped in all 14 ROMs).

See also [the additional source review](labeling/source_review/README.md) for G-ROM,
diagnostic and CAN findings.

## Integrated reviewed names

The canonical `decompiled/firmware_decompiled.c` and individual C files include
all accepted review aliases and explicitly marked lookup-axis candidates. The function
index and call graph use the updated names. Historical filenames and provenance
comments retain original identifiers. `named/firmware_named.c` is a synchronized copy.
The saved Ghidra database is unchanged. A pre-integration backup is retained at
`backups/pre_name_integration.zip`; the complete rename map is in
`metadata/integrated_names.json`.

See [math helpers and unit conversions](labeling/math_units/README.md) for the latest
helper naming and scale/offset annotations integrated into the canonical C.

See [signature, local, structure and constant reconstruction](labeling/readability/README.md)
for the latest readability pass and unresolved lookup-call audit.

See [the axis-search/interpolation family reconstruction](labeling/lookup_family/README.md)
for recovered register outputs, typed variants and per-function analysis records.

See [the comment-block merge/reduce pass](labeling/comment_merge/README.md) for the
canonical ordering, application and deduplication of the stacked review comment
blocks across the per-function files and both monoliths.

The export was regenerated from the accepted label TSVs and `metadata/` so all
three synchronized views carry the function/RAM aliases and review comments
accepted in the cruise, ignition-timing-RAM, DTC-control, ASR, O2-monitor,
idle-target, UDS-dispatch, live-tuning, free-resources, OS-scheduling and
candidate-promotion sweeps: 505 function names in the index, 1,689 identifier
renames in `metadata/integrated_names.json`, and all 3,355 function bodies
verified intact in both monoliths. `scripts/validate_export.py` re-verified
168,592 instructions / 337,184 bytes against the ROM (SHA-256 unchanged).
Rule-7 spot re-checks against the raw disassembly and ROM literal pools:
0x32614 `cruise_set_speed_latch` writes 0xffff866c and 0xffffbfa4; 0x4de1c
`gear_float_band_producer` reads gear 0xffffbc3d and writes 0xffffcf1c;
0x2c324 `candidate_gear_from_ratio` reads rpm 0xffffb548 / vss 0xffffbbb4 with
gates 0xffffb534/0xffffb53a, writes 0xffffbc3c, and compares against the gear
ratio floats (110.741, 71.887, 52.001, 40.158, 33.841) in the shared pool at
0x758b8; 0x2d638 `cruise_control_output_law` writes 0xffffbd00; 0x2df62 folds
the adjust term into 0xffffbcf8/0xffffbd08. `validate_reports.py`,
`verify_readability.py`, `verify_math_units.py` and `verify_claims.py` all
PASS, and `python -m pytest tests/` is green (187 passed).

## Export cleanup

`scripts/refine_export_cleanup.py` post-processes the export without touching
the saved Ghidra database or the ROM:

- 19 function names that were each shared by two addresses (38 functions,
  inherited `ref_` names and thunks) now carry address suffixes, removing the
  duplicate C definitions. Call sites, callgraph, symbols and the named view
  were updated. The one caller with two same-named thunk calls (0x61092) was
  resolved from its jsr constant loads.
- The two `UNRECOVERED_JUMPTABLE` trampolines (0x40, 0x1090) are documented as
  register-indirect tail jumps; the parameter is renamed `indirect_target`.
- Two "Could not recover jumptable" sites were recovered from ROM data:
  0x43e6 (32-case `shar` variable-shift dispatch, index bytes at 0x43a8) and
  0x44f6 (32-case `shlr` dispatch, index bytes at 0x44c0). Five other
  indirect-jump sites received mechanism annotations; unresolved bounds are
  stated explicitly.
- `decompiled/decompiler_issues.tsv` records the observed warning categories
  per function instead of the generic pointer text.

Evidence and rename map: `metadata/export_cleanup.json`; pre-change backup in
`backups/pre_cleanup.zip`.

## Knock control and loop-mode labeling

`scripts/review_knock_loop_labels.py`, `scripts/merge_reviewed_lookup_aliases.py`
and `scripts/review_knock_loop_labels_apply.py` (wired into `scripts/rebuild.sh`,
idempotent) label the knock-control and loop-mode chain end to end:

- 39 functions, 84 RAM locations and 15 lookup tables named from static
  evidence; 6 medium-confidence functions carry the `candidate_` prefix.
- Two inherited `ref_` misnomers: `ref_setClosedLoopBool` (0x1ee30) is
  `set_open_loop_flag` and `ref_enableDisableCruiseControl__` (0xc116) is
  `reset_knock_state_on_mode_change`.
- Polarity correction: 0xffffb12a/0xffffb12c are the **open**-loop flag
  (1 = open loop), established from the OBD PID 0x0003 handler and the
  0x1c13c/0x1ee4a logic.
- 0x13bd2 `knock_retard_clamp` returns the
  `rx8_clamp_float` result (SH fr0) rather than discarding it as `void`.
- Knock retard signs settled: the retard is negative, clamped to [-10, 0] deg;
  attack (attack-condition flag set) is -1.0 deg/cycle, slow recovery +0.35 deg
  per 62 counts.
- Finding: knock control applies in open loop as well as closed loop — the
  knock chain never reads the loop-mode flags.

Full write-up: [`reviews/knock_control/README.md`](reviews/knock_control/README.md); rename map and fix evidence:
`metadata/knock_loop_labels.json`; design doc: [`architecture/design/README.md`](../../architecture/design/README.md) §5.7;
pre-change backup: `backups/pre_knock_loop_labels.zip`.

### Knock retard reimplementation (ROADMAP E item 1)

The retard state machine (0x13a60 attack / 0x13b40 slow recovery / 0x13bd2
clamp, plus `rx8_add_u8_saturate` 0x2478) is reimplemented as host-testable C
in [`reverse-engineered/reimplementation/rx8_knock.c`](../../../reverse-engineered/reimplementation/rx8_knock.c)
with strict host tests and emulator cross-checks
([`tests/test_knock_retard_dynamic.py`](../../../tests/test_knock_retard_dynamic.py);
ROM's own 0x2068 lookups feed the comparison port). Binary-level evidence from
the re-verification (literal-pool constants, table scales, RAM write
reachability) is recorded in
[`knock_control_report.md`](../../subsystem-logic/knock_control_report.md).


## Fueling chain labeling

`scripts/review_fueling_labels.py` (wired into `scripts/rebuild.sh`, idempotent)
labels the fueling chain end to end: 39 functions, 150 RAM locations, 1 lookup
table. Covers MAF→load→air charge→fuel volume→per-rotation amounts→pulse
arbitration→ATU-II injector outputs, OL/CL target selection, warmup/changeover/
tip-in enrichments, fuel cut / rev limit, and diag PIDs 0x0034/0x0043/0x0044/0x1410.
Resolves the knock-pass open item on blend weights b11c/b118 (producer 0x200c6).
Injector channel map verified against the ROM (table 0xd7d4, wrappers 0x59a4-0x59ea,
rotor blocks ROM 0x4e2c8) and `Sh7055h.pdf`: ch0/3/1/4/2/5 → ATU-II 8A/8B/8C/8D/8E/8F →
TO8A-F → SH7055F pkg pins 195/197/198/199/200/201. Full write-up:
[`fueling_control_report.md`](fueling_control_report.md) + `reviews/fueling/` (incl. [`injector_pin_mapping.md`](reviews/fueling/injector_pin_mapping.md)).
Backup: `backups/pre_fueling_labels.zip`; record: `metadata/fueling_labels.json`.

## Intake solenoid actuation

`scripts/review_intake_labels.py` labels SSV/VDI/VFAD/APV/secondary-air actuation
(26 functions, 26 RAM): GPIO bits verified in the disassembly, package pins from
the supplied SH7055F manual (`Sh7055h.pdf`, Tables 1.2/1.3): SSV PE7=pin 16 (1L),
VFAD PE10=19 (5Z), VDI PD5=254 (1W), sec-air solenoid PE8=17 (1O), pump PB2=147,
APV PWM PL5/PL8=221/224 (3J/3G), status PH12/13=79/80, position AN6=92 (3B).
Write-up: [`intake_solenoids_report.md`](intake_solenoids_report.md) + `reviews/intake_solenoids/`.
Backup: `backups/pre_intake_labels.zip`; record: `metadata/intake_labels.json`.

## E2RAM device layer labeling

`scripts/review_e2ram_labels.py` labels the indexed-parameter layer above the
28-u16 block codec: `e2ram_boot_param_read` 0x3599c (19 fields into
0xffffc268-0xffffc282), `e2ram_cached_byte_read` 0x37ef0 (shadow
0xffffc28e/0xffffc38e with device fallback), `e2ram_shadow_byte_write` 0x37ea4,
`e2ram_bulk_read_into_shadow` 0x37cd8, plus the SCI4 device protocol
(0xbdfa read word, 0xbe30/0xbe5e/0xbe8c command frames, 0xbfa0/0xc02c SCI4
TX/RX, CS on `PFDR_W` 0xfffff74e bit 0x400, busy on `PBDR_W` 0xfffff738 bit
0x800; device addresses 0x6000000 + page*0x10000). 15 functions, 3 RAM cells.
Write-up: [`e2ram_device_layer_report.md`](e2ram_device_layer_report.md) +
`reviews/e2ram_device_layer/`; record: `metadata/e2ram_device_labels.json`.

## 93C56 EEPROM content map

The full 256 B of the external 93C56 (IC420) are mapped against the upstream
dumps (`Data_binaries/RX8_93c56_ECU_IC420_Read.bin` + the Mazda 3
`se3p_ecm_eeprom.bin` cross-reference): immo key 0x02–0x09 + code 0x16–0x19
(0x375c0), param block 0x00–0x1f (0x3599c/0x35956), learned-correction table
0x20–0x63 (0x27b8e/0x279d8, value = −63 + raw*0.5), ECU ID string 0x64–0x6d
(0x55b18), VIN 0x80–0x90 (UDS dump 0x5b5d4), tire marker 0x95 + tire revs
0x9a–0x9b (0x543e4/0x5de74), config bit 0x9f; the RAM side splits into the
shadow 0xffffc28e, the param block 0xffffc268 and the checksummed E2 window
0xffff8000–0xffff80ff (magic 0xd408/0xd44c).
Write-up: [`eeprom_content_map_report.md`](eeprom_content_map_report.md) +
`reviews/eeprom_content_map/`; record: `metadata/eeprom_content_labels.json`;
checks: `tests/test_eeprom_content_map.py`.
## Cooling fan control labeling

`scripts/review_fan_control_labels.py` labels the fan chain: task wrapper
`fan_control_task` 0x2f266 (from 0x117ac), decisions `fan_low_speed_decision`
0x2f51a (coolant 94/97 C) and `fan_high_speed_decision` 0x2f65c (coolant 98/101 C,
load/vspeed/A/C conditions, counter gate 0xffffbda8 > 0x5c), and the GPIO
writers `fan_output_gpio` 0x2f1dc / `fan_output_gpio_init` 0x2f188 →
`PEDR_W` 0xfffff754 bit 0x800 (PE11, pin 21) / bit 0x10 (PE4, pin 12), with UDS
overrides DID 0x17c3/0x17c4 (0x5c724/0x5c648). 8 functions, 3 RAM cells.
Write-up: [`cooling_fan_control_report.md`](cooling_fan_control_report.md) +
`reviews/cooling_fan_control/`; record: `metadata/fan_control_labels.json`.
## Alternator / charging control labeling

`scripts/review_alternator_labels.py` labels the three inherited
`ref_alternator*` batches — `alternator_control_main_batch` 0x267c6,
`alternator_monitor_batch` 0x2680e, `alternator_pid_task` 0x26868 — plus the
voltage target/PID chain and the field PWM output on ATU-II ch5B (period
0xffff9f44 = 1000, duty 0xffff9f48; service 0x57c6 → GR5B 0xfffff4e4). Charging
DTCs resolved to P2502/P2503/P2504 (slots 0x7b/0x7c/0x7d via tables 0x7df42/0x7e560);
warning flag 0xffffb5b4 exported via CAN word 0xffffbab2 bit 0x40 and PID 0x0968.
25 functions, 10 RAM cells. Write-up:
[`alternator_control_report.md`](../../subsystem-logic/alternator_control_report.md) +
`reviews/alternator_control/`; record: `metadata/alternator_labels.json`.
## Idle speed control labeling

`scripts/review_idle_control_labels.py` labels the task[10] idle batch
`idle_control_calc_batch` 0x167c0 (26 callees, 28-call batch under mask 0x10) and
the idle air chain: feedback 0x15a9a, output clamp 0x216f8 -> 0xffffb2a4 (read by
the electronic-throttle torque chain 0x21a80), target encoder 0x5ca94 (= Mode 22
PID 0x096e source 0xffffa7ac at 0.25 rpm/LSB, plus diag cell 0xffffd34d), and the
E2RAM-backed trim learn/load 0x1617e/0x15fa0 on 0xffff8040/8048. 26 functions,
6 RAM cells; select-flag producers pinned (0xffffb534 AT, 0xffffbdb8 A/C switch,
0xffffbd69 A/C clutch, 0xffffb5b3 high-load flag). The A/C clutch gate 0x165d6 also
reads `vehicle_not_moving` 0xffffbbb8, produced by 0x2b156 in the DSC CAN batch —
see [DSC-related CAN arbitration](#dsc-related-can-arbitration-labeling) below.
Write-up:
[`idle_control_report.md`](idle_control_report.md) + `reviews/idle_control/`;
record: `metadata/idle_control_labels.json`.
## DSC-related CAN arbitration labeling

`scripts/review_dsc_can_labels.py` labels the inherited
`ref_updateDSCRelatedCANStuff__` 0x2a2ae as `dsc_can_arbitration_batch` (15-call
mask-0x10 batch from task[10] 0x11744) plus the CAN 0x212 RX chain
(`can212_rx_main` 0x2b29c, `can212_rx_unpack` 0x2b7e2; mailbox descriptor at ROM
0x4e21c, buffer 0xffffbbc0) and the derived-signal helpers (validity timers,
`engine_max_torque_allowed_calc` 0x2b3b8 → 0xffffbbd8, DSC mode bits of
0xffffbbf6, `vehicle_moving_calc` 0x2b156 → 0xffffbbb8, wheelspeed validity).
Cross-subsystem consumers: 0xffffbbd8 feeds the DSC timing derate 0x1815c
([ignition timing](#ignition-timing-labeling)), 0xffffbbb8 feeds the idle A/C
clutch gate 0x165d6 ([idle speed control](#idle-speed-control-labeling)).
18 functions, 10 RAM cells. Write-up:
[`dsc_can_arbitration_report.md`](dsc_can_arbitration_report.md) +
`reviews/dsc_can_arbitration/`; record: `metadata/dsc_can_labels.json`.

## Immobilizer subsystem labeling

The PCM-side immobilizer is labeled end to end: CAN 0x047 RX / 0x041 TX
keyless-module dialogue (mailbox descriptors ROM 0x4e26c / 0x4dfac), the
command decoder 0x355f0 (cmd 0x06/0x08/0x90/0xc9), the state machine
0x34ae2 (states c21d 0-5), seed/key math 0x353ce/0x354dc/0x35356/0x35438,
random-seed gen 0x3587c, EEPROM key read 0x375c0, TX frame builder 0x35738,
lamp drive 0x2556c (PEDR_W 0xfffff754 bits 0x40/0x20), immo counter 0x5674a,
and the fuel-cut gate 0xe2d4 (c1d0==0 -> DAT_ffffa430 = 3). The immo-off patch
sites 0x34b10 / 0x34f5c are documented from the disassembly. 34 functions,
31 RAM cells; dynamically reproduced in the SH-2E emulator (challenge/
response, key-word exchange, fuel-cut gate — `tests/test_immobilizer_dynamic.py`).
Write-up: [`immobilizer_report.md`](../../subsystem-logic/immobilizer_report.md) +
`reviews/immobilizer/`; record: `data/labels/60E15120_N3J1E/immobilizer_labels.json`
(+ `data/labels/60E0G500_N3ZHEC/immobilizer_labels.json`,
`data/labels/cross_rom/immobilizer_function_map.json`); checks:
`tests/test_immobilizer_labels.py`, `tests/test_immobilizer_dynamic.py`.

## Fuel pump control labeling

The fuel pump relay drive is labeled end to end: request flag
`fuel_pump_relay_request` 0xffffbdd8 computed by 0x2fc00 (key-on 0xffffaa68
plus grace counters bdda/bddc and the bde0 second stage owned by 0x2fcac,
thresholds ROM 0x7bc58/0x7bc5c/0x7bc5a), primed by 0x2fbf0 from the start-up
sequence FUN_0001102a via 0x2f948, driving PEDR_W bit 0x4 (PE2, pkg pin 9)
through 0x2f890 (direct) and 0x2f8ce (diag-gated via 0x5c204). Pump speed
control candidate: 0xffffbdbc from 0x2fb20 -> PEDR bit 0x2 (PE1, pin 8), fed by
the filtered demand 0xffffbdc0 (0x2f9d0) and the 2D-166/167/168 max demand
0xffffbdc4 (0x2f9fc, baro + battery axes, 200/190 margins).
Related relays mapped while tracing: PD7 (0x3a0ec, cranking-only via 0xffffd15c
from 0x532d0) = starter relay candidate 5A; PE0 = DBW relay candidate 4C; PJ7
(0x2e800/0x2e840, 0xffffbd68 from 0x2e89c) = A/C relay 5AA (corrects the
earlier fuel-pump candidate note); the inertia switch is not a PCM
input. 12 functions, 13 RAM cells; raw-bin re-verified 134/134
(`reviews/fuel_pump_control/rawbin_reverify_log.txt`).
Write-up: [`fuel_pump_control_report.md`](../../subsystem-logic/fuel_pump_control_report.md)
+ `reviews/fuel_pump_control/`; record:
`data/labels/60E15120_N3J1E/fuel_pump_control_labels.json`; checks:
`tests/test_fuel_pump_control.py`, `tests/test_fuel_pump_control_dynamic.py`.

## A/C compressor clutch labeling

`scripts/review_ac_compressor_clutch_labels.py` labels the A/C clutch chain
split out of the fuel pump port-bank trace: the task
`ac_compressor_control_main` 0x2f122 (from `slow_task_batch_main` 0x117ac via
pool 0x11a00) calling the condition calculators `ac_wot_cut_calc` 0x2eb1c
(rising edge through 60.06, released at 45.045, ROM 0x774d4/0x774d8),
`ac_part_load_cut_calc` 0x2ebda (tables 0x6a934/0x6a948),
`ac_overheat_toggle` 0x2f04c (110.0 C, ROM 0x77500; reload 0x138 ROM 0x774be)
and `ac_low_threshold_latch` 0x2f0c6 (0xffffc6ac <= 1.94 sets, > 2.085
clears, ROM 0x77508/0x7750c), the on-gate `ac_clutch_on_gate` 0x2e9a4 ->
`ac_clutch_on` 0xffffbd69 (rpm 600/7800 ROM 0x774c0/0x774c4, coolant 118 C ROM
0x774cc, engine-on-time table 0x6a95c), the drive decision
`ref_calculateACClutchOn__` 0x2e89c -> `ac_clutch_relay_drive` 0xffffbd68
(engages on the 15th on-pass, drops on the 6th off-pass, ROM
0x774a8/0x774aa), and the PJ7 writers `ac_clutch_relay_drive_pj7` 0x2e800 /
`..._diag` 0x2e840 (PJDR_W 0xfffff76c bit 0x80, pkg pin 183, harness candidate
5AA) plus the A/C request switch reader `get_ac_switch_status` 0x2f868
(expander 0xffff9ecd bit 2 -> 0xffffbdb8). 9 functions, 9 RAM cells; raw-bin
re-verified 121/121 (`reviews/ac_compressor_clutch/rawbin_reverify_log.txt`).
Write-up:
[`ac_compressor_clutch_report.md`](../../subsystem-logic/ac_compressor_clutch_report.md)
+ `reviews/ac_compressor_clutch/`; record:
`data/labels/60E15120_N3J1E/ac_compressor_clutch_labels.json`; checks:
`tests/test_ac_compressor_clutch.py`.

## Fuel level labeling

The fuel level arrives over CAN 0x430 (mailbox 36, descriptor 0x4e23c,
buffer 0xffffbff8): 0x32d24 -> 0x32d4e (shadow 0xffffc003-0xffffc009) ->
0x32d7c (active 0xffffc000-0xffffc002), freshness counter 0xffffbfff from
cal byte 0x6c183 (0x32d96/0x32da0), comm-timeout flag 0xffffa403 (0xdf6a,
fault id 0x81 -> code 0xc155). Scaling 0x4e60a (x0.390625 -> 0xffffcf8c),
filter + E2RAM store 0x4e622 (0xffffcf90 -> cell 0xffff867c, gain
1-0.99219 ROM 0x7d4f8), EVAP window flags 0x4e692 (0xffffcf94/0xffffcf95,
15/85 % with 0.3921 hysteresis), OBD PID 0x2F 0x5a2f4 -> 0xffffd287 (read by
0x5562c / 0x56ad2). Monitors in the 0x3957c batch: range 0x3b6a0,
sender-A/B circuit 0x3b9ea/0x3bd60 (ids 0x34/0x36 and 0x35/0x37 -> P0462/
P0463), P0461 plausibility 0x3bbc4 (id 0x33, accumulator 0xffff86ec >=
100000.0 ROM 0x7ab8c), set_fault 0x3bf3c/0x3bf68; pacing/min-max 0x3b854/
0x3b906 (task[15] 0x39ca8), consumed-fuel accumulation 0x3b7e8 (engine
control task). 26 functions, 51 RAM cells; raw-bin re-verified 188/188
(`reviews/fuel_level/rawbin_reverify_log.txt`).
Write-up: [`fuel_level_report.md`](../../subsystem-logic/fuel_level_report.md)
+ `reviews/fuel_level/`; record:
`data/labels/60E15120_N3J1E/fuel_level_labels.json`; checks:
`tests/test_fuel_level.py`, `tests/test_fuel_level_dynamic.py`.

## Throttle / DBW control labeling

The electronic throttle chain is labeled end to end: APP pedal channels
AN4/AN5 (`0xffff9eec`/`0xffff9eee`) → volts/clamp/learned-zero → pedal percent
`0xffffa9b4`/`0xffffa9b8` and demand `0xffffa9bc` (0x94f0 → 0x18f60 → 0x1933a →
0x193c4); plate TP channels AN18/AN19 (`0xffff9f08`/`0xffff9f0a`) → volts
`0xffffa218`/`0xffffa21c` (0xb398) → plate position `0xffffad44`/percent
`0xffffad48` (0x1b08e/0x1b14c/0x1b940, limp 20.0); gear-dependent pedal→plate
maps (0x228dc, tables 0x6a458/0x6a474/0x6a490/0x6a4ac) → filtered base `0xffffb38c`
→ arbitrated target `0xffffb424`/`0xffffb410` (0x233ec, DSC clamps from 0x218c4)
→ servo override (0x22db4) → motor PWM on TO7D/PB7 (task 0x65b2 → 0x118d0 →
0x2253c → 0x22574/0x22630/0x25198 → 0xb2c0 → `ATUII_BFR7D_W 0xfffff596`,
once-only enable 0xb308), with the DBW power relay on PE0 (`PEDR_W 0xfffff754`
bit 0x1 = (`0xffffcfb7`==0), 0x3a0ec, harness candidate 4C). TP plausibility
(0x4595a, DTC 0x6c), plate range-high fault (0x33e98) and the learned E2RAM
zeros are covered; logger PID 0x1410 is settled as injector pulse time
(dispatch record 0x5f394 → handler 0x56f6c, step 8 µs). 25 functions, 50 RAM
cells, 7 lookup tables; raw-bin re-verified 154/154
(`reviews/throttle_dbw/rawbin_reverify_log.txt`).
Write-up: [`throttle_dbw_control_report.md`](../../subsystem-logic/throttle_dbw_control_report.md)
+ `reviews/throttle_dbw/`; record:
`data/labels/60E15120_N3J1E/throttle_dbw_labels.json`; checks:
`tests/test_throttle_dbw.py`.

## Hardware pinout cross-checks

`hardware/pcm_connections.tsv` gained a `wire_colour` column and FSM terminal names
from the supplied `mazda-rx-8-pcm-pinout-series-1.pdf` (v3: colours resolved for all
used terminals except 5L/5Z; injectors share a W/L +12V feed, PCM pins are
ground-side). `hardware/firmware_annotations.tsv` and the `[WIRING REVIEW]` blocks in
all synchronized views carry the same facts. The package-pin ↔ connector-terminal
hop remains board routing (unresolved; the pinout has no chip-pin data).

## Binary-level verification + report validation

Every label was re-checked against the raw ROM and disassembly (literal pools,
constants, descriptors, GPIO regs/masks, dispatch records) — see the
"binary-level verification" sections in `reviews/*/README.md` and
[`reviews/fueling/REVIEW_NOTES.md`](reviews/fueling/REVIEW_NOTES.md) §10. `scripts/validate_reports.py` (wired into
`rebuild.sh`) verifies every root `*_report.md`: required sections, ROM hash, every
function/RAM address in the memory maps against the index/TSVs/ROM. Record:
`metadata/report_validation.json`. AGENTS.md mandates both steps.

## Patchers (new files, stock ROMs untouched)

`Mazda_RX8_PCM_ReverseEngineering/Utilities/`:
`patch_intake_rpm_window.py` (VDI/SSV RPM-window, RomRaider cal table) and
`patch_limiter_behavior.py` (rev-limiter stock/hard/soft modes, cal table "Rev
Limiter Behavior"), each writing NEW output .bin + JSON report + XML def, with
input SHA-256 asserted unchanged and decode-verified patches. Defs added to
`RX8Defs_Copy/RomRaider/rx8_defs.xml`. Static validation only — not hardware-tested;
flash with `Rx8Man/`. Docs: `Utilities/PATCHER_*.md`, [`reviews/limiter/README.md`](reviews/limiter/README.md).

## Ignition timing labeling

Thread §9 final-BTDC equation verified against
the disassembly and confirmed bit-exact in the emulator; 15 functions, 22 RAM cells,
17 tables labeled ([`ignition_timing_report.md`](ignition_timing_report.md),
`data/labels/60E15120_N3J1E/ignition_timing_labels.json`, backup
`backups/pre_ignition_timing_labels.zip`).

## OS scheduler / CAN / IVT labeling

Emulator-driven labeling pass (Phase 1 fidelity work): 27 functions, 16 RAM locations,
9 tables named from dynamically verified behavior (IVT at VBR 0x7fc50, CAN RX interrupt
IVT 0x378, OS scheduler 0x3e10/0x3c2a/0x375c/0x3db0, UDS entry 0x680a0, ADC sweep 0x6884,
NMI poll 0x8ea...). Write-up: [`os_scheduler_can_ivt_report.md`](os_scheduler_can_ivt_report.md)
(0x803e there is only the
default VBR=0 IVT slot 0x2c8 target; the live rpm path is 0x7fcc — see the deep dive below);
labels: `data/labels/60E15120_N3J1E/os_scheduler_can_ivt_labels.json` + `labeling/source_review/accepted_*.tsv`;
backup: `backups/pre_os_scheduler_can_ivt_labels.zip`. ROM untouched.

## OS scheduling labeling

From the deep dive: 33 functions + 10 RAM cells + 6 tables labeled (OS core,
tick chain, interrupt surface; `ref_osTaskScheduler` 0x9630 =
`os_schedule_task_event`). Write-up: [os_scheduling_deep_dive_report.md](os_scheduling_deep_dive_report.md)
§6; labels: `data/labels/60E15120_N3J1E/os_scheduling_labels.json` + appended
`labeling/source_review/accepted_*.tsv` rows; backup: `backups/pre_os_scheduling_labels.zip`.
ROM untouched.

## Start here

- [Firmware design document](../../architecture/design/README.md)
- Subsystem reports (this folder's root `*_report.md`, plus shared-logic reports in [`docs/subsystem-logic/`](../../subsystem-logic/README.md)): [knock](../../subsystem-logic/knock_control_report.md) (human-first format), [fueling](fueling_control_report.md), [intake solenoids](intake_solenoids_report.md), [OS scheduler / interrupt / CAN-UDS transport](os_scheduler_can_ivt_report.md), [OS scheduling deep dive (task loops, tick, timers, queues)](os_scheduling_deep_dive_report.md), [ignition timing](ignition_timing_report.md), [idle speed control](idle_control_report.md) + [idle target RPM](idle_target_control_report.md), [DSC-related CAN arbitration](dsc_can_arbitration_report.md), [UDS service + Mode 22 PID dispatch](uds_mode22_dispatch_report.md), [ignition key-state / power-state logic](ignition_power_state_report.md), [power management (watchdogs + main relay / power latch)](../../subsystem-logic/power_management_report.md) (reviews in `reviews/power_management/`), [sensor acquisition / A-D front end](../../subsystem-logic/sensor_acquisition_report.md) (reviews in `reviews/sensor_acquisition/`), [misfire detection / monitor](../../subsystem-logic/misfire_detection_report.md) (reviews in `reviews/misfire_detection/`), [emissions monitor framework](../../subsystem-logic/emissions_monitor_framework_report.md) (reviews in `reviews/emissions_monitor_framework/`), [SBL serial bootloader + boot handover](../../subsystem-logic/sbl_bootloader_report.md) (reviews in `reviews/sbl_bootloader/` and `reviews/boot_handover/`), [limiter (rev limit / fuel cut / limp demand cap)](../../subsystem-logic/limiter_report.md) (reviews in `reviews/limiter/`), [SCI0 input expander + oil pressure light/gauge](../../subsystem-logic/input_expander_report.md) (reviews in `reviews/input_expander/`) — each with a full memory map and a plain-language §1a (standard per AGENTS.md rule 8); reviews in `reviews/` — architecture, boot flow, scheduler, task table and subsystem call map
- Labeling investigations (aliasing/renaming passes, editor-definition merges, export cleanup) live in [`labeling/`](labeling/README.md) — e.g. [calibration extraction](labeling/calibration_extraction_report.md) (tables in `data/maps/<rom-id>/tables/` via `extract_maps.py`; literal-pool scalar constants — e.g. base fuel scalar 0.07196 @0x78170 — in `data/maps/<rom-id>/scalars.*` via `extract_scalars.py`, report §6a; cross-ROM: `data/maps/cross_rom_diff.json` + `cross_rom_scalars.json`)
- [Named C view with lookup descriptor and RAM aliases](../../../reverse-engineered/decompiled/60E15120_N3J1E/named/firmware_named.c) — [naming evidence](../../../reverse-engineered/decompiled/60E15120_N3J1E/named/README.md)
- [Combined C listing](../../../reverse-engineered/decompiled/60E15120_N3J1E/firmware_decompiled.c)
- [Function index: addresses, names, status, individual files](../../../reverse-engineered/decompiled/60E15120_N3J1E/function_index.tsv)
- [Readable, compilable helper modules](../../../reverse-engineered/reimplementation/README.md) (`rx8_math`, `rx8_apv`, `rx8_knock`)
- [Addressed disassembly with instruction bytes](../../../reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm)
- [Functions requiring decompiler review](../../../reverse-engineered/decompiled/60E15120_N3J1E/decompiler_issues.tsv)
- [Call graph](../../../reverse-engineered/decompiled/60E15120_N3J1E/callgraph.tsv) and [symbols](../../../reverse-engineered/decompiled/60E15120_N3J1E/symbols.tsv)
- [Local SH-2E Ghidra processor configuration](../../../utilities/tools/ghidra/processor/README.md) (live project DBs are not committed)

## Input and architecture

| Item | Evidence |
|---|---|
| File | `Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` |
| Size | 524,288 bytes |
| SHA-256 | `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1` |
| Firmware identifier at 0x2000 | `60E15120` |
| Bytes at calibration-ID address 0x6c046 | `N3ZHE` |
| Initial PC / stack pointer | `0x8b8` / `0xffffdfa0` |
| CPU evidence | Local RX8Defs selects SH7055; big-endian reset vectors and SH/FPU instructions agree |
| Analysis map | ROM 0x00000000–0x0007ffff; RAM 0xffff6000–0xffffdfff; volatile I/O 0xffffe000–0xffffffff |

The filename and XML secondary identifier say N3J1E, but the binary contains N3ZHE
at the XML-specified address. No bytes were changed to resolve this discrepancy.
The firmware ID 60E15120 itself matches. Exact silicon revision and calibration
provenance were not established from this dump alone.

Renesas documents this processor family as SH-2E with 512 KiB flash and 32 KiB
RAM: [hardware manual](https://www.renesas.com/en/document/mah/sh-2e-sh7055s-hardware-manual).
The analysis uses Ghidra 12.1.3 with the SH-2+FPU configuration (project **RX8_SH2E**).

## Recovery and naming

1. Exported function-body bytes from the existing related `60E0FC00.bin` Ghidra project.
2. Located 1,833 unique exact byte matches in this target ROM, using them as entry seeds.
   These are matches to the reference's defined bodies, which can omit delay-slot
   instructions or have imperfect boundaries; they are not proof of complete semantic identity.
3. Followed reset/interrupt vectors and analyzed reachable code.
4. Recovered additional candidates from ROM pointers with register-save prologues,
   then a 99-record, 12-byte dispatch table at 0x5f10c–0x5f5af. Its diagnostic role
   was inferred at export time; all 99 records are labeled
   ([`uds_mode22_dispatch_report.md`](uds_mode22_dispatch_report.md)). Candidate addresses and evidence are recorded
   in `metadata/`.
5. Applied 1,250 calibration labels from the local 60E15120 XML definition and
   peripheral labels from the reference project's SH7055 register map.
6. Corrected the five floating-point helper prototypes after inspecting register
   usage, then regenerated all C using the narrower processor decoder.

`ref_` names are inherited interpretations from the related project, including
its tentative names and spelling mistakes. `FUN_` names identify unnamed routines
by address. `CAL_` labels identify XML annotations, not independently verified
calibration meanings. The five `rx8_` math helper names reflect manual inspection.
No arbitrary transfer of related-ROM RAM variable names or function signatures
was performed. Assembly, source addresses and match metadata remain available for review.

## Results and validation

| Measure | Result |
|---|---:|
| Identified functions | 3,355 |
| Functions producing C | 3,355 |
| Decompiler failures | 0 |
| Functions with warning comments/messages | 154 |
| Decoded instructions byte-checked against input | 168,592 |
| Bytes classified as instructions | 337,184 / 524,288 |

Instruction-byte coverage is **not** a percentage of code recovered: the ROM
also contains vectors, constants, lookup tables, strings and padding, and some
unidentified code may remain. `non_instruction_ranges.tsv` lists everything not
currently decoded as instructions; it does not classify those ranges as unused.

Validation checked the original hash, every exported instruction's bytes and
2-byte alignment/width, every exact reference match, all function-file/index
links and summary counts. It does not prove that every decoded instruction is
code, that all function boundaries are correct, or that the C is semantically
equivalent to execution on the ECU.

The reimplementation modules in
[`reverse-engineered/reimplementation/`](../../../reverse-engineered/reimplementation/README.md)
compile cleanly with C11 and strict warnings. Their host tests cover filter
endpoints, non-finite previous state, threshold boundaries, clamps, NaNs,
signed zero, and, for `rx8_knock`, every knock-retard attack/recovery
path. Run from the repo root:

```sh
cc -std=c11 -Wall -Wextra -Werror -ffp-contract=off \
  reverse-engineered/reimplementation/rx8_math.c \
  reverse-engineered/reimplementation/rx8_knock.c \
  reverse-engineered/reimplementation/test_rx8_knock.c -lm -o /tmp/rx8_knock_test
/tmp/rx8_knock_test
python utilities/scripts/rx8-pcm-pipeline/validate_export.py
```

## Limits of the C output

Ghidra's C dialect contains `undefined*` types, `DAT_` globals, register-derived
parameters, unresolved indirect calls and macros such as `CONCAT`, `SUB` and
`ABS`. It is intended to be read alongside the disassembly. In particular,
some apparent casts express register bit reinterpretation rather than valid
high-level numeric conversion. The first-order filter's raw `(uint)arg1` exponent
check is one example; the manually reconstructed version uses `memcpy` instead.

Unknown calling conventions, hardware register side effects, interrupt state,
RAM-resident routines, indirect dispatch and non-returning code still need
individual review. A warning-free decompilation is not a correctness certificate.
No hardware/emulator execution, complete semantic equivalence test, original
compiler reconstruction, linker layout reconstruction or ROM rebuild was performed.
The host math tests do not validate SH floating-point rounding/exception modes.

## Reproduction and provenance

All analysis scripts are in `scripts/`. `rebuild.sh NEW_PROJECT_NAME` uses Ghidra
12.1.3 (`GHIDRA_HOME`) and a JDK 21+ on PATH. It expects the original workspace
layout, source ROM, XML definitions and restored reference project to remain
available. It writes a new project and regenerates the export/metadata, leaving
the source ROM unchanged. It installs the included processor configuration into
the chosen Ghidra installation, so that directory must be writable.

The reference project came from the existing local RX-8 reverse-engineering
materials; its program is a different ROM. Register/vector definitions are read
from its `script_stuff` directory. Calibration annotations come from
`RX8Defs/RomRaider/rx8_defs.xml`. These upstream materials retain their own terms.
Ghidra binaries and the original ROM are not bundled in the export archive.
