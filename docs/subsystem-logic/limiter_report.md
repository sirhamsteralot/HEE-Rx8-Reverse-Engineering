# Limiter — rev limit, fuel cut and limp demand cap — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-12-08 | Initial report | 1 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here). List only ROMs actually investigated for this subsystem
(the reference ROM always present):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | Rev limiter + fuel cut (per-bank injector/spark cut via a shared bitmask) + decel cut + limp throttle-demand cap; corpus-wide block comparison in §4.6 |

All content in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly
([`firmware_disassembly.asm`](../../reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm))
and the raw ROM bytes, except §4.5, which also lists the functions exercised
dynamically in the SH-2E emulator
([`utilities/scripts/emu/`](../../utilities/scripts/emu/README.md)).

## 1. Introduction — what the limiter is and does

The PCM limits engine speed and protects the engine in three cooperating ways.

**Rev limit.** Every engine-control cycle the firmware computes an RPM ceiling
(`0xffffa44c` + `0xffffa448`, from calibrated tables in `0xe560`), subtracts a
cold-engine / low-gear margin (3D tables `0x68fe0`/`0x68ffc`, up to 300 rpm), and
compares actual and predicted RPM against it with hysteresis (`0xe910`). When
RPM crosses the ceiling the decision raises the cut requests
`fuel_cut_request_a` (`0xffffa464`) / `fuel_cut_request_b` (`0xffffa465`).
Separately, `0xeefa` keeps rev-limit state with soft/hard RPM stages at
5500/5300 and 9000/8800 rpm (`0xffffa4ab`/`0xffffa4ac`).

**Fuel cut.** The phase dispatcher `0x20df0` runs the arbitration `0xedc4`
four times per 24-phase injection cycle (phase param ∈ {0, 6, 12, 18}), which
maps the requests onto the per-bank cut flags `fuel_cut_flag_a/b`
(`0xffffa444`/`0xffffa445`) and rebuilds the shared cut bitmask
`fuel_cut_bank_bitmask` (`0xffffa430`) in `0xe2d4`: bit 0 cuts bank A (leading
rotor side), bit 1 cuts bank B, and any of the shared fault flags — including
the immobilizer-authorized flag `0xffffc1d0` (clear = unauthorized) — cuts
both banks. The bitmask gates the injector pulse writes (`0xf960`,
`0xf4d8`/`0xfb8c` → `0x8b4c`) and, through the spark-cut latch chain
(`0x12938` → `0x128ac` → `0x129c0`), zeroes the per-rotor timing terms. Decel /
overrun fuel cut is a separate request source (`0x188a4`/`0x18aea` →
`fuel_cut_rpm_condition` `0x18cfe` → `fuel_cut_allowed` `0xffffa964`), which both
feeds the bitmask directly and inhibits the rev-limit request in `0xe910`.

**Limp.** On the throttle side, the limp monitor `0x33040` and cap calc
`0x33138` drive `throttle_demand_limiter` (`0xffffc028`) down toward a 25 %
floor, and `throttle_percent_and_demand_calc` `0x193c4` applies it as the outer
cap of throttle demand `0xffffa9bc`; pedal-fault flags additionally hard-cap
demand at 13.5 % (`0xffffa914`) or 15.0 %. The MIL itself is driven from stored
DTCs, not from the cut flags.

## 2. How it works, step by step

```mermaid
flowchart TD
    subgraph tasks["Execution order (per engine-control cycle)"]
        T1["0x211fe fueling_condition_flags_task"] --> F1["0xe560 rev_limit_base_calc<br/>writes limit cells 0xffffa448 / 0xffffa44c"]
        T2["fueling_main_task 0x20e40 @0x20e78"] --> F2["0xeefa rev_limit_state_update<br/>rpm stages a4ab/a4ac, state a4a4/a4a5/a4a8"]
        T3["dbw_task9_batch 0x1150e -> 0x2114a"] --> F3["0xe910 rev_limit_fuel_cut_decision<br/>limit - coolant margin vs rpm -> requests a464/a465"]
        T3 --> F4["0x1de6c fuel_cut_status_flags -> b0c8-b0cf"]
        T4["fueling_slow_task 0x21246"] --> F5["0x188a4 / 0x18cfe decel cut -> a96a/a964"]
        T5["dtc_fault_service_batch 0x118d0 -> 0x21434"] --> F6["0x18aea decel cut -> a96c"]
        T6["ref_task1_ 0x65f6 -> 0x11b7e -> 0x20df0<br/>4x per 24-phase cycle, param in {0,6,12,18}"] --> F7["0xedc4 fuel_cut_arbitration -> flags a444/a445 -> 0xe2d4 -> bitmask a430"]
        T6 --> F8["0x4737a / 0x2ca10 / 0xf4d8 rebuild a430, per-event cut state"]
        T7["0x11c78 / 0x11c84 -> 0x21106 / 0x21124"] --> F9["0xf960 fuel_cut_channel_apply<br/>a430 & tbl 0x4e27c -> skip pulse writes (0x84c2 -> 0x8b4c)"]
        T8["ignition_timing_main_task 0x142a4"] --> F10["0x12938 spark_cut_latch a68a, 0x12dec, 0x12e60"]
        T9["task8_sub_batch 0x114d0 -> 0x1447a"] --> F11["0x128ac -> a689, 0x129c0 zeroes a67c/a680"]
        T10["dbw_control_batch 0x22f86"] --> F12["0x33040 limp_home_monitor / 0x33138 -> c028 = clamp(...,25,100)"]
        T11["pedal_tp_sensor_batch 0x199d4 -> 0x193c4"] --> F13["demand a9bc = min(min(max(a9b4, bcf8), c028), 13.5 if a914)"]
    end
```

