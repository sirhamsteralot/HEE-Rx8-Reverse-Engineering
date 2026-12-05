# A/C compressor clutch control — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-12-05 | Initial report | 1 |
| 2026-12-05 | Corrected against the disassembly: WOT-cut set/release conditions had the previous-throttle test and the 45.045/0x5e clause inverted, the 1.94/2.085 flag is a low-threshold latch (not a set-inside-window), the `0x2e840` caller was the task (not the `0x2f11c` thunk), the 45.045/0x5e constants are used by `0x2eb1c` only, and the delay-counter pass counts; renamed `ac_pressure_window` → `ac_low_threshold_latch` | 2 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here). List only ROMs actually investigated for this subsystem
(the reference ROM always present):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | A/C compressor clutch relay on PJ7 driven from the gate chain `0x2f122` → `0x2e9a4` → `0x2e89c` → `0xffffbd68` |

All content in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly and the raw ROM bytes; the PJ7 output drive was additionally
exercised dynamically in the SH-2E emulator (§4.5).

## 1. Introduction — what this subsystem is and does

The PCM switches the air-conditioning compressor clutch itself: it drives a
relay output on port bit **PJ7** (`PJDR_W` `0xfffff76c` bit 0x80, SH7055F
package pin 183). The wiring book associates the A/C relay with PCM terminal
**5AA**, and the refrigerant pressure switches with terminals **4W** (high and
low pressure) and **4Z** (medium pressure)
([`docs/architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md)).
Package-pin to connector-terminal routing is board-level and not traced in
this repo; the 5AA association is a candidate from the pinout document.

In firmware the clutch request is a single RAM flag `ac_clutch_on`
(`0xffffbd69`), recomputed each slow-task pass by the A/C compressor control
batch. The flag can only come on when the engine has been running long enough
(an engine-on-time table lookup), the injectors are not cut, engine speed is
inside 600–7800 rpm, coolant temperature is below 118 °C, the wide-open-
throttle and load cut flags are clear, and the overheat toggle is set. A second
stage (`ref_calculateACClutchOn__` `0x2e89c`) turns the request into the relay
drive flag `ac_clutch_relay_drive` (`0xffffbd68`) with hysteresis on the delay
counters: the drive drops on the sixth consecutive request-off pass and
engages on the fifteenth request-on pass, because the 0x5/0xe thresholds are
compared before the counters advance. The drive flag is written to PJ7 by two
output routines — a diagnostic-gated one called from the task (`0x2e840`) and
a direct one called from the start-up sequence (`0x2e800` via thunk
`0x2f11c`).

The `ac_clutch_on` flag is also consumed downstream: the idle-speed chain uses
it to select A/C idle-air compensation and an idle A/C gate
(`0x165d6` → `0xffffa8bc`), and the cooling-fan high-speed decision reads the
drive flag together with the A/C switch (`0x2f65c`).

## 2. How it works, step by step

```mermaid
flowchart LR
    T[task[11] slow batch 0x117ac] --> M[ac_compressor_control_main 0x2f122<br/>SR mask 0x10]
    M --> C1[ac_wot_cut_calc 0x2eb1c<br/>-> 0xffffbd72]
    M --> C2[ac_part_load_cut_calc 0x2ebda<br/>-> 0xffffbd73]
    M --> C3[ac_overheat_toggle 0x2f04c<br/>-> 0xffffbd76]
    M --> C4[ac_low_threshold_latch 0x2f0c6<br/>-> 0xffffbd6a]
    M --> G[ac_clutch_on_gate 0x2e9a4<br/>-> ac_clutch_on 0xffffbd69]
    M --> D[ref_calculateACClutchOn__ 0x2e89c<br/>hysteresis -> ac_clutch_relay_drive 0xffffbd68]
    M --> O[ac_clutch_relay_drive_pj7_diag 0x2e840<br/>PJ7 bit 0x80]
    S[start-up 0x1102a] --> TH[thunk 0x2f11c] --> O2[ac_clutch_relay_drive_pj7 0x2e800<br/>PJ7 bit 0x80]
    O --> PJ7[(PJDR_W 0xfffff76c bit 0x80<br/>pkg pin 183 -> harness 5AA candidate)]
    O2 --> PJ7
    SW[get_ac_switch_status 0x2f868<br/>expander 0xffff9ecd bit 2 -> 0xffffbdb8] --> C2
```

### 2.1 Hardware setup

```mermaid
flowchart LR
    subgraph PCM [SH7055F PCM]
        PJ7[PJ7 output<br/>PJDR_W 0xfffff76c bit 0x80] --> PIN[pkg pin 183]
        EXP[SCI0 input expander latch<br/>0xffff9ecd bit 2] --> SWIN[A/C request switch<br/>0xffffbdb8, active low]
        AN[analog input 0xffffc6ac] --> PW[low latch: 1 up to 1.94, 0 above 2.085]
    end
    PIN -. board routing, not traced .-> T5AA[harness terminal 5AA<br/>A/C relay]
    T5AA --> RELAY[A/C relay] --> CLUTCH[compressor clutch coil]
    SW[4W / 4Z refrigerant pressure switches] -. harness inputs, firmware path not traced .-> PCM
```

The traced firmware path is PJ7 → `0xfffff76c` bit 0x80; the package-pin to
harness-terminal hop (pin 183 → 5AA) is a candidate association from the pinout
document, not a traced wire. The A/C request switch arrives over the SCI0
input expander (transport documented in
[`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md)):
`get_ac_switch_status` `0x2f868` latches `0xffffbdb8 = (0xffff9ecd & 4) == 0`
(active low). The refrigerant pressure switches on 4W/4Z are harness inputs;
their firmware-side pin path is not traced in this report (§4.6).

