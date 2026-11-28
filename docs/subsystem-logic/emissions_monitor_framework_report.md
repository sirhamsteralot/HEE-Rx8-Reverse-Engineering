# Emissions monitor framework — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-11-28 | Initial report | 1 |
| 2026-11-28 | Corrected the AN9 scale constant (5/1024), the checksummed-cell primitive (single 16-bit write; IMASK 0x10 sits in the reader), the EVAP set-fault call sites and the PA11 feedback location | 2 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin unless a row says otherwise; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | OBD readiness/MIL framework plus the catalyst (P0420, P2096/P2097) and EVAP (P0441–P0456, P2401–P2407) monitors and the purge-valve drive |

Everything in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly and the ROM bytes, except where a section explicitly states
otherwise.

## 1. Introduction — what this subsystem is and does

This subsystem is the PCM's **OBD-II emissions monitoring machinery**: the shared
framework that decides when each emissions monitor is allowed to run, records
per-monitor completion ("readiness"), drives the malfunction indicator (MIL)
status, and reports everything over OBD Mode 01 / UDS — plus the two monitor
families not covered by the O2-sensor and misfire reports: the **catalyst
efficiency monitor** and the **EVAP leak monitor**, together with the
**purge-valve actuator** they interact with.

Key terms in plain language:

- A **monitor** is a self-test the PCM runs while driving (e.g. "does the
  catalyst still store oxygen?"). Each monitor raises a **DTC** (diagnostic
  trouble code, e.g. P0420) when its test fails, through the shared set-fault
  path `dtc_set_fault_x0` `0x5fd38`.
- **Readiness** is the OBD Mode 01 PID 0x01 answer: for each supported monitor,
  whether it has completed since the last DTC clear. It is kept in five
  checksummed RAM cells (`0xffff8fc0`–`0xffff8fde`) and two status bytes
  (`0xffffd288`/`0xffffd289`).
- **MIL** (malfunction indicator lamp) status is the flag `0xffffd286` plus the
  MIL cell `0xffff8fd8`; it is set when any stored DTC exists
  (`ref_faultSomething0x1` `0x5a130`). The PCM itself drives no MIL lamp GPIO —
  the lamp state leaves the PCM over CAN / Mode 01 byte A bit `0x80`.
- The **catalyst monitor** compares the rear O2 sensor's oscillation amplitude
  against the front sensor's AFR-word amplitude: a dead catalyst lets the rear
  sensor swing proportionally more. Ratio ≥ threshold → **P0420**. A companion
  test watches the post-catalyst fuel trim for sustained lean/rich bias →
  **P2096/P2097**.
- The **EVAP monitor** seals the tank (purge off) and watches the fuel-tank
  pressure decay on ADC channel AN9: large/small/very-small leaks →
  **P0455/P0442/P0456**, vent/pressure-response faults → **P0446**, missing
  purge flow → **P0441**, purge-valve circuit (commanded duty vs. output
  feedback on PA11) → **P0443**, tank-pressure-sensor plausibility →
  **P2401/P2402/P2404–P2407**.

## 2. How it works, step by step

### 2.1 Hardware setup — sensors and the purge valve

```mermaid
flowchart LR
    FTP["Fuel tank pressure sensor<br/>ADC AN9 -> ADDR9H -> RAM 0xffff9ef6<br/>(wiring not in pcm_connections.tsv: inferred)"] -->|"0x4e802: >>6, x5/1024"| PRES["filtered tank pressure<br/>0xffffcfe0 (0x4f510)"]
    RO2["Rear O2 sensor (sensor 2)<br/>scaled 0xffffad20 (0x1ae40)"] --> CAT["catalyst monitor 0x43e64"]
    FO2["Front O2 -> AFR word<br/>0xffffaa6c"] --> CAT
    CAT -->|"P0420 / P2096 / P2097"| DTC["dtc_set_fault_x0 0x5fd38"]
    PRES --> EVAP["EVAP leak test 0x3957c batch<br/>(0x4fb54..0x541f0)"]
    EVAP -->|"P0441/P0442/P0446/P0455/P0456<br/>P2401-P2407"| DTC
    DTC --> MIL["MIL flag 0xffffd286 (0x5a130)<br/>readiness cells 0xffff8fc0-8fde"]
    PURGE["Purge solenoid valve<br/>harness terminal 2P (R/Y)<br/>ATU-II ch4 PWM: GR4B 0xfffff4c4<br/>-> TIO4B/PA9 pkg pin 136 (board hop)"] -->|"duty 0xffff9f3c <- 0xffffb2f0 %"| PWMI["0x25120 -> ch4 struct 0xffff9f38<br/>ISR 0x567a"]
    FB["PA11 output feedback<br/>PADR 0xfffff726 bit 0x800<br/>read by 0x3ae50/0x3ae70"] --> P443["P0443 circuit check 0x3b02c -> 0x3b1b2"]
```