The limiter touches no pins of its own: its outputs reach the hardware through
the ATU-II injector channels (documented in
[`fueling_control_report.md`](../investigations/60E15120_N3J1E/fueling_control_report.md))
and the MIL (DTC path, [`dtc_control_report.md`](../investigations/60E15120_N3J1E/dtc_control_report.md)),
so no separate hardware setup diagram is needed; the chain above is the
firmware-level dataflow.

### 2.1 The RPM ceiling — `rev_limit_base_calc` 0xe560

`0xe560` (called from `0x211fe`) is the sole writer of the two limit cells.
`0xffffa448` = `a458 + a46c`: `a458` comes from 2D table `0x68f48` indexed by
the scaled engine-running timer (`0xffffa424` × 8) with +5000 / +10000 / +1500
rpm modifiers (`0xffffcca1`, DSC mode C `0xffffb2d0`, `0xffffa7b8`); `a46c` is
2D table `0x68f80` in neutral or 3D table `0x68fa8` in gear (coolant × gear).
`0xffffa44c` = `a454 + a45c`: 300 rpm (500 while cranking) plus 3D margin table
`0x68fc4` (clamped ≥ 200). It also writes the gear byte `current_gear_byte`
(`0xffffa461`): AT → `current_gear` `0xffffbc3d`, MT → 1 or 2.

### 2.2 Rev-limit state and decision — `0xeefa`, `0xe910`

`rev_limit_state_update` `0xeefa` (the inherited `ref_` name
`calculateRevLimiterFuelCut` sits at `0xeefe`, the second prologue instruction;
entry is `0xeefa`, called from `fueling_main_task` `0x20e40` at `0x20e78` via
pool word `0x21020`) keeps two hysteresis flags on `engine_speed_rpm`
(`0xffffb548`): `rpm_above_5500_flag` `0xffffa4ab` (set ≥ 5500, clear < 5300;
floats at ROM `0x6c744`/`0x6c748`) and `rpm_above_9000_flag` `0xffffa4ac` (set ≥
9000, clear < 8800; ROM `0x6c74c`/`0x6c750`), and maintains
`rev_limit_state_a/b/c` (`0xffffa4a4`/`a4a5`/`a4a8`, saturating counter vs
thresholds 275/450 at ROM `0x6c736`/`0x6c738`) gated on
`coolant_below_18c_flag` `0xffffa4a6`, `rev_limit_countdown_active` `0xffffa4aa`
(both from `rev_limit_conditionals` `0xee82`) and neutral `0xffffb53a`.
`rev_limit_fuel_cut_init` `0xee64` clears the state when `0xffff9f8c == 1`.

The decision `rev_limit_fuel_cut_decision` `0xe910` (946 B, called from
`0x2114a` ← `dbw_task9_batch` `0x1150e`) computes `limit = 0xffffa44c +
0xffffa448`, loads coolant×gear margins from 3D tables `0x68fe0`/`0x68ffc` into
`rev_limit_coolant_margin_a/b` (`0xffffa484`/`0xffffa488`, ×10 rpm per u8 cell,
up to 300 rpm cold in gears 1–4, else 50 rpm) and subtracts them, tracks
hysteresis flags `0xffffa49a`–`0xffffa4a0`, then writes the requests:
`fuel_cut_request_b` `0xffffa465` (cleared when `fuel_cut_allowed` `0xffffa964`,
`dsc_torque_limit_active` `0xffffb2cf` or `0xffffcc71` is set) and
`fuel_cut_request_a` `0xffffa464`. Both requests are written only by `0xe910`.

### 2.3 Decel / overrun fuel cut — `0x188a4`, `0x18aea`, `0x18cfe`

`decel_cut_request_a_calc` `0x188a4` (from `fueling_slow_task` `0x21246`) writes
`decel_cut_request_a` `0xffffa96a` under hysteresis flags (vss ≥ 3, coolant ≥
105 °C, rpm ≥ 5000/1000); `decel_cut_request_b_calc` `0x18aea` (from `0x21434`)
writes `decel_cut_request_b` `0xffffa96c` (rpm 8500/3000/1300 stages).
`fuel_cut_rpm_condition` `0x18cfe` combines them into `fuel_cut_allowed`
`0xffffa964` = (`a96a` && rpm ≥ 2500) || (`a96c` && rpm ≥ 1700), with
hysteresis flags `rpm_above_2500_flag`/`rpm_above_1700_flag`
(`0xffffa97c`/`0xffffa97d`).

### 2.4 Arbitration and the shared bitmask — `0x20df0`, `0xedc4`, `0xe2d4`

`fuel_cut_phase_dispatch` `0x20df0` (called from `0x11b7e`, itself in the
`ref_task1_` `0x65f6` chain) raises the interrupt mask and, only for phase param
∈ {0, 6, 12, 18}, calls `fuel_cut_arbitration` `0xedc4` through pool word
`0x20ffc` (ROM-verified = `0x0000edc4`) with `r4 = param`; then `0x4737a`,
`0x2ca10` and `0xf4d8` (pools `0x21000`/`0x21004`/`0x21008`). This pool word is
the repoint site of the upstream limiter-behavior patcher (see
[`reviews/limiter/README.md`](../investigations/60E15120_N3J1E/reviews/limiter/README.md)).

`0xedc4` maps the requests onto the flags: request A (`0xffffa464`) sets both
`fuel_cut_flag_a/b` (`0xffffa444`/`a445`) unconditionally; request B
(`0xffffa465`) on its rising edge (mirrors `0xffffa4a2`/`a4a3`) sets
`a444=1, a445=0` for param ∈ {6, 18} and `a444=0, a445=1` for param ∈ {0, 12};
otherwise both clear. It then tail-jumps to `fuel_cut_bitmask_build` `0xe2d4`
(pool `0xee60`).