### 2.2 Task scheduling

The A/C compressor control batch `ac_compressor_control_main` `0x2f122` runs
inside the slow task batch `slow_task_batch_main` `0x117ac` (task[11], entry
`0x6584`): the call site is `mov.l @(0x11a00,pc),r2` at `0x11820` with pool
`0x11a00 = 0x2f122`. The batch raises the interrupt mask to 0x10
(`0x3920` with r4=0x10 at `0x2f12a`), then calls the condition calculators,
the on-gate, the drive decision and the diagnostic-gated output in that order
(pools `0x2f168 = 0x2eb1c`, `0x2f16c = 0x2ebda`, `0x2f170 = 0x2f04c`,
`0x2f174 = 0x2f0c6`, `0x2f178 = 0x2e9a4`, `0x2f17c = 0x2e89c`,
`0x2f180 = 0x2e840`), and tail-jumps to `0x3934` to restore SR (pool
`0x2f184 = 0x3934`).

### 2.3 Condition calculations

- **Wide-open-throttle cut** — `ac_wot_cut_calc` `0x2eb1c` sets
  `ac_wot_cut_active` `0xffffbd72` only on a rising edge through 60.06 %: the
  inferred throttle position `0xffffad44` is at or above 60.06 % (ROM f32
  `0x774d4`) while the previous sample `0xffffbd78` is below it, and the
  counter `0xffffbd6c` is above 0x9c (ROM `0x774ac`); the set also clears the
  counter. The flag is cleared when that counter is above 0x9c without the
  edge, when the throttle is at or below 45.045 % (ROM `0x774d8`), or when it
  is above 45.045 % with the counter above 0x5e (ROM `0x774ae`) and the A/C
  switch `0xffffbdb8` on; the remaining combinations leave it unchanged. The
  counter increments once per pass (saturating) and `0xffffbd78` latches the
  throttle position.
- **Load cut** — `ac_part_load_cut_calc` `0x2ebda` looks up two coolant-keyed
  tables (descriptors `0x6a934` → `0xffffbd7c`, `0x6a948` → `0xffffbd80`) and
  derives the part-throttle cut flag `0xffffbd74` and the rpm-drop cut flag
  `0xffffbd75`; the composite `ac_load_cut_active` `0xffffbd73` is set when
  `0xffffbd9d == 0`, `0xffffbd9b == 1`, `0xffffbd9c == 0` and either cut flag
  is active.
- **Overheat toggle** — `ac_overheat_toggle` `0x2f04c` sets `0xffffbd93` when
  the inferred coolant temperature `0xffffa98c` reaches 110.0 °C (ROM f32
  `0x77500`, hysteresis 107.5 °C) and drives `ac_overheat_toggle`
  `0xffffbd76` once per 0x138-count period of the counter `0xffffbd8a` (ROM
  `0x774be`): it toggles while the overheat flag was already set in the
  previous pass, and it is set to 1 otherwise.