The purge solenoid terminal 2P is a documented harness connection
([`pcm_connections.tsv`](../architecture/hardware/pcm_connections.tsv),
[`mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md));
the chip-pin ↔ terminal hop stays board-level unresolved. The ATU-II ch4 PWM
path (GR4B `0xfffff4c4`, TIO4B = PA9 package pin 136 per Sh7055h.pdf table 11.3)
is firmware-level. AN9 as the tank-pressure input is inferred from the
dataflow only — no wiring document covers it (see §4.6).

### 2.2 Overview — components and execution order

```mermaid
flowchart TD
    T11["task[11] entry 0x6584 -> slow_task_batch_main 0x117ac<br/>(slow batch)"] --> B1["slow_monitor_eval_batch 0x390fc<br/>SR-masked, 4 sections:<br/>catalyst 0x43e64 + post-cat trim 0x4a84e,<br/>O2 monitor, other evaluators"]
    T11 --> PUR["ref_evapRelated 0x21b8a<br/>purge actuator: 0x21d8a enable,<br/>0x21c14 target, 0x25120 PWM duty"]
    T13["task[13] entry 0x65b2 -> dtc_fault_service_batch 0x118d0"] --> B2["evap_monitor_eval_batch 0x3957c<br/>SR-masked leak test 0x4fb54..0x541f0<br/>+ fuel window 0x4e692 + evap_dtc_dispatch 0x541f0"]
    T13 --> RDY["readiness/MIL updaters:<br/>0x5a020 -> 0xffffd288, 0x5a0a2 -> 0xffffd289,<br/>ref_faultSomething0x1 0x5a130 -> 0xffffd286,<br/>dtc_distance_mil_accumulator 0x5a188"]
    T8["task[8] entry 0x648e -> 0x114d0 -> evap_pressure_frontend_batch 0x38e12"] --> B3["tank-pressure front-end<br/>0x4e802, 0x4f444, 0x4f510, 0x4f59a,<br/>PA11 sense 0x3ae50/0x3ae70 + purge circuit 0x3b1b2 (P0443)"]
    B1 --> SET["dtc_set_fault_x0 0x5fd38 -> 0x5fe20<br/>id -> slot (0x7df42) -> code (0x7e560)<br/>mode 1 active / 2 heal / 4 confirm"]
    B2 --> SET
    B3 --> SET
    SET --> REP["OBD reporting:<br/>Mode 01 0x6581c -> PID dispatch 0x54d90<br/>PID 0x01 -> 0x54dd2 -> 0x55278/0x552a0/0x552a6/0x552ac<br/>Mode 04 clear 0x660d0 / UDS 0x14 0x558ac -> dtc_clear_begin 0x55992"]
    RDY --> REP
```

### 2.3 The shared DTC and readiness framework

All monitors report through one path. `dtc_set_fault_x0` (`0x5fd38`) maps the
internal DTC id to a slot via the u16 table `0x7df42` and the slot to the OBD
code via `0x7e560`, then `0x5fe20` checks the global eval-enable `0xffffd688`
(UDS 0x85, `dtc_set_eval_enable` `0x5fd4a`) and the inhibit `0xffffd1c5` before
`0x60062` applies the mode (1 = active/pending, 2 = heal, 4 = confirm — per
[`dtc_control_report.md`](../investigations/60E15120_N3J1E/dtc_control_report.md)).

Readiness is a set of **checksummed cells**: each is a 2-byte RAM pair
`{value, ~value}` stored by one 16-bit write in
`ref_updateMemoryAtAddress_8bit_ADDR_VAL` (`0x3dc70`) and read by
`ref_readValue_8bit_ADDRESS_VAL` (`0x3db54`), which masks interrupts
(IMASK 0x10 through `0x3920`) while it validates the pair, restores SR through
`0x3934`, and on a checksum mismatch calls `checksum_cell_change_dispatch`
(`0x3de68`), which sets the error flag `0xffffc63c`. Five cells carry the
per-monitor completion bits: `0xffff8fc4` (bit0), `0xffff8fd0` (bit2),
`0xffff8fc0` (bit3), `0xffff8fc8` (bit5), `0xffff8fde` (bit6); `0xffff8fd8` is
the MIL cell. Mode 01 PID 0x01 (`0x54dd2`, reached via the PID jump table at
`0x5ea08`) assembles the 4-byte answer: byte A = MIL bit `0x80` |
stored-DTC count (`0x55278`, count from `0x5fa74` clamped to `0x7f`), byte B =
`0xffffd288` (`0x552a0`), byte C = `0xffffd289` (`0x552a6`), byte D = the
"not complete" bits from the five cells ANDed with byte C (`0x552ac`). Bytes
B/C are recomputed every `dtc_fault_service_batch` from the monitor-support
status `0xffffcd0c` by `readiness_supported_byte_update` (`0x5a020`: 7/6/0) and
`readiness_mask_byte_update` (`0x5a0a2`: 0x6d/0x69/0x68/0). MIL is
`ref_faultSomething0x1` (`0x5a130`): stored-DTC count ≠ 0 and `0xffffd1c5` ≠ 1.

Clearing DTCs (Mode 04 `0x660d0` or UDS 0x14 `0x558ac`) runs
`dtc_clear_begin` (`0x55992`): sets `0xffffd1c5 = 1`, arms a 0x17 countdown
(`0xffffd1c4`), and zeroes the DTC state arrays via `0x5fd84`
(`0xffffd3c2`/`0xffffd458`/`0xffffd4e4`/`0xffffd570`/`0xffffd5fc`). While
`0xffffd1c5` == 1 the readiness accessors write 0 to the cells (monitors "not
complete"), the MIL cell reads 0, and `0x5a130` clears `0xffffd286` — so after
a clear, PID 01 reports MIL off and all monitors incomplete until they have
run again.

### 2.4 Catalyst efficiency monitor (P0420) and post-catalyst trim (P2096/P2097)

Runs in section 3 of `slow_monitor_eval_batch` `0x390fc` (task[11]).

1. **Enable** — `catalyst_monitor_enable_calc` `0x43c08` (fed by
   `catalyst_monitor_latch_calc` `0x43b2c` and `catalyst_temp_steady_calc`
   `0x43ba6`): all of P0420 not already stored, closed-loop active
   (`0xffffb07d`), coolant ≥ 70.0 °C (`0x7bc90`), catalyst temperature model
   `0xffffc648` in [400, 1200) °C (`0x7bc94`/`0x7bc98`), lambda error < 0.0996
   (`0x7bc9c`) sustained for 31 counts (`0x7bc80`), vehicle moving, a 9×9
   load×rpm window table `0x6b984` ≥ 128, steady state (|Δrpm| < 50, |Δload| <
   0.05, trim |`0xffffad50`| < 0.42), the O2 response monitor's all-OK flag
   `0xffffc702`, test not yet done (`0xffffcacc` == 0), `0xffffd1c5` == 0.
   After 38 further counts (`0x7bc84`) the monitor arms: `0xffffcac9` = 1.
2. **Measurement** — `catalyst_efficiency_evaluate` `0x43e64` filters the
   front AFR word `0xffffaa6c` → `0xffffcad4` and the rear O2 voltage
   `0xffffad20` → `0xffffcae0` (k = 0.25, `0x7bcb0`), accumulates front/rear
   swing amplitudes every 2nd run (caps 0.4/1.0 per sample, limits 1000/2500),
   and every 938 counts (`0x7bc8c`) computes the time-weighted ratio
   `0xffffcac4` = Σ(rear swing)/(24.0 × front swing) — the 24.0 comes from 3D
   table `0x6b998` (all cells 24.0 in this calibration) — and latches
   `0xffffcacc` = 1.
3. **Decision** — threshold from 2D table `0x6b978` indexed by the O2 monitor's
   ratio index `0xffffc6ec` (all cells 1.0 here). Ratio ≥ threshold →
   `dtc_set_fault_x0(0x2c, 1)` at `0x4434a`; ratio < threshold →
   `(0x2c, 2)` (heal) at `0x4439c`. Id `0x2c` → slot `0x2b` → code `0x0420`
   = **P0420**.
4. **Post-catalyst trim** — section 1 of `0x390fc`: enable `0x4a1fa`
   (no stored P2096/P2097, coolant [70,120) °C, IAT < 110 °C, warm-up ≥ 126
   counts, not cranking), filter `0x4a356` of the post-cat trim
   `0xffffb074` → `0xffffcd78` (k = 0.03), lean/rich latches `0x4a3fc`/`0x4a5aa`
   (±0.034, `0x7ca60`/`0x7ca64`, 469/312 counts), time-indexed thresholds
   `0x4a770` (tables `0x6bac8`/`0x6bad4`), then `post_cat_trim_dtc_set`
   `0x4a84e` raises **P2096** (id `0x59`, lean, delay slots `0x4a864`/`0x4a8b4`)
   or **P2097** (id `0x5a`, rich, `0x4a8c6`/`0x4a8dc`).

### 2.5 EVAP leak monitor (P0441–P0456, P2401–P2407)

Runs in `evap_monitor_eval_batch` `0x3957c`, inside `dtc_fault_service_batch`
`0x118d0` (task[13]), with the pressure front-end in `evap_pressure_frontend_batch`
`0x38e12` (task[8] → `0x114d0`).

1. **Pressure input** — ADC AN9 raw `0xffff9ef6` (sweep `0x6884` →
   ADDR9H copy) scaled by `ftp_adc_to_volts` `0x4e802` (>>6, ×5/1024 = f32
   `0x3ba00000` at pool `0x4e894`),
   battery-compensated and integrated by `0x4f444` (table `0x6b3f0`), filtered
   to `0xffffcfe0` by `ftp_pressure_filter` `0x4f510`; `ftp_pressure_latch_min`
   `0x4f59a` latches `0xffffcfe4` and keeps the running minimum `0xffffcfe8`
   while the tank is sealed.
2. **Fuel-level window** — `fuel_level_window_flags` `0x4e692` (called from
   `0x3957c`, not from the front-end batch): the test only runs with fuel level
   between 15 % and 85 % (cell `0xffff867c`).
3. **Test sequencing** — `evap_test_start` `0x4fb54` sets `0xffffd040`
   (test running) when the enable conditions hold and resets the per-test
   state on the 0→1 edge; `evap_pressure_band_timestamps` `0x50c8c` records
   when the pressure crosses bands (cfe4−0.00035 / −0.0007);
   `evap_decay_rate_calc` `0x50d98` computes decay rates into `0xffff86a8`/
   `0xffff86b0`; `evap_pressure_drop_calc` `0x50018` stores the total drop
   `0xffff8684` once the duration from table `0x6b4b0` (indexed by fuel level)
   has elapsed; `evap_purge_threshold_calc` `0x50b58` prepares the purge-phase
   thresholds (tables `0x6b4e4`/`0x6b4f8`/`0x6b50c`).
4. **Per-code decisions** — `evap_p0456_evaluate` `0x5104a` (0.02″ leak, tables
   `0x6b5c0`/`0x6b4d0`/`0x6b520`/`0x6b52c`), `evap_p0455_evaluate` `0x50250`
   (large leak), `evap_p0442_evaluate` `0x504e0` (small leak),
   `evap_p0446_vent_evaluate` `0x522bc` + `evap_p0446_vent_check` `0x5243a`
   (pressure response vs 0.0019/0.002), `evap_p0441_pending` `0x518c4` +
   `evap_p0441_confirmed` `0x517ce` (purge flow not seen: |λ/flow deviation| <
   10.0098), `evap_ftp_plausibility` `0x52476` (sensor stuck < 0.001 / >
   0.03207 → P2401/P2402). Each writes pending/confirmed shadow bytes
   (E2RAM cells `0xffff86a0`–`0xffff86e0`) and RAM flag pairs
   (`0xffffd042`/`0xffffd043` P0455, `0xffffd045`/`0xffffd046` P0442,
   `0xffffd115`/`0xffffd116` P0446, `0xffffd0a9`/`0xffffd0aa` P0456,
   `0xffffd0f4`/`0xffffd0f5` P0441).
5. **Dispatch** — `evap_dtc_dispatch` `0x541f0` reads the flag pairs and calls
   `dtc_set_fault_x0(id, 1|2)`, mode in r5 and the id in the jsr delay slot:
   `0x2d` at `0x5421a`/`0x5422c`, `0x2e` at `0x54242`/`0x54254`, `0x30` at
   `0x5426a`/`0x5427c`, `0x31` at `0x54292`/`0x542a4`, `0x32` at
   `0x542ba`/`0x542cc`, and the P2404/P2405–P2407 ids `0x77`–`0x7a` immediately
   after. The evaluators themselves only *query* the DTC state through
   `ref_getFaultStatus__` `0x66a00`, id in the delay slot (`0x2d` at
   `0x51814`/`0x51968`, `0x2e` at `0x50536`/`0x5057a`, `0x30` at `0x52460`,
   `0x31` at `0x502bc`/`0x502e8`, `0x32` at `0x51270`/`0x5129a`).

### 2.6 Purge-valve actuator and P0443 circuit monitor

The purge valve is driven from the slow batch `0x117ac` → `ref_evapRelated`
`0x21b8a`: `candidate_purge_enable_calc` `0x21d8a` sets the enable `0xffffb2f6` from
the warm-up flag `0xffffb318` (set by `0x21cde`: coolant ≥ 65.0 °C, f32 `0x42820000`
at pool `0x21d3c`, plus the engine-on-time timer `0xffffb32c`), closed loop
`0xffffae1f`, no EVAP test running (`0xffffd040`/`0xffffd0a8`), no
rpm ≥ 4500 with load < 10 inhibit; `candidate_purge_flow_target_calc` `0x21c14` computes the target from 3D table
`0x6a1fc` (plus MRP `0x6a1b0` / load×rpm `0x6a1e0` flow model); the commanded
duty lands in `0xffffb2f0` % (also Mode 22 PID 0x002e), and
`purge_pwm_duty_write` `0x25120` converts it to the ch4 PWM duty
`0xffff9f3c` = clamp(b2f0,0,100)/100×65536 × period — serviced by
`atu_ch4_pwm_isr` `0x567a`, which writes compare GR4B `0xfffff4c4` (TIO4B/PA9,
harness terminal 2P). The **P0443** circuit monitor (task[8], `0x38e12`) compares
the commanded duty against the PA11 output feedback: `0x3ae50`/`0x3ae70` read
PADR `0xfffff726` bit 0x800 (word pool `0x3af5e`/`0x3af60`) into
`0xffffd18c`/`0xffffd18d` and `0xffffc583`, `0x3aeae`/`0x3af10` advance the
disagreement counters `0xffffc57c`–`0xffffc580`, `purge_feedback_debounce`
`0x3b02c` turns counters > 250 (bytes `0x7abe0`/`0x7abe1`) into flags
`0xffffc584`–`0xffffc589`, and `purge_circuit_dtc_set` `0x3b1b2` raises
**P0443** (id `0x2f`, set-fault delay slots `0x3b1c4`/`0x3b1d8` after the
`ref_getFaultStatus__` queries in `0x3b160`/`0x3b198`).

### 2.7 Readiness completion for these monitors

The EVAP monitor publishes its completion to cell `0xffff8fc4` via `0x537d4`
(1 when `0xffffd194`/`0xffffcaca` set, else 0 while `0xffffd1c5`); `0x53b34`
writes cell `0xffff8fd0` (1 while any of P0420/P0441/P0446 is active) and
publishes the P0442/P0441 confirm flags to `0xffff8fd2`/`0xffff8fd4`. The
catalyst test-done latch is `0xffffcacc`. PID 01 byte D inverts the cells
(bit set = not complete) and masks with byte C (§2.3).

## 3. Technical pseudocode

```c
// DTC set path (all monitors)
dtc_set_fault_x0(id, mode):                 // 0x5fd38 -> 0x5fe20
    slot = u16[0x7df42 + 2*id];  code = u16[0x7e560 + 2*slot];
    if (dtc_eval_enable_ffffd688 != 1 || DAT_ffffd1c5 == 1) return;
    dtc_set_fault_core(id, slot, code, mode);   // 0x60062: 1 active, 2 heal, 4 confirm

// readiness / MIL, every dtc_fault_service_batch 0x118d0 (task[13] 0x65b2)
readiness_supported_byte_update();           // 0x5a020: 0xffffd288 = f(0xffffcd0c)
readiness_mask_byte_update();                // 0x5a0a2: 0xffffd289 = f(0xffffcd0c)
ref_faultSomething0x1();                     // 0x5a130: 0xffffd286 = (count!=0 && d1c5!=1)
dtc_distance_mil_accumulator();              // 0x5a188: distance-while-MIL-on 0xffff90f4

// Mode 01 PID 0x01 (0x54dd2 via jump table 0x5ea08, dispatcher 0x54d90)
byteA = stored_dtc_count() | (read_cell(0xffff8fd8)==1 ? 0x80 : 0);  // 0x55278
byteB = RAM[0xffffd288];  byteC = RAM[0xffffd289];                   // 0x552a0/0x552a6
byteD = (cell(0xffff8fc4)==0 ? 0x01:0) | (cell(0xffff8fd0)==0 ? 0x04:0) |
        (cell(0xffff8fc0)==0 ? 0x08:0) | (cell(0xffff8fc8)==0 ? 0x20:0) |
        (cell(0xffff8fde)==0 ? 0x40:0);  byteD &= byteC;              // 0x552ac

// checksummed cell primitive
write_cell(p, v):  u16[p] = (v << 8) | (~v & 0xff);                 // 0x3dc70, one store
read_cell(p, dflt): mask 0x10; r = (p[0]==~p[1]) ? p[0] : (0x3de68(), dflt); restore;  // 0x3db54

// clear (Mode 04 0x660d0 / UDS 0x14 0x558ac)
dtc_clear_begin(svc):                        // 0x55992
    DAT_ffffd1c5 = 1;  DAT_ffffd1c4 = 0x17;  byte@0xffffd1c9 = svc;
    zero DTC arrays via 0x5fd84;             // readiness cells -> 0, MIL -> 0

// catalyst monitor (slow_monitor_eval_batch 0x390fc section 3, task[11])
if (catalyst_monitor_enable_calc()) 0xffffcac9 = 1;                  // 0x43c08
if (0xffffcac9) {                                 // 0x43e64
    cad4 = filter(0xffffaa6c, 0.25);  cae0 = filter(0xffffad20, 0.25);
    every 2nd run: cad8 += min(|cad4-cb48|, 0.4);  cae8 += min(|cae0-cb4c|, 1.0);
    at cb1c >= 938:  cac4 = sum(caf0[i]*32*cb20[i]) / (32*cb1c);  0xffffcacc = 1;
    cb50 = lookup_2d(0xffffc6ec, tbl 0x6b978);
    if (cac4 >= cb50) dtc_set_fault_x0(0x2c, 1); else dtc_set_fault_x0(0x2c, 2);  // P0420
}

// EVAP leak test (evap_monitor_eval_batch 0x3957c, task[13]; front-end 0x38e12, task[8])
cfa0 = (RAM[0xffff9ef6] >> 6) * 0.0048828125;     // 0x4e802, f32 0x3ba00000 = 5/1024
cfe0 = filter(cfdc, 0.03125/0.07422);            // 0x4f510
if (0xffffd040 && elapsed >= lookup_2d(0xffff867c, tbl 0x6b4b0))
    RAM[0xffff8684] = cfe0 - cfe8;                // 0x50018 total drop
// per-code: 0x5104a P0456, 0x50250 P0455, 0x504e0 P0442, 0x522bc/0x5243a P0446,
//           0x518c4/0x517ce P0441, 0x52476 P2401/P2402  -> flag pairs -> 0x541f0
//           -> dtc_set_fault_x0(0x2d|0x2e|0x30|0x31|0x32, 1|2)

// purge actuator (ref_evapRelated 0x21b8a, task[11])
if (candidate_purge_enable_calc()) {              // 0x21d8a -> 0xffffb2f6
    b31c = lookup_3d(MRP, 0xffffb1dc, tbl 0x6a1fc);   // 0x21c14 candidate_purge_flow_target_calc
    0xffffb2f0 = duty_percent(b31c);             // 0x21ccc -> 0x5c0f0
    u16[0xffff9f3c] = sat16(clamp(0xffffb2f0,0,100)/100*65536.0 * u16[0xffff9f38]);  // 0x25120
}                                                 // ISR 0x567a -> GR4B 0xfffff4c4
```

## 4. Proof — evidence and validation

### 4.1 Memory map (mandatory)

#### Functions (ROM addresses)

| Address | Name | Role |
|---------|------|------|
| 0x00006584 | `task11_entry` | slow task entry; jsr pool `0x66b8` = `0x117ac` |
| 0x000065b2 | `task13_temp_sensor_dtc_entry` | task[13] entry; jsr pool `0x66d8` = `0x118d0` |
| 0x0000648e | `task8_entry` | task table `0x4990` rec[8]; calls `0x114d0` |
| 0x000117ac | `slow_task_batch_main` | slow batch: hosts `0x390fc` (pool `0x119f0`) and `ref_evapRelated` `0x21b8a` |
| 0x000118d0 | `dtc_fault_service_batch` | 26-call batch: `0x3957c`, `0x5a020`, `0x5a0a2`, `0x5a130`, `0x5a188`, … |
| 0x000114d0 | `task8_sub_batch` | calls `0x38e12` |
| 0x000390fc | `slow_monitor_eval_batch` | SR-masked 4-section monitor batch; catalyst + post-cat trim + O2 |
| 0x00043e64 | `catalyst_efficiency_evaluate` | P0420 evaluate; jsr `0x5fd38` at `0x4434a`/`0x4439c` (id `0x2c`) |
| 0x00043c08 | `catalyst_monitor_enable_calc` | enable/arm calc; writes `0xffffcac9` |
| 0x00043b2c | `catalyst_monitor_latch_calc` | latch/dwell helper |
| 0x00043ba6 | `catalyst_temp_steady_calc` | cat-temp + Δrpm/Δload |
| 0x0004a84e | `post_cat_trim_dtc_set` | P2096/P2097 setter (ids `0x59`/`0x5a`) |
| 0x0004a1fa | `post_cat_trim_enable_calc` | trim monitor enable `0xffffcd9c` |
| 0x0004a356 | `post_cat_trim_filter` | filter `0xffffb074` → `0xffffcd78` |
| 0x0004a3fc | `post_cat_trim_lean_latch` | lean latch |
| 0x0004a5aa | `post_cat_trim_rich_latch` | rich latch |
| 0x0004a770 | `post_cat_trim_threshold_calc` | thresholds `0x6bac8`/`0x6bad4` |
| 0x0004a7fa | `post_cat_trim_fault_aggregate` | fault aggregate |
| 0x0003957c | `evap_monitor_eval_batch` | SR-masked EVAP leak-test batch |
| 0x000541f0 | `evap_dtc_dispatch` | EVAP DTC dispatcher (ids `0x2d`–`0x32`) |
| 0x0004fb54 | `evap_test_start` | `0xffffd040` test-running flag |
| 0x00050c8c | `evap_pressure_band_timestamps` | pressure-band crossing times |
| 0x00050d98 | `evap_decay_rate_calc` | decay rates → `0xffff86a8`/`0xffff86b0` |
| 0x00050018 | `evap_pressure_drop_calc` | total drop → `0xffff8684` |
| 0x00050b58 | `evap_purge_threshold_calc` | purge-phase thresholds |
| 0x0005104a | `evap_p0456_evaluate` | P0456 decision |
| 0x00050250 | `evap_p0455_evaluate` | P0455 decision |
| 0x000504e0 | `evap_p0442_evaluate` | P0442 decision |
| 0x000522bc | `evap_p0446_vent_evaluate` | P0446 decision |
| 0x0005243a | `evap_p0446_vent_check` | P0446 second check |
| 0x000518c4 | `evap_p0441_pending` | P0441 pending |
| 0x000517ce | `evap_p0441_confirmed` | P0441 confirmed |
| 0x00052476 | `evap_ftp_plausibility` | FTP sensor plausibility (P2401/P2402) |
| 0x00038e12 | `evap_pressure_frontend_batch` | SR-masked batch: `0x4e802`, `0x4f444`, `0x4f510`, `0x4f59a`, `0x4e7aa`, `0x4e828`, `0x3ae50`/`0x3ae70`, `0x3b1b2` |
| 0x0003ae50 | `FUN_0003ae50` | PA11 sense: PADR `0xfffff726` bit 0x800 → `0xffffd18c` |
| 0x0003ae70 | `FUN_0003ae70` | PA11 sense + commanded-duty disagreement → `0xffffc583` |
| 0x0003aeae | `FUN_0003aeae` | disagreement debounce counters `0xffffc57c`–`0xffffc580` |
| 0x0003af10 | `FUN_0003af10` | disagreement debounce counters (second stage) |
| 0x0004e802 | `ftp_adc_to_volts` | AN9 raw `0xffff9ef6` → volts |
| 0x0004f444 | `ftp_battery_comp_integrator` | battery-comp integration (tbl `0x6b3f0`) |
| 0x0004f510 | `ftp_pressure_filter` | filtered pressure `0xffffcfe0` |
| 0x0004f59a | `ftp_pressure_latch_min` | latch `0xffffcfe4` / min `0xffffcfe8` |
| 0x0004e692 | `fuel_level_window_flags` | 15–85 % window `0xffffcf94`/`0xffffcf95` |
| 0x0003b1b2 | `purge_circuit_dtc_set` | P0443 setter (id `0x2f`) |
| 0x0003b02c | `purge_feedback_debounce` | debounce counters > 250 → flags `0xffffc584`–`0xffffc589` |
| 0x00021b8a | `ref_evapRelated` | purge actuator batch |
| 0x00021d8a | `candidate_purge_enable_calc` | enable `0xffffb2f6` |
| 0x00021c14 | `candidate_purge_flow_target_calc` | target `0xffffb31c` (tbl `0x6a1fc`) |
| 0x00025120 | `purge_pwm_duty_write` | duty → `0xffff9f3c` |
| 0x0000567a | `atu_ch4_pwm_isr` | ch4 PWM ISR → GR4B `0xfffff4c4` |
| 0x00054d90 | `FUN_00054d90` | Mode 01 PID jump dispatcher (table `0x5ea08`; kept address-only: its thunk `0x54d24` derives from the FUN_ stem) |
| 0x00055278 | `pid01_byte0_mil_dtc_count` | PID 01 byte A |
| 0x000552a0 | `pid01_byte1_readiness_supported` | PID 01 byte B |
| 0x000552a6 | `pid01_byte2_readiness_mask` | PID 01 byte C |
| 0x000552ac | `pid01_byte3_readiness_incomplete` | PID 01 byte D |
| 0x0005a020 | `readiness_supported_byte_update` | writes `0xffffd288` |
| 0x0005a0a2 | `readiness_mask_byte_update` | writes `0xffffd289` |
| 0x00055992 | `dtc_clear_begin` | clear prologue (`0xffffd1c5` = 1) |
| 0x0003de68 | `checksum_cell_change_dispatch` | sets `0xffffc63c` on bad checksum |
| 0x0003db54 | `ref_readValue_8bit_ADDRESS_VAL` | atomic checksummed cell read |
| 0x0003dc70 | `ref_updateMemoryAtAddress_8bit_ADDR_VAL` | atomic checksummed cell write |
| 0x0005fd38 | `dtc_set_fault_x0` | set-fault thunk → `0x5fe20` |
| 0x0005a130 | `ref_faultSomething0x1` | MIL flag `0xffffd286` |
| 0x00066a00 | `ref_getFaultStatus__` | DTC status query: id → mask table `0x7e934` & `0xffffd930` |
| 0x0005a188 | `dtc_distance_mil_accumulator` | distance-while-MIL-on `0xffff90f4` |
| 0x00006581c | `obd_mode01_current_data` | Mode 01 handler |
| 0x000660d0 | `obd_mode04_clear_dtc` | Mode 04 handler |
| 0x000558ac | `uds_service_14_clear_diagnostic_information` | UDS 0x14 handler |

#### RAM (0xffff…)

| Address | Name | Role |
|---------|------|------|
| 0xffffd288 | `readiness_supported_byte_ffffd288` | PID 01 byte B (written by `0x5a020`) |
| 0xffffd289 | `readiness_mask_byte_ffffd289` | PID 01 byte C (written by `0x5a0a2`) |
| 0xffffd286 | `mil_lamp_flag_ffffd286` | MIL flag (written by `0x5a130`) |
| 0xffff8fd8 | `mil_status_cell_ffff8fd8` | MIL checksummed cell |
| 0xffff8fc4 | `readiness_cell_d_bit0_ffff8fc4` | readiness cell, PID 01 byte D bit0 |
| 0xffff8fd0 | `readiness_cell_d_bit2_ffff8fd0` | byte D bit2 |
| 0xffff8fc0 | `readiness_cell_d_bit3_ffff8fc0` | byte D bit3 |
| 0xffff8fc8 | `readiness_cell_d_bit5_ffff8fc8` | byte D bit5 |
| 0xffff8fde | `readiness_cell_d_bit6_ffff8fde` | byte D bit6 |
| 0xffffcd0c | `monitor_support_status_ffffcd0c` | support status → bytes B/C |
| 0xffffc63c | `checksum_error_flag_ffffc63c` | bad-cell flag (`0x3de68`) |
| 0xffffcacc | `catalyst_test_done_latch_ffffcacc` | catalyst test done |
| 0xffffcac9 | `catalyst_monitor_active_ffffcac9` | catalyst monitor armed |
| 0xffff9ef6 | `adc_an9_raw_ffff9ef6` | AN9 raw (tank pressure, inferred) |
| 0xffff867c | `fuel_level_e2ram_cell_ffff867c` | fuel level % cell (leak-test X axis) |
| 0xffffad20 | `rear_o2_voltage_scaled_ffffad20` | rear O2 scaled (catalyst input) |
| 0xffffaa6c | `diag_afr_word_a_ffffaa6c` | front AFR word (catalyst input) |
| 0xffffc6ec | `o2_ratio_threshold_index_ffffc6ec` | threshold index for `0x43e64` |
| 0xffffcd78 | `post_cat_trim_filtered_ffffcd78` | filtered post-cat trim |
| 0xffffb2f0 | `inferred_ram_b2f0_ffffb2f0_ffffb2f0` | commanded purge duty % |
| 0xffffb074 | `inferred_trim_b074_ffffb074_ffffb074` | post-cat trim input |
| 0xffff9f38 | `pwm_ch4_period_ffff9f38` | ch4 PWM period |
| 0xffff9f3c | `pwm_ch4_duty_ffff9f3c` | ch4 PWM duty (purge) |
| 0xffffd040 | `evap_test_running_ffffd040` | EVAP test running |
| 0xffffd0a9 / 0xffffd0aa | `evap_p0456_pending_ffffd0a9` / `evap_p0456_confirmed_ffffd0aa` | P0456 flags |
| 0xffffd042 / 0xffffd043 | `evap_p0455_pending_ffffd042` / `evap_p0455_confirmed_ffffd043` | P0455 flags |
| 0xffffd045 / 0xffffd046 | `evap_p0442_pending_ffffd045` / `evap_p0442_confirmed_ffffd046` | P0442 flags |
| 0xffffd115 / 0xffffd116 | `evap_p0446_pending_ffffd115` / `evap_p0446_confirmed_ffffd116` | P0446 flags |
| 0xffffd0f4 / 0xffffd0f5 | `evap_p0441_pending_ffffd0f4` / `evap_p0441_confirmed_ffffd0f5` | P0441 flags |
| 0xffffd1c5 | `DAT_ffffd1c5` | DTC-setting-disabled / clear-in-progress |
| 0xffffd688 | `dtc_eval_enable_ffffd688` | global DTC eval enable (UDS 0x85) |

#### ROM tables / pools

| Address | What |
|---------|------|
| 0x7df42 | id→slot u16 table (0x2c→0x2b … 0x5a→0x54) |
| 0x7e560 | slot→OBD code u16 table (0x2b→0x0420 P0420 … 0x54→0x2097) |
| 0x4990 | task table, 19 × 16-byte records (task[8] `0x648e`, task[11] `0x6584`, task[13] `0x65b2`) |
| 0x5ea08 | Mode 01 PID jump table, 8-byte records (PID 0x01 → `0x54dd2`) |
| 0x6b978 | 2D catalyst ratio threshold (axis `0x7bd04`, data `0x7bd18` all 1.0) |
| 0x6b998 | 3D rear/front scale (9×9, data `0x7be10` all 24.0) |
| 0x6b96c | 2D window floor (data `0x7bce8` all 0.0) |
| 0x6b984 | 3D catalyst load×rpm window (9×9, raw-u8 data `0x7bd74`, 128 in 36 mid cells) |
| 0x6a1fc / 0x6a1b0 / 0x6a1e0 | purge flow target 3D (16×15 u16) / MRP 2D / load×rpm 3D |
| 0x6b3f0 | 2D FTP battery compensation (u16) |
| 0x6b4b0 / 0x6b4d0 / 0x6b4e4 / 0x6b4f8 / 0x6b50c / 0x6b520 / 0x6b52c / 0x6b5c0 | EVAP leak-test duration and threshold tables (X = fuel level) |
| 0x6bac8 / 0x6bad4 | 2D post-cat trim thresholds vs enabled time |
| 0x7bc7e–0x7bcc8, 0x7ca42–0x7ca64, 0x25194/0x2518c | inline constants: counts 313/31/625/38/62500/156/2/938/469/312, floats 70.0/400.0/1200.0/0.0996/50.0/0.05/0.42/0.25/0.4/1000.0/1.0/2500.0/100000.0, ±0.034, 65536.0/100.0 |

### 4.2 Labeling applied

52 function aliases and 30 RAM aliases in
[`data/labels/60E15120_N3J1E/emissions_monitor_labels.json`](../../data/labels/60E15120_N3J1E/emissions_monitor_labels.json),
appended to
[`accepted_function_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv)
and
[`accepted_ram_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_ram_aliases.tsv)
by the re-runnable generator
[`review_emissions_monitor_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_emissions_monitor_labels.py),
folded back into the export via `annotate_source_review.py` →
`integrate_reviewed_names.py` → `refine_comment_merge.py` (the two pre-existing `candidate_purge_*` labels `0x21d8a`/`0x21c14`
are carried at medium confidence). Evidence strings cite the raw-bin anchors
re-checked by
[`verify_emissions_monitor_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_emissions_monitor_chain.py).

### 4.3 Corrections

- The former candidate label `candidate_evap_open_loop_condition` `0x22144` is
  **fuel open-loop**, not EVAP (already corrected in
  `data/labels/60E15120_N3J1E/integrated_names.json`); the real EVAP code is the
  `0x38e12`/`0x3957c`/`0x21b8a` chains traced here.
- `filterEvapSomething?` `0x4d0d0` is a mislabel: it sits inside
  `cruise_speed_error_filter_stage` `0x4ca7e`.
- DTC set mode semantics: monitors send mode 1 (active) on fail and mode 2
  (heal) on pass — not "2 = confirmed"; confirm is mode 4
  ([`dtc_control_report.md`](../investigations/60E15120_N3J1E/dtc_control_report.md)).
- Earlier raw-u16 matches of `0xd288`/`0xd286` at `0xfd0b`, `0x1104a`, `0x39170`
  etc. are opcode words, not pool references; the real readiness/MIL accesses
  are the pool words at `0x55392`/`0x55394`/`0x5a12a`/`0x5a12e`/`0x5a202`.

### 4.4 Files

- Report: this file.
- Label record: [`data/labels/60E15120_N3J1E/emissions_monitor_labels.json`](../../data/labels/60E15120_N3J1E/emissions_monitor_labels.json)
- Generator: [`utilities/scripts/rx8-pcm-pipeline/review_emissions_monitor_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_emissions_monitor_labels.py) (wired into [`rebuild.sh`](../../utilities/scripts/rx8-pcm-pipeline/rebuild.sh))
- Raw-bin verifier: [`utilities/scripts/rx8-pcm-pipeline/verify_emissions_monitor_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_emissions_monitor_chain.py)
- Review evidence: [`reviews/emissions_monitor_framework/`](../investigations/60E15120_N3J1E/reviews/emissions_monitor_framework/) (README, REVIEW_NOTES, validation.json, rawbin_reverify_log.txt)
- Test: [`tests/test_emissions_monitor_framework.py`](../../tests/test_emissions_monitor_framework.py)

### 4.5 Validation

- ROM SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`
  asserted unchanged by the verifier and the label generator.
- `verify_emissions_monitor_chain.py --write`: **172/172 checks pass** —
  task-table entries, id→slot→code words for all nine DTCs, every
  `mov #imm,r4` delay slot at the set-fault sites, the PID 01 table/pools,
  the cell-primitive pools, the PWM pools, all cited constants and all table
  descriptors re-read from the raw ROM
  ([`rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/emissions_monitor_framework/rawbin_reverify_log.txt)).
- `python -m pytest tests/test_emissions_monitor_framework.py` covers the label
  record, the export fold-back and the verifier regeneration.
- Pipeline validators (`validate_export.py`, `validate_reports.py`,
  `verify_claims.py`, `verify_readability.py`, `verify_math_units.py`) all pass;
  `python -m pytest tests/` gives 419 passed with the only failure being
  `tests/test_throttle_dbw.py::test_generators_idempotent_on_committed_artifacts`,
  which compares raw bytes and also fails on `main` in a CRLF-materializing
  checkout (environment line-ending artifact, unrelated to this change);
  `tests/test_emissions_monitor_framework.py` and
  `tests/test_reviewed_name_foldback.py` pass standalone and in the suite.
- Static analysis only: no emulator or bench run covers this subsystem yet.

### 4.6 Limits

- **AN9 = fuel tank pressure is inferred from dataflow only** — no wiring
  document covers AN9 or an FTP terminal (`0xffff9ef6` ← ADDR9H via `0x6884`;
  consumer `0x4e802`). The ADC path is `>>6` then ×5/1024 (f32 `0x3ba00000` at
  pool `0x4e894`), i.e. a 10-bit count scaled to 0–5; the leak-test thresholds
  (`0.00035` at `0x7d984`, `0.0019`/`0.002` at `0x7db68`/`0x7db7c`, `0.001`/
  `0.03207` at `0x7db70`/`0x7db6c`) are compared against the filtered signal in
  that same domain. The physical pressure unit of that domain is not
  established.
- The **vent valve** has no located GPIO; P0446 is diagnosed purely from the
  sealed-tank pressure response (`0x522bc`/`0x5243a`). If a separate vent
  driver exists it is elsewhere (PD7/PE0 relay pair at `0x3a116`/`0x3a13e`
  untested).
- Purge output pin: GR4B compare ⇒ TIO4B/PA9 (pkg pin 136) is the best-supported
  pin; TIOR4A writes also touch the TIO4A (PA8, pin 135) field. The
  pin ↔ terminal-2P hop is board routing, unresolved.
- Readiness cells `0xffff8fc0`/`0xffff8fc8`/`0xffff8fde` are labeled by their
  byte-D bit; the exact owning monitors of the underlying flags
  (`0xffffd190`/`0xffffc543`, `0xffffd19c`, `0xffffd1a8`) were not individually
  traced.
- P0441's flow-deviation floats (`0xffffd0e8`/`0xffffd0ec`, threshold 10.0098)
  are read as lambda/flow-derived; their exact producer cells
  (`0x51722`/`0x51734` region) were not fully traced.
- Neighboring items mapped while tracing, out of scope here: rear-O2 sanity
  monitors P2270/P2271/P0138 (`0x3f11e`), O2-response monitor
  ([o2_sensor_monitor_report.md](../investigations/60E15120_N3J1E/o2_sensor_monitor_report.md)),
  misfire monitor ([misfire_detection_report.md](misfire_detection_report.md)),
  Mode 06 test-result encoders around `0x537f4`–`0x53900`, MIL blink/distance
  bookkeeping `0x5a274`/`0x5a2f4`, the DTC slot state machinery
  ([dtc_control_report.md](../investigations/60E15120_N3J1E/dtc_control_report.md)),
  and the intake-solenoid pinout context
  ([intake_solenoids_report.md](../investigations/60E15120_N3J1E/intake_solenoids_report.md)).
- Shared-logic assumption: all addresses are reference-ROM; nothing here has
  been checked against another ROM bin yet.

### 4.7 Related reports

- [`o2_sensor_monitor_report.md`](../investigations/60E15120_N3J1E/o2_sensor_monitor_report.md) — O2 response monitor (shares `0x390fc` and feeds `0xffffc6ec`/`0xffffc702`)
- [`misfire_detection_report.md`](misfire_detection_report.md) — misfire monitor (own report, same DTC framework)
- [`dtc_control_report.md`](../investigations/60E15120_N3J1E/dtc_control_report.md) — DTC slot state, set/clear paths, mode semantics
- [`uds_mode22_dispatch_report.md`](../investigations/60E15120_N3J1E/uds_mode22_dispatch_report.md) — UDS dispatch incl. Mode 01 service table `0x5eb40`
- [`intake_solenoids_report.md`](../investigations/60E15120_N3J1E/intake_solenoids_report.md) — purge valve terminal 2P context
- [`os_scheduling_deep_dive_report.md`](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md) — task table `0x4990` and scheduler model