`0xe2d4` (324 B) ORs the flags into `fuel_cut_bank_bitmask` `0xffffa430`
(store `mov.w` at `0xe438`, pool `0xe43e`): bit 0 (bank A) = OR(`a444`, `a4a4`,
`a964`, `0xffffc99c`, `0xffffcc71`, `0xffffbc86`, `0xffffcc72`, `0xffffca45`,
`0xffffcdbe`–`cdc1`) or `c1d0 == 0`; bit 1 (bank B) = the same with
`a445`/`a4a5`/`0xffffbc87`/`0xffffcc73`. Bit set = cut. Callers: `0xedc4`,
`0x1de6c`, `0x2ca10`, `0x34a04` (`immo_eeprom_key_read_kick`), `0x4737a` — so
the bitmask is rebuilt four times per 24-phase cycle plus on immo key-read and
in the diag monitor.

### 2.5 Fuel execution — `0xff04`, `0xf4d8`/`0xfb8c`, `0xf960` → `0x8b4c`

`fuel_cut_bitmask_get` `0xff04` is a 6-byte accessor returning `0xffffa430`
(pool `0x10000` = `0xa430`). Its two callers apply the cut:

- `injection_event_scheduler` `0xf4d8` (called every phase from `0x20df0`) reads
  it at `0xf658`, caches it in `fuel_cut_bitmask_mirror` `0xffffa56e`, and on
  change calls `injection_event_cut_update` `0xfb8c`, which walks the injection
  event structs at `0xffffa4b4` (stride `0x58`) and calls
  `injector_channel_disable` `0x85e4` (clears the per-injector enable at
  `0xffffa017`) when the event's channel bit is set in `a430`. The per-event
  cut byte (`event+1`) = (`tbl 0x4e27c[event[0xc]]` & `a56e`) != 0; pulse
  computation runs only when it is 0.
- `fuel_cut_channel_apply` `0xf960` (callers `0x21106`/`0x21124` ←
  `0x11c78`/`0x11c84`): if `a430 & u16[0x4e27c + 2*param]` the injector pulse
  writes are skipped entirely; otherwise it programs up to three injectors per
  phase from `tbl 0x4e2c8` (channel ids) / `tbl 0x4e2ce` (enable bytes) via thunk
  `0x84c2` → `injector_pulse_program` `0x8b4c` (the per-channel ATU-II pulse
  scheduler) with pulse width `int(fr4 / 0.25)` (ROM `0xfa90`), then sets
  `fuel_cut_applied_flag` `0xffffa56c`. Table `0x4e27c` is 16 u16 cells
  1, 2, 4, …, 0x8000 + terminator (the per-channel cut bitmask).

### 2.6 Spark cut — `0x12938` → `0x128ac` → `0x129c0`

In `ignition_timing_main_task` `0x142a4`, `spark_cut_latch_update` `0x12938`
reads `a444`/`a445` (pools `0x12a16`/`0x12a18`) and arms `spark_cut_latch`
`0xffffa68a` when a fuel-cut flag released on this call (mirrors
`0xffffa69f`/`a6a0`), at rpm ≥ 2000 (`0x72314`) with rpm drop ≤ 40 (`0x72310`),
under (`0xffffb534` || `0xffffca4c`) && `cranking_active` `0xffffaa62`.
`spark_cut_enable_calc` `0x128ac` (from `0x1447a` ← task batch `0x114d0`) turns
that into `spark_cut_active` `0xffffa689` = (`0xffffad18` != 0 && countdown
`0xffffa684` != 0 && `a68a`), and `per_rotor_timing_cut` `0x129c0` zeroes the
per-rotor timing terms `rotor_a/b_timing_term` (`0xffffa67c`/`0xffffa680`) when
`a689` is set (or `a444 && a445` both set, or neutral/low-rpm gates). Those
terms are scaled into `0xffffa66c`/`a670` by `timing_trim_scale_calc` `0x12e60`
and subtracted from the ignition timing at `0x125bc`/`0x125f6` — so spark is
cut per rotor by zeroing its timing term.
`fuel_cut_trim_countdown` `0x12dec` runs the diag-flag countdown (`b0cc`/`b0cd`)
feeding the same trim scale.

### 2.7 Limp — throttle demand cap `0xffffc028`

In `dbw_control_batch` `0x22f86`, `limp_home_monitor` `0x33040` decides limp
entry (threshold `0xffffc02c` = 500 default or tables `0x793e0`/`e4`/`e8` by
mode `0xffffbff3`/`0xffffbfe4`; latch `0xffffc030` clears when the condition
fails, in neutral, or when pedal demand is already below `c028`), and
`limp_demand_cap_calc` `0x33138` writes `throttle_demand_limiter`
`0xffffc028 = clamp(c034 + c038, 25.0, 100.0)` — 25 % is the limp-home floor.
`throttle_percent_and_demand_calc` `0x193c4` (from `pedal_tp_sensor_batch`
`0x199d4`) applies it: demand `0xffffa9bc` = min(min(max(pedal `0xffffa9b4`,
cruise `0xffffbcf8`), `c028`), 13.5 if `0xffffa914` else 100), with pedal-fault
paths forcing ≤ 13.5/15.0 %. Throttle limp (plate floor 20.0,
`limp_home_request` `0xffffcc99`) is the DBW subsystem's own limp and is
documented in
[`throttle_dbw_control_report.md`](throttle_dbw_control_report.md).

### 2.8 Diagnostics and monitoring

`fuel_cut_status_flags` `0x1de6c` (called from `0x2114a`) derives the status
flags `0xffffb0c8`–`0xffffb0cf` (per-bank cut active, either/both banks, any/both
of `a444`/`a445`, any/both of `a4a4`/`a4a5`) and rebuilds `a430` via `0xe2d4`.
Readers include the ignition trim countdown `0x12dec`, the misfire monitor
`0x26d70`, the catalyst monitor `0x43b2c` and the CAN/UDS reporting path. The
MIL (`0xffffd286`) is set from stored DTCs by `0x5a130`, not directly from the
cut flags.

### 2.9 Calibrated tables