- **Low-threshold latch** — `ac_low_threshold_latch` `0x2f0c6` sets
  `ac_low_threshold_latch` `0xffffbd6a` to 1 while `0xffffc6ac` is at or below
  1.94 (ROM f32 `0x77508`), clears it to 0 only when the value is above 2.085
  (1.94 + 0.145 at ROM `0x7750c`), and leaves it unchanged between the two
  thresholds; the flag is not set inside 1.94–2.085.

### 2.4 The clutch-on gate

`ac_clutch_on_gate` `0x2e9a4` sets `ac_clutch_on` `0xffffbd69 = 1` only when all
of the following hold: engine-running flag `0xffffbf3c == 1`; the
engine-running timer `0xffffa424` has passed the engine-on-time threshold
looked up from table descriptor `0x6a95c` keyed on coolant temperature (result
`0xffffbd88`); injectors are not off (`0xffffa42c == 0`); the run counter
`0xffffbd92` is above 2 (it counts up while the injectors are on); the rpm
gates `0xffffbd96 == 1` and `0xffffbd97 == 0` (600.0/7800.0 rpm, ROM `0x774c0`/
`0x774c4`, inner hysteresis 400.0/7300.0); the coolant gate `0xffffbd98 == 0`
(118.0 °C, ROM `0x774cc`, inner 115.5 °C); `0xffffc5e6 == 0`;
`0xffffbd72 == 0`; `0xffffbd73 == 0`; and `0xffffbd76 == 1`. Otherwise
`0xffffbd69 = 0`.

### 2.5 The drive decision

`ref_calculateACClutchOn__` `0x2e89c` recomputes the rpm flags
`ac_rpm_above_min` `0xffffbd94` (rpm `0xffffb548` ≥ 600.0) and
`ac_rpm_above_max` `0xffffbd95` (rpm ≥ 7800.0) with inner hysteresis 400.0 /
7300.0, then applies hysteresis to the request: while `0xffffbd69 == 0` the
drive `0xffffbd68` is forced to 0 as soon as the off-delay counter
`0xffffbd86` reaches 0x5 (ROM `0x774aa`) or any of `0xffffbd94 == 0`,
`0xffffbd95 == 1`, `0xffffbd72 == 1`, `0xffffbd73 == 1` holds; while
`0xffffbd69 == 1` the drive is set to 1 once the on-delay counter
`0xffffbd84` reaches 0xe (ROM `0x774a8`). Both counters saturate at 0xffff.

### 2.6 The PJ7 output

`ac_clutch_relay_drive_pj7_diag` `0x2e840` (called from the task `0x2f122`)
writes PJ7 = (`0x5c56c(0xffffbd68) == 1`) — the diagnostic actuator-override
gate — and `ac_clutch_relay_drive_pj7` `0x2e800` (called from the start-up
sequence `0x1102a` via thunk `0x2f11c`, call site `0x11128`, pool
`0x11300 = 0x2f11c`) writes PJ7 = (`0xffffbd68 == 1`) directly. Both use the
bit helper `ref_setRegister_REG_BIT_VAL` `0x4bbc` on `PJDR_W` `0xfffff76c`
mask 0x80 under SR mask 0xe0 (pools `0x2e882 = 0xe0`, `0x2e884 = 0xbd68`,
`0x2e886 = 0xf76c`, `0x2e888 = 0x0080`, `0x2e890 = 0x4bbc`, gate pool
`0x2e898 = 0x5c56c`).

### 2.7 Downstream consumers of the clutch flags

`ac_clutch_on` `0xffffbd69` is read by the idle chain — `idle_ac_clutch_gate`
`0x165d6` (→ `0xffffa8bc`), the idle-air correction select `0x16900`, and
`0x14944` — and mirrored to CAN/status cells by `0x14baa` (`0xffffa823`) and
`0x16428` (`0xffffa8bf`). The cooling-fan high-speed decision `0x2f65c` reads
`0xffffbd68` together with the A/C switch `0xffffbdb8` as one of its
high-speed conditions.

## 3. Technical pseudocode