| Table | Shape | Role |
|-------|-------|------|
| `0x68f48` | 2D, 6 u8 cells × 25 rpm | rev-limit base vs scaled engine-running timer (0xe560) |
| `0x68f80` | 2D, 16 cells, coolant axis | in-neutral component of `0xffffa448` |
| `0x68fa8` | 3D 16×6, coolant × gear | in-gear component of `0xffffa448` |
| `0x68fc4` | 3D 16×6 | in-gear margin added to `0xffffa44c` (≥ 200) |
| `0x68fe0` / `0x68ffc` | 3D 16×6 u8 × 10 rpm, coolant −40…110 °C × gear 1–6 | cold-engine/low-gear margin subtracted from the limit in `0xe910` (up to 300 rpm, else 50 rpm); also editor tables "Limiter Warm-Up Coolant Margin A/B" |
| `0x68f34` | 2D, 10 u8 cells × 0.005 | load threshold vs rpm used by the `0xe910` decision |
| `0x6a4dc` / `0x6a4f0` | 2D u16 × 0.01 / × 0.001 | predicted-rpm / IAT lookup terms in `0xe910` |
| `0x4e27c` | 16 u16 | per-channel cut bitmask (1 << ch) |
| `0x4e2c8` / `0x4e2ce` | 3 bytes per phase each | injector channel select / enable for `0xf960` |