```c
// task[11] slow batch 0x117ac (mov.l @(0x11a00,pc) at 0x11820, pool 0x11a00 = 0x2f122)
void ac_compressor_control_main(void) {              // 0x2f122, SR mask 0x10
    ac_wot_cut_calc();                               // 0x2eb1c -> 0xffffbd72
    ac_part_load_cut_calc();                         // 0x2ebda -> 0xffffbd73
    ac_overheat_toggle();                            // 0x2f04c -> 0xffffbd76 / 0xffffbd93
    ac_low_threshold_latch();                        // 0x2f0c6 -> 0xffffbd6a
    ac_clutch_on_gate();                             // 0x2e9a4 -> ac_clutch_on 0xffffbd69
    ref_calculateACClutchOn__();                     // 0x2e89c -> ac_clutch_relay_drive 0xffffbd68
    ac_clutch_relay_drive_pj7_diag();                // 0x2e840 -> PJ7
}

bool get_ac_switch_status(void) {                    // 0x2f868
    return (ac_switch_ffffbdb8 = (DAT_ffff9ecd & 4) == 0);   // active low, expander bit 2
}

void ac_clutch_on_gate(void) {                       // 0x2e9a4
    bd88 = rx8_lookup_2d_raw_u16(coolant_0xffffa98c, &tbl_0006a95c);   // engine-on-time threshold
    bd96 = rpm_0xffffb548 >= 600.0;                  // ROM 0x774c0; inner 400.0
    bd97 = rpm_0xffffb548 >= 7800.0;                 // ROM 0x774c4; inner 7300.0 (7800 - 500.0, ROM 0x774c8)
    bd98 = coolant_0xffffa98c >= 118.0;              // ROM 0x774cc; inner 115.5 (118 - 2.5, ROM 0x774d0)
    if (bf3c == 1 && bd88 <= engine_running_timer_0xffffa424
        && injectors_off_0xffffa42c == 0 && bd92 > 2
        && bd96 == 1 && bd97 == 0 && bd98 == 0 && c5e6 == 0
        && bd72 == 0 && bd73 == 0 && bd76 == 1)
        ac_clutch_on_0xffffbd69 = 1;
    else
        ac_clutch_on_0xffffbd69 = 0;
    bd92 = (injectors_off_0xffffa42c == 0) ? sat_u8(bd92 + 1) : 0;
}

void ref_calculateACClutchOn__(void) {               // 0x2e89c
    bd94 = rpm_0xffffb548 >= 600.0;                  // ROM 0x774c0, inner 400.0 (0xc3480000, -200.0)
    bd95 = rpm_0xffffb548 >= 7800.0;                 // ROM 0x774c4, inner 7300.0
    if (ac_clutch_on_0xffffbd69 == 0) {
        if (bd86 >= ROM_u16_0x774aa /* 0x5 */ || bd94 == 0 || bd95 == 1 || bd72 == 1 || bd73 == 1)
            ac_clutch_relay_drive_0xffffbd68 = 0;
        bd84 = 0;
        bd86 = sat_u16(bd86 + 1);
    } else {
        if (bd84 >= ROM_u16_0x774a8 /* 0xe */)
            ac_clutch_relay_drive_0xffffbd68 = 1;
        bd84 = sat_u16(bd84 + 1);
        bd86 = 0;
    }
}

void ac_clutch_relay_drive_pj7_diag(void) {          // 0x2e840 (from task 0x2f122)
    ref_setRegister_REG_BIT_VAL(PJDR_W /* 0xfffff76c */, 0x80,
        FUN_0005c56c(ac_clutch_relay_drive_0xffffbd68) == 1);   // diag actuator override
}

void ac_clutch_relay_drive_pj7(void) {               // 0x2e800 (from start-up 0x1102a via 0x2f11c)
    ref_setRegister_REG_BIT_VAL(PJDR_W /* 0xfffff76c */, 0x80,
        ac_clutch_relay_drive_0xffffbd68 == 1);
}
```

## 4. Proof — evidence and validation

### 4.1 Memory map (mandatory)

Functions:

| Address | Label | Role |
|---------|-------|------|
| 0x00006584 | `task11_entry` | task[11] entry calling the slow batch |
| 0x000117ac | `slow_task_batch_main` | slow task batch hosting the A/C compressor control call (pool `0x11a00`) |
| 0x0002f122 | `ac_compressor_control_main` | SR-mask-0x10 A/C task: calls `0x2eb1c`, `0x2ebda`, `0x2f04c`, `0x2f0c6`, `0x2e9a4`, `0x2e89c`, `0x2e840` |
| 0x0002eb1c | `ac_wot_cut_calc` | rising-edge WOT cut flag `0xffffbd72` (60.06/45.045, counter 0x9c/0x5e) |
| 0x0002ebda | `ac_part_load_cut_calc` | coolant-keyed lookups (`0x6a934`/`0x6a948`) + load cut composite `0xffffbd73` |
| 0x0002f04c | `ac_overheat_toggle` | coolant 110.0 °C flag `0xffffbd93`; drives `0xffffbd76` once per 0x138 counts |
| 0x0002f0c6 | `ac_low_threshold_latch` | `0xffffbd6a` = 1 while `0xffffc6ac` ≤ 1.94, cleared above 2.085 |
| 0x0002e9a4 | `ac_clutch_on_gate` | sets `ac_clutch_on` `0xffffbd69` from the full gate chain |
| 0x0002e89c | `ref_calculateACClutchOn__` | hysteresis drive decision → `ac_clutch_relay_drive` `0xffffbd68` |
| 0x0002e800 | `ac_clutch_relay_drive_pj7` | PJDR bit 0x80 (PJ7) = (`0xffffbd68` == 1); from start-up `0x1102a` via `0x2f11c` |
| 0x0002e840 | `ac_clutch_relay_drive_pj7_diag` | PJDR bit 0x80 = diag-gated (`0x5c56c`) `0xffffbd68`; from task `0x2f122` |
| 0x0002f11c | `jump_to_ac_clutch_relay_drive_pj7` | 6-byte thunk to `0x2e800` (pool `0x2f160`) |
| 0x0002f868 | `get_ac_switch_status` | `0xffffbdb8` = (`0xffff9ecd` & 4) == 0 — A/C request switch, expander bit 2 |
| 0x000165d6 | `idle_ac_clutch_gate` | idle-chain consumer of `0xffffbd69` (→ `0xffffa8bc`) |

RAM:

| Address | Label | Type | Written by | Read by |
|---------|-------|------|-----------|---------|
| 0xffffbd68 | `ac_clutch_relay_drive` | u8 | `0x2e89c` | `0x2e800`, `0x2e840` → PJ7; fan `0x2f65c` |
| 0xffffbd69 | `ac_clutch_on` | u8 | `0x2e9a4` | `0x2e89c`; idle chain `0x165d6`/`0x16900`/`0x14944`; mirrors `0x14baa`/`0x16428` |
| 0xffffbd72 | `ac_wot_cut_active` | u8 | `0x2eb1c` | `0x2e89c`, `0x2e9a4` |
| 0xffffbd73 | `ac_load_cut_active` | u8 | `0x2ebda` | `0x2e89c`, `0x2e9a4` |
| 0xffffbd76 | `ac_overheat_toggle` | u8 | `0x2f04c` | `0x2e9a4` |
| 0xffffbd6a | `ac_low_threshold_latch` | u8 | `0x2f0c6` | fan high-speed decision `0x2f65c` |
| 0xffffbd84 | `ac_clutch_on_delay` | u16 | `0x2e89c` | `0x2e89c` (on when ≥ 0xe, ROM `0x774a8`) |
| 0xffffbd86 | `ac_clutch_off_delay` | u16 | `0x2e89c` | `0x2e89c` (off when ≥ 0x5, ROM `0x774aa`) |
| 0xffffbd94 | `ac_rpm_above_min` | u8 | `0x2e89c` | `0x2e89c` (600.0 rpm, ROM `0x774c0`) |
| 0xffffbd95 | `ac_rpm_above_max` | u8 | `0x2e89c` | `0x2e89c` (7800.0 rpm, ROM `0x774c4`) |

ROM tables / constants / literal pools:

| Address | Content | Used by |
|-----------|---------|---------|
| 0x06a95c | 2-D table descriptor, engine-on-time threshold (coolant axis) | `0x2e9a4` |
| 0x06a934 | 2-D table descriptor (coolant-keyed) | `0x2ebda` |
| 0x06a948 | 2-D table descriptor (coolant-keyed) | `0x2ebda` |
| 0x0774c0 | f32 600.0 (rpm min) | `0x2e89c`, `0x2e9a4` |
| 0x0774c4 | f32 7800.0 (rpm max) | `0x2e89c`, `0x2e9a4` |
| 0x0774c8 | f32 500.0 (inner 7300.0, computed 7800 − 500) | `0x2e89c`, `0x2e9a4` |
| 0x0774cc | f32 118.0 (coolant max) | `0x2e9a4` |
| 0x0774d0 | f32 2.5 (inner 115.5, computed 118 − 2.5) | `0x2e9a4` |
| 0x0774d4 | f32 60.06 (WOT threshold) | `0x2eb1c` |
| 0x0774d8 | f32 45.045 (release threshold) | `0x2eb1c` |
| 0x0774a8 | u16 0xe (on-delay) | `0x2e89c` |
| 0x0774aa | u16 0x5 (off-delay) | `0x2e89c` |
| 0x0774ac | u16 0x9c (WOT counter) | `0x2eb1c` |
| 0x0774ae | u16 0x5e (release counter) | `0x2eb1c` |
| 0x0774be | u16 0x138 (overheat toggle reload) | `0x2f04c` |
| 0x077500 | f32 110.0 (overheat threshold) | `0x2f04c` |
| 0x077504 | f32 2.5 (inner 107.5, computed 110 − 2.5) | `0x2f04c` |
| 0x077508 | f32 1.94 (latch set threshold) | `0x2f0c6` |
| 0x07750c | f32 0.145 (latch clear threshold 2.085, computed 1.94 + 0.145) | `0x2f0c6` |
| 0x2e968 | `0x2e89c` pool: rpm cell / drive cell / on-flag cell (`0xb548`/`0xbd68`/`0xbd69`) + float ptrs | `0x2e89c` |
| 0x2ea30 | `0x2e9a4` pool: injectors-off / rpm / coolant cells + float ptrs + tbl `0x6a95c` | `0x2e9a4` |
| 0x2eb58 | `0x2e9a4`/`0x2eb1c` pool: `0xbd69`/`0xbf3c`/`0xa424`/`0xc5e6`/`0xad44`/`0xffffbd72`/`0xffffbd6c` | `0x2e9a4`, `0x2eb1c` |
| 0x2f15e | `0x2f122` pool: callees `0x2eb1c`/`0x2ebda`/`0x2f04c`/`0x2f0c6`/`0x2e9a4`/`0x2e89c`/`0x2e840`, helpers `0x3920`/`0x3934` | `0x2f122` |
| 0x2f0f0 | `0x2f04c`/`0x2f0c6` pool: coolant / `0xffffc6ac` / `0xffffbd6a`/`0xffffbd93`/`0xffffbd8a`/`0xffffbd76` + float ptrs | `0x2f04c`, `0x2f0c6` |
| 0x2e882 | `0x2e800`/`0x2e840` pool: SR mask `0xe0`, cell `0xbd68`, PJDR `0xf76c`, mask `0x80`, helpers `0x2054`/`0x4bbc`/`0x2064`, gate `0x5c56c` | `0x2e800`, `0x2e840` |
| 0x2f888 | `0x2f868` pool: output `0xbdb8`, expander latch `0xffff9ecd` | `0x2f868` |
| 0x11a00 | `0x117ac` pool: callee `0x2f122` | `0x117ac` |
| 0x11300 | `0x1102a` pool: callee `0x2f11c` | `0x1102a` |

I/O registers:

| Address | Label | Role |
|---------|-------|------|
| 0xfffff76c | `PJDR_W` | port J data register; bit 0x80 = PJ7 (pkg pin 183), the A/C clutch relay drive |

### 4.2 Labeling applied

`data/labels/60E15120_N3J1E/ac_compressor_clutch_labels.json` (9 function + 9
RAM aliases, each with raw-bin evidence), mirrored as rows in
[`accepted_function_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv)
and
[`accepted_ram_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_ram_aliases.tsv),
and folded into the decompiled export (`function_index.tsv`, `symbols.tsv`,
`functions/`, `firmware_decompiled.c`, `named/firmware_named.c`) by the
annotation + integration + comment-merge passes.

### 4.3 Corrections

- PJ7 (`0x2e800`/`0x2e840`) was noted as a "fuel-pump relay candidate" in
  [`reviews/intake_solenoids/README.md`](../investigations/60E15120_N3J1E/reviews/intake_solenoids/README.md).
  The drive source `0xffffbd68` is computed by `ref_calculateACClutchOn__`
  `0x2e89c` from `ac_clutch_on` `0xffffbd69`, i.e. the bit is the **A/C clutch
  relay**, harness candidate 5AA — not the fuel pump (correction already
  folded into
  [`fuel_pump_control_report.md`](fuel_pump_control_report.md) §4.3).

### 4.4 Files