The `0x68fxx` tables carry inherited upstream names ("Off Throttle Fuel Cut –
Fuel Resume …"); the dataflow above is what is verified here. These tables are
calibration: their cell values differ in every ROM of the corpus (§4.6).

## 3. Technical pseudocode

```c
// limit computation — 0xe560 rev_limit_base_calc (from 0x211fe)
a461 = (b534==1) ? current_gear_ffffbc3d : (bc41 ? 1 : 2);        // current_gear_byte
a468 = lookup_2d(decode_u16_affine(8.0, 0, engine_running_timer_ffffa424), tbl_0x68f48); // x25 rpm
a458 = a468 + (cca1 ? 5000 : 0) + (dsc_mode_c_ffffb2d0 ? 10000 : 0) + (a7b8 ? 1500 : 0);
a46c = neutral(b53a) ? lookup_2d(coolant_ffffa98c, tbl_0x68f80)
                    : lookup_3d(coolant_ffffa98c, a461, tbl_0x68fa8);
rev_limit_base_dynamic_ffffa448 = a458 + a46c;
a454 = cranking ? 500.0 : 300.0;
rev_limit_base_static_ffffa44c  = a454 + max(lookup_3d(coolant, a461, tbl_0x68fc4), 200.0);

// rev-limit state — 0xeefa rev_limit_state_update (from 0x20e40 @0x20e78)
rpm_above_5500_flag_ffffa4ab = hyst(rpm_ffffb548, 5500.0, 5300.0);  // ROM 0x6c744/0x6c748
rpm_above_9000_flag_ffffa4ac = hyst(rpm_ffffb548, 9000.0, 8800.0);  // ROM 0x6c74c/0x6c750
a4a4/a4a5/a4a8 = rev-limit state gated on a4a6 (coolant<18C) && a4aa (countdown) && !neutral;
// 0xee64 rev_limit_fuel_cut_init clears a4a4/a4a5/a4a8 when 0xffff9f8c==1;
// 0xee82 rev_limit_conditionals computes a4a6/a4aa/a4ae.

// decision — 0xe910 rev_limit_fuel_cut_decision (from 0x2114a)
limit = rev_limit_base_static_ffffa44c + rev_limit_base_dynamic_ffffa448;
rev_limit_coolant_margin_a_ffffa484 = lookup_3d(coolant_ffffa98c, gear a461, tbl_0x68fe0); // x10 rpm
rev_limit_coolant_margin_b_ffffa488 = lookup_3d(coolant_ffffa98c, gear a461, tbl_0x68ffc);
// hysteresis flags a49a-a4a0 on rpm/predicted-rpm vs limit and limit-margins
fuel_cut_request_b_ffffa465 = (rpm over limit-margin) && !(fuel_cut_allowed_ffffa964
                                   || dsc_torque_limit_active_ffffb2cf || DAT_ffffcc71);
fuel_cut_request_a_ffffa464 = (rpm over limit) && fuel_cut_request_b_ffffa465;

// decel cut — 0x188a4/0x18aea -> 0x18cfe
fuel_cut_allowed_ffffa964 = (decel_cut_request_a_ffffa96a && rpm >= 2500)
                         || (decel_cut_request_b_ffffa96c && rpm >= 1700);

// phase dispatch — 0x20df0 fuel_cut_phase_dispatch (from 0x11b7e), 4x per 24-phase cycle
if (param in {0, 6, 12, 18}) fuel_cut_arbitration_0xedc4(param);   // via pool word 0x20ffc
fuelCutSomething_0x4737a(param); FUN_0x2ca10(param); injection_event_scheduler_0xf4d8(param);

// arbitration — 0xedc4 fuel_cut_arbitration
if (fuel_cut_request_a_ffffa464)      { a444 = 1; a445 = 1; }
else if (fuel_cut_request_b_ffffa465 && rising_edge(a4a3)) {
    if (param in {6, 18}) { a444 = 1; a445 = 0; } else { a444 = 0; a445 = 1; } }
else                                { a444 = 0; a445 = 0; }
a4a2 = a464; a4a3 = a465;  jmp fuel_cut_bitmask_build_0xe2d4;

// bitmask — 0xe2d4 fuel_cut_bitmask_build
bit0 = a444|a4a4|a964|c99c|cc71|bc86|cc72|ca45|cdbe|cdbf|cdc0|cdc1 || (c1d0 == 0);
bit1 = a445|a4a5|a964|c99c|cc71|bc87|cc73|ca45|cdbe|cdbf|cdc0|cdc1 || (c1d0 == 0);
fuel_cut_bank_bitmask_ffffa430 = bit0 | (bit1 << 1);   // store mov.w at 0xe438

// fuel apply — 0xf960 fuel_cut_channel_apply (and 0xf4d8/0xfb8c per event)
mask = fuel_cut_bitmask_get_0xff04();                  // returns 0xffffa430
if (mask & u16[0x4e27c + 2*param]) skip_pulse_writes;   // channel cut
else for (i = 0..2) if (byte[0x4e2ce + 3*param + i] == 1)
    injector_pulse_program_0x8b4c(byte[0x4e2c8 + 3*param + i], int(fr4 / 0.25));
a56c = 1;

// spark cut — 0x12938 -> 0x128ac -> 0x129c0 (ignition task 0x142a4 / batch 0x114d0)
a68a = (b534||ca4c) && aa62 && released_edge(a444,a445) && rpm >= 2000.0 && rpm_drop <= 40.0;
a689 = (ad18 != 0) && (a684 != 0) && (a68a == 1);
if (b53a || a69c || a689 || rpm <= a7ac+10 || (a444 && a445)) { a67c = 0; a680 = 0; }

// limp — 0x33040/0x33138 in dbw_control_batch 0x22f86; applied by 0x193c4
throttle_demand_limiter_ffffc028 = clamp(c034 + c038, 25.0, 100.0);
demand_ffffa9bc = min(min(max(a9b4, cruise bcf8), c028), a914 ? 13.5 : 100.0);
```

## 4. Proof — evidence and validation

### 4.1 Memory map (mandatory)

#### Functions (ROM addresses)

| Address | Name | Role |
|---|---|---|
| `0x0000e560` | `rev_limit_base_calc` | sole writer of limit cells `0xffffa448`/`0xffffa44c`; gear byte `0xffffa461` (§2.1) |
| `0x0000e910` | `rev_limit_fuel_cut_decision` | limit − margins vs rpm → requests `a464`/`a465` (§2.2) |
| `0x0000eefa` | `rev_limit_state_update` | rpm stages `a4ab`/`a4ac`, state `a4a4`/`a4a5`/`a4a8` (`ref_` label `calculateRevLimiterFuelCut` at `0xeefe` = 2nd prologue instr) (§2.2) |
| `0x0000ee64` | `rev_limit_fuel_cut_init` | clears `a4a4`/`a4a5`/`a4a8` when `0xffff9f8c==1` |
| `0x0000ee82` | `rev_limit_conditionals` | `a4a6` coolant<18 °C, `a4aa`/`a4ae` countdown |
| `0x00020df0` | `fuel_cut_phase_dispatch` | calls `0xedc4` via pool word `0x20ffc` for param ∈ {0,6,12,18}; then `0x4737a`/`0x2ca10`/`0xf4d8` (§2.4) |
| `0x0000edc4` | `fuel_cut_arbitration` | requests + param → flags `a444`/`a445`, mirrors `a4a2`/`a4a3`; tail-jmp `0xe2d4` (§2.4) |
| `0x0000e2d4` | `fuel_cut_bitmask_build` | flags → `fuel_cut_bank_bitmask` `0xffffa430` (§2.4) |
| `0x0000ff04` | `fuel_cut_bitmask_get` | 6-byte accessor returning `0xffffa430` (§2.5) |
| `0x0000f4d8` | `injection_event_scheduler` | per-event cut byte from `a430`; calls `0xfb8c` on change (§2.5) |
| `0x0000fb8c` | `injection_event_cut_update` | walks events at `0xffffa4b4`, calls `0x85e4` (§2.5) |
| `0x0000f960` | `fuel_cut_channel_apply` | per-channel pulse apply/skip via `0x4e27c`/`0x4e2c8`/`0x4e2ce` (§2.5) |
| `0x00008b4c` | `injector_pulse_program` | per-channel ATU-II injector pulse scheduler (via thunk `0x84c2`) |
| `0x000085e4` | `injector_channel_disable` | clears per-injector enable at `0xffffa017` |
| `0x00012938` | `spark_cut_latch_update` | `a444`/`a445` release edge → `spark_cut_latch` `a68a` (§2.6) |
| `0x000128ac` | `spark_cut_enable_calc` | → `spark_cut_active` `a689` (§2.6) |
| `0x000129c0` | `per_rotor_timing_cut` | zeroes `a67c`/`a680` on cut (§2.6) |
| `0x00012dec` | `fuel_cut_trim_countdown` | diag flags `b0cc`/`b0cd` → trim countdown `a688` |
| `0x00012e60` | `timing_trim_scale_calc` | scales `a67c`/`a680` into `a66c`/`a670` |
| `0x000142a4` | `ignition_timing_main_task` | calls `0x12938` @`0x1430e`, `0x12dec` @`0x14316`, `0x12e60` @`0x1431c` |
| `0x000188a4` | `decel_cut_request_a_calc` | → `decel_cut_request_a` `0xffffa96a` (§2.3) |
| `0x00018aea` | `decel_cut_request_b_calc` | → `decel_cut_request_b` `0xffffa96c` (§2.3) |
| `0x00018cfe` | `fuel_cut_rpm_condition` | → `fuel_cut_allowed` `0xffffa964`, flags `a97c`/`a97d` |
| `0x0001de6c` | `fuel_cut_status_flags` | status flags `0xffffb0c8`–`b0cf`; rebuilds `a430` via `0xe2d4` (§2.8) |
| `0x00033040` | `limp_home_monitor` | limp latch `0xffffc030`, reads `c028` (§2.7) |
| `0x00033138` | `limp_demand_cap_calc` | writes `c028 = clamp(c034+c038, 25, 100)` (§2.7) |
| `0x000193c4` | `throttle_percent_and_demand_calc` | demand `a9bc` capped by `c028` / 13.5 % (§2.7) |
| `0x00021246` | `fueling_slow_task` | task[11] worker calling `0x188a4`/`0x18cfe` |
| `0x0002ca10` | `FUN_0002ca10` | phase flag update, calls `0xe2d4` (from `0x20df0`) |
| `0x0004737a` | `ref_fuelCutSomethingSomething` | per-rotor cut levels, calls `0xe2d4` (from `0x20df0`) |

#### RAM (0xffff…)

| Address | Name | Meaning |
|---|---|---|
| `0xffffa430` | `fuel_cut_bank_bitmask` | u16; bit0 bank-A cut, bit1 bank-B cut; written by `0xe2d4`, read by `0xff04` |
| `0xffffa444` / `0xffffa445` | `fuel_cut_flag_a` / `fuel_cut_flag_b` | per-bank cut flags, set by `0xedc4` |
| `0xffffa464` / `0xffffa465` | `fuel_cut_request_a` / `fuel_cut_request_b` | cut requests, written only by `0xe910` |
| `0xffffa4a2` / `0xffffa4a3` | `fuel_cut_request_a_prev` / `fuel_cut_request_b_prev` | request mirrors, `0xedc4` |
| `0xffffa448` | `rev_limit_base_dynamic` | limit component, written only by `0xe560` |
| `0xffffa44c` | `rev_limit_base_static` | limit component (300/500 + 3D margin ≥ 200), `0xe560` |
| `0xffffa484` / `0xffffa488` | `rev_limit_coolant_margin_a` / `_b` | 3D tbl `0x68fe0`/`0x68ffc` margins, `0xe910` |
| `0xffffa4a4` / `0xffffa4a5` / `0xffffa4a8` | `rev_limit_state_a` / `_b` / `_c` | rev-limit state, `0xeefa`/`0xee64` |
| `0xffffa4a6` / `0xffffa4aa` / `0xffffa4ae` | `coolant_below_18c_flag` / `rev_limit_countdown_active` / `rev_limit_countdown` | `0xee82` |
| `0xffffa4ab` / `0xffffa4ac` | `rpm_above_5500_flag` / `rpm_above_9000_flag` | rpm stages, `0xeefa` (5500/5300, 9000/8800) |
| `0xffffa461` | `current_gear_byte` | gear decode for the 3D tables, `0xe560` |
| `0xffffa964` | `fuel_cut_allowed` | decel-cut gate, `0x18cfe` |
| `0xffffa96a` / `0xffffa96c` | `decel_cut_request_a` / `_b` | decel requests, `0x188a4`/`0x18aea` |
| `0xffffa97c` / `0xffffa97d` | `rpm_above_2500_flag` / `rpm_above_1700_flag` | rpm hysteresis, `0x18cfe` |
| `0xffffa56e` | `fuel_cut_bitmask_mirror` | cached `a430`, `0xf4d8` |
| `0xffffa56c` | `fuel_cut_applied_flag` | set by `0xf960` after apply |
| `0xffffa67c` / `0xffffa680` | `rotor_a_timing_term` / `rotor_b_timing_term` | per-rotor timing terms zeroed on cut, `0x129c0` |
| `0xffffa68a` | `spark_cut_latch` | spark-cut latch, `0x12938` |
| `0xffffa689` | `spark_cut_active` | spark cut enable, `0x128ac` |
| `0xffffc028` | `throttle_demand_limiter` | limp demand cap [25,100] %, written by `0x33138`, read by `0x193c4`/`0x33040` |
| `0xffffb548` | `engine_speed_rpm` | float rpm, read by `0xeefa`/`0xe910`/`0x12938`/`0x18cfe` |
| `0xffffa98c` | `inferred_coolant_temperature_ffffa98c` | coolant, x-axis of the 3D margin tables |
| `0xffffa428` | `engine_running` | gate in `0xe910` |
| `0xffffaa62` | `cranking_active` | gate in `0xe910`/`0x12938` |
| `0xffffb534` | `automatic_transmission` | AT/MT select in `0xe910`/`0xe560`/`0x12938` |
| `0xffffb2cf` | `dsc_torque_limit_active` | inhibits `a465` in `0xe910` |
| `0xffffc1d0` | `inferred_ram_c1d0_ffffc1d0` | immo-authorized; ==0 cuts both banks in `0xe2d4` |
| `0xffffbcf8` | `cruise_output_percent` | cruise demand mixed into `a9bc` |
| `0xffffa9b4` | `accelerator_pedal_1_percent` | pedal demand |
| `0xffffa9bc` | `inferred_ram_a9bc_ffffa9bc` | final throttle demand (capped) |
| `0xffffb53a` | `DAT_ffffb53a` | neutral flag (gear logic; unnamed here) |
| `0xffffa914` | `DAT_ffffa914` | pedal-fault flag gating the 13.5 % cap (unnamed here) |
| `0xffffad18` | `inferred_ram_ad18_ffffad18` | gate for `a689` in `0x128ac` |
| `0xffffbbb4` | `vehicle_speed_ffffbbb4` | vss, gates `a684` in `0x128ac` |

#### ROM tables, pools and constants

| Address | Contents |
|---|---|
| `0x68f48` / `0x68f80` / `0x68fa8` / `0x68fc4` | limit base/margin tables feeding `0xe560` (§2.9) |
| `0x68fe0` / `0x68ffc` | 3D 16×6 u8 ×10 rpm coolant×gear margin tables of `0xe910` (data `0x6c61c`/`0x6c6d4`) |
| `0x68f34` / `0x6a4dc` / `0x6a4f0` | 2D decision tables of `0xe910` |
| `0x4e27c` | 16 u16 per-channel cut bitmask (1,2,4,…,0x8000,0) |
| `0x4e2c8` / `0x4e2ce` / `0x4e2a8` | injector channel select / enable / event-type fn-ptr table |
| `0x20ffc` | pool word = `0x0000edc4` — `0x20df0`'s call target for `0xedc4` (patcher repoint site) |
| `0x21020` | pool word = `0x0000eefa` — `0x20e40`'s call of `0xeefa` |
| `0x10000` | pool word = `0xa430` — `0xff04` accessor |
| `0x6c744`/`0x6c748`/`0x6c74c`/`0x6c750` | floats 5500/200/9000/200 rpm (stages of `0xeefa`) |
| `0x6c736`/`0x6c738` | words 275/450 (`a4a8` thresholds) |
| `0x72310`/`0x72314`/`0x72308` | floats 40.0/2000.0, word 0xfa (`0x12938`/`0x128ac`) |
| `0xfa90` | float 0.25 (`0xf960` pulse divisor) |

### 4.2 Labeling applied

New accepted aliases: 18 functions, 15 RAM cells, 3 lookup tables,
appended to
[`accepted_function_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv),
[`accepted_ram_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_ram_aliases.tsv)
and
[`accepted_lookup_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_lookup_aliases.tsv)
by the idempotent generator
[`review_limiter_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_limiter_labels.py),
and recorded in
[`limiter_labels.json`](../../data/labels/60E15120_N3J1E/limiter_labels.json).
The names were folded into the export by the `annotate_source_review.py` →
`integrate_reviewed_names.py` → `refine_comment_merge.py` chain (see
[`rebuild.sh`](../../utilities/scripts/rx8-pcm-pipeline/rebuild.sh)). Existing
labels kept: `fuel_cut_arbitration` `0xedc4`, `fuel_cut_bitmask_build` `0xe2d4`,
`fuel_cut_rpm_condition` `0x18cfe`, `rev_limit_conditionals` `0xee82`,
`rev_limit_fuel_cut_init` `0xee64`, the `a444`/`a445`/`a464`/`a465` family, and
the `ref_` name `calculateRevLimiterFuelCut` at `0xeefe`.

### 4.3 Corrections

- `calculateRevLimiterFuelCut` (`ref_`, inherited) is keyed at `0xeefe`, which
  is the *second* prologue instruction of the function whose entry is `0xeefa`
  (`mov #0,r4` at `0xeefa`; 372-byte body). The accepted alias
  `rev_limit_state_update` is keyed at the entry `0xeefa`; both addresses are
  recorded so the `ref_` label keeps resolving.
- The fueling report's open item "requesters of `fuel_cut_request_a/b`
  `0xffffa464`/`a465` (0xf960, tables `0x4e27c`/`0x4e2c8`)" is resolved here:
  the sole writer of both requests is `0xe910`; `0xf960` is the per-channel
  *consumer* (pulse apply), not a requester. The fueling report §10.2 pointer is
  updated to this report.
- The patcher-spec claim in
  [`reviews/limiter/README.md`](../investigations/60E15120_N3J1E/reviews/limiter/README.md)
  ("locates uniquely in 8/10 stock ROMs; the 60E32000 pair has a different
  limiter body") is confirmed by the corpus-wide byte comparison (§4.6).

### 4.4 Files

| Artifact | Path |
|---|---|
| Review evidence (folder) | [`docs/investigations/60E15120_N3J1E/reviews/limiter/`](../investigations/60E15120_N3J1E/reviews/limiter/README.md) |
| Request-side trace | [`rev_limit_request_side.md`](../investigations/60E15120_N3J1E/reviews/limiter/rev_limit_request_side.md) |
| Consumer + limp trace | [`consumers_limp.md`](../investigations/60E15120_N3J1E/reviews/limiter/consumers_limp.md) |
| Request-side RAM map | [`ram_map_request_side.md`](../investigations/60E15120_N3J1E/reviews/limiter/ram_map_request_side.md) |
| Table dumps | [`tables_limiter.md`](../investigations/60E15120_N3J1E/reviews/limiter/tables_limiter.md) |
| Cross-ROM + docs survey | [`cross_rom_and_docs.md`](../investigations/60E15120_N3J1E/reviews/limiter/cross_rom_and_docs.md) |
| Disassembly traces | [`disasm_rev_limit.txt`](../investigations/60E15120_N3J1E/reviews/limiter/disasm_rev_limit.txt), [`disasm_e910_decision.txt`](../investigations/60E15120_N3J1E/reviews/limiter/disasm_e910_decision.txt), [`disasm_consumers.txt`](../investigations/60E15120_N3J1E/reviews/limiter/disasm_consumers.txt) |
| Pool-reference scan | [`refs_scan.txt`](../investigations/60E15120_N3J1E/reviews/limiter/refs_scan.txt) |
| Emulator logs | [`dyn_e2d4.txt`](../investigations/60E15120_N3J1E/reviews/limiter/dyn_e2d4.txt), [`dyn_limiter.txt`](../investigations/60E15120_N3J1E/reviews/limiter/dyn_limiter.txt) |
| Raw-bin re-verify log | [`rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/limiter/rawbin_reverify_log.txt) |
| Review validation + notes | [`validation.json`](../investigations/60E15120_N3J1E/reviews/limiter/validation.json), [`REVIEW_NOTES.md`](../investigations/60E15120_N3J1E/reviews/limiter/REVIEW_NOTES.md) |
| Label record (JSON) | [`data/labels/60E15120_N3J1E/limiter_labels.json`](../../data/labels/60E15120_N3J1E/limiter_labels.json) |
| Label generator (idempotent, in `rebuild.sh`) | [`review_limiter_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_limiter_labels.py) |
| Raw-bin verifier | [`verify_limiter_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_limiter_chain.py) |
| Static tests | [`tests/test_limiter.py`](../../tests/test_limiter.py) |
| Dynamic emulator tests | [`tests/test_limiter_dynamic.py`](../../tests/test_limiter_dynamic.py) |

### 4.5 Validation

- ROM SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`,
  512 KiB, asserted unchanged by
  [`validate_export.py`](../../utilities/scripts/rx8-pcm-pipeline/validate_export.py)
  and by the raw-bin verifier: **72/72 pool-word / instruction / constant checks
  pass** —
  [`rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/limiter/rawbin_reverify_log.txt)
  (generator `verify_limiter_chain.py`).
- Dynamic (SH-2E emulator, `harness.call` against the real ROM code):
  `0xe2d4` bit polarity and the `c1d0==0` immo term
  ([`dyn_e2d4.txt`](../investigations/60E15120_N3J1E/reviews/limiter/dyn_e2d4.txt));
  `0xff04` returns `a430`; `0xedc4` arbitration (request A → both flags →
  `a430=3`; request B rising edge → bank-select by param 6/0 → `a430=1`/`2`;
  held request → cleared → `a430=0`); `0xeefa` rpm hysteresis 5500/9000 —
  [`dyn_limiter.txt`](../investigations/60E15120_N3J1E/reviews/limiter/dyn_limiter.txt).
  `tests/test_limiter_dynamic.py` re-runs these in pytest.
- Static tests: `python -m pytest tests/test_limiter.py` (ROM bytes, pools,
  callgraph edges, label-record ↔ TSV coverage, export integration).
- Pipeline validators `validate_export.py`, `validate_reports.py`,
  `verify_claims.py`, `verify_readability.py`, `verify_math_units.py` and
  `python -m pytest tests/` pass with this change.

### 4.6 Limits

- **Per-ROM differences.** Byte comparison of the limiter block
  (`0xe910`–`0xf000` decision, `0xedc4`–`0xef00` arbitration, `0xe2d4` bitmask,
  `0xff04` consumer) across all 11 corpus ROMs
  ([`cross_rom_and_docs.md`](../investigations/60E15120_N3J1E/reviews/limiter/cross_rom_and_docs.md)):
  8 of 10 stock ROMs contain the reference body (relocated by +0x4 / +0x14 /
  +0x298 / +0x29c; only pc-relative/pool bytes differ; own dump
  `60E0G500_N3ZHEC` keeps the reference addresses with the arbitration block
  byte-identical); the `60E32000` pair (`N3M5E`/`N3N5EB`) has a **different
  limiter body** (no relocation match; different request-flag layout — they
  reference `0xffffa464` but never `0xffffa465`). The bitmask builder `0xe2d4`
  and the fuel consumer `0xff04` are shared corpus-wide. The calibration tables
  `0x68f80`–`0x69100` differ in every ROM (calibration, legitimately per-ROM).
  Spark-consumer windows (`0x12938`/`0x128ac`/`0x129c0`/`0x142a4`/`0x20df0`)
  did not relocate-match across families — per-ROM differences there are
  documented per ROM, not re-derived here.
- The split between the two margin tables `0x68fe0`/`0x68ffc` (identical cells
  in the reference ROM) is not established; both feed `0xe910` into
  `0xffffa484`/`a488`.
- The misc flags OR-ed into the bitmask by `0xe2d4` (`0xffffc99c`,
  `0xffffcc71`/`cc72`/`cc73`, `0xffffbc86`/`bc87`, `0xffffca45`,
  `0xffffcdbe`–`cdc1`) are produced by other subsystems (DSC, misfire, catalyst
  monitors, …) — recorded here with addresses only; see
  [`dsc_can_arbitration_report.md`](../investigations/60E15120_N3J1E/dsc_can_arbitration_report.md),
  [`misfire_detection_report.md`](misfire_detection_report.md) and
  [`emissions_monitor_framework_report.md`](emissions_monitor_framework_report.md).
- The vehicle **speed** limiter (`0x32f8a`/`0x333c6`) belongs to
  [`cruise_control_report.md`](../investigations/60E15120_N3J1E/cruise_control_report.md),
  not to this rev limiter. Throttle limp plate (`limp_home_request`
  `0xffffcc99`) belongs to
  [`throttle_dbw_control_report.md`](throttle_dbw_control_report.md).
- `0xe910`'s full mode arithmetic (mode r12, threshold word `a48e` from
  `0x6c29a`/`0x6c29e`, counters `a490`–`a498`) is traced in
  [`disasm_e910_decision.txt`](../investigations/60E15120_N3J1E/reviews/limiter/disasm_e910_decision.txt);
  the 10,000-rpm observations in
  [`reviews/reset_at_10000_rpm.md`](../investigations/60E15120_N3J1E/reviews/reset_at_10000_rpm.md)
  are a separate review and found no reset path.
- Channel → connector-terminal mapping for the injector outputs is board-level
  and covered by the fueling report; not re-derived here.

### 4.7 Related reports

- [`fueling_control_report.md`](../investigations/60E15120_N3J1E/fueling_control_report.md)
  — fuel-cut arbitration was §10.2 there; the injection scheduler and injector
  pin mapping live here-side upstream of §2.5.
- [`throttle_dbw_control_report.md`](throttle_dbw_control_report.md) — demand
  cap consumer `0x193c4` and throttle limp.
- [`cruise_control_report.md`](../investigations/60E15120_N3J1E/cruise_control_report.md)
  — cruise demand `0xffffbcf8` mixed into `a9bc`; vehicle speed limiter.
- [`immobilizer_report.md`](immobilizer_report.md) — `0xffffc1d0` immo flag
  cutting both banks via `0xe2d4`; `0x34a04` key-read kick.
- [`knock_control_report.md`](knock_control_report.md) — timing trim path the
  spark cut zeroes (`0x125bc`/`0x125f6`).
- [`fuel_pump_control_report.md`](fuel_pump_control_report.md) — injectors-off
  flag `0xffffa42c` and pump grace terms during cut.
- [`starting_cranking_report.md`](starting_cranking_report.md) — cranking gates
  (`0xffffaa62`, `0xffffa428`) read by `0xe910`/`0x12938`.
- [`misfire_detection_report.md`](misfire_detection_report.md) and
  [`emissions_monitor_framework_report.md`](emissions_monitor_framework_report.md)
  — consumers of the `0xe2d4` bitmask / `b0c8`–`b0cf` status flags.
- Per-ROM evidence and the patcher spec:
  [`reviews/limiter/`](../investigations/60E15120_N3J1E/reviews/limiter/).