- Report: this document.
- Label record:
  [`data/labels/60E15120_N3J1E/ac_compressor_clutch_labels.json`](../../data/labels/60E15120_N3J1E/ac_compressor_clutch_labels.json)
  (generated by
  [`utilities/scripts/rx8-pcm-pipeline/review_ac_compressor_clutch_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_ac_compressor_clutch_labels.py)).
- Review evidence:
  [`docs/investigations/60E15120_N3J1E/reviews/ac_compressor_clutch/](../investigations/60E15120_N3J1E/reviews/ac_compressor_clutch/README.md)
  (raw-bin re-verification log 121/121, produced by
  [`utilities/scripts/rx8-pcm-pipeline/verify_ac_compressor_clutch_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_ac_compressor_clutch_chain.py)).
- Tests: `tests/test_ac_compressor_clutch.py` (static + dynamic PJ7 drive, gate blocks, WOT-cut edge and 1.94/2.085 latch polarity).

### 4.5 Validation

- ROM SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`
  pinned in every check; raw-bin re-verification of all cited pool words,
  instruction words, ROM thresholds and the `PJDR_W` symbol:
  [`rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/ac_compressor_clutch/rawbin_reverify_log.txt)
  — 121/121 PASS.
- Static tests: `tests/test_ac_compressor_clutch.py` — function-index
  membership, pool/float checks, `symbols.tsv` port register, TSV mirroring of
  every alias, plus a regeneration test re-running the verifier against the
  committed log.
- Dynamic (SH-2E emulator harness): `0x2e800` sets/clears PJDR bit 0x80
  following `0xffffbd68` (`test_pj7_drive_dynamic`); the gate is exercised
  condition by condition (`test_gate_dynamic`), and the two decision
  polarities are pinned by `test_wot_cut_dynamic` and
  `test_low_threshold_latch_dynamic`.
- Pipeline validators run from the repo root: `validate_export.py`,
  `validate_reports.py`, `verify_claims.py`, `verify_readability.py`,
  `verify_math_units.py`, and `python -m pytest tests/` — all green with this
  change.

### 4.6 Limits

- The purpose of the `ac_overheat_toggle` `0xffffbd76` toggle (0x2f04c: one
  drive per 0x138-count period, toggled while the overheat flag was set in the
  previous pass and forced to 1 otherwise) is not fully verified; the gate
  only requires it to be 1.
- `0xffffc6ac` is also read as "load" by the fan high-speed decision `0x2f65c`;
  the physical signal behind the 1.94/2.085 thresholds in `0x2f0c6` is not
  fully verified.
- The refrigerant pressure switches on harness terminals 4W/4Z are not traced
  to a firmware input pin in this report.
- Package-pin → connector-terminal routing (pin 183 → 5AA) is board-level,
  unresolved; the 5AA association is a candidate from the pinout document.
- The gate-internal helpers `0xffffbd88`/`0xffffbd92`/`0xffffbd96`–`0xffffbd98`
  and the cut internals `0xffffbd6c`/`0xffffbd6e`/`0xffffbd70`/`0xffffbd74`/
  `0xffffbd75`/`0xffffbd7c`/`0xffffbd80`/`0xffffbd8a`/`0xffffbd93`/
  `0xffffbd9a`–`0xffffbd9d` are described in §2 but carry no label rows of
  their own here.
- Only the reference ROM `60E15120_N3J1E` was investigated; the shared-logic
  assumption stands until a cross-ROM byte-match is run for this chain.
- The exact task-relative period of the delay counters (`0xffffbd84`/`0xffffbd86`,
  `0xffffbd6c`/`0xffffbd8a`) is not pinned down.

### 4.7 Related reports

- [`fuel_pump_control_report.md`](fuel_pump_control_report.md) — neighboring
  relay outputs on the PEDR/PJDR port banks; its §4.6 points here for PJ7
- [`cooling_fan_control_report.md`](../investigations/60E15120_N3J1E/cooling_fan_control_report.md) —
  fan high-speed decision `0x2f65c` consumes `0xffffbd68` + `0xffffbdb8`
- [`idle_control_report.md`](../investigations/60E15120_N3J1E/idle_control_report.md) —
  idle-chain consumers of `ac_clutch_on` `0xffffbd69` (`0x165d6`, `0x16900`)
- [`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md) —
  SCI0 input-expander transport behind `0xffff9ecd` (A/C switch bit)
- [`docs/architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md) —
  terminals 5AA (A/C relay), 4W/4Z (refrigerant pressure switches)
