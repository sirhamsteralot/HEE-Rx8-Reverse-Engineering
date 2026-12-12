# Sensor acquisition (A/D front end) — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-12-06 | Initial report | 1 |
| 2026-12-12 | A/D input census (§2.10), PCM board-temperature channel + UDS PID 0x1782 (§2.11), corrected unconsumed-channel list (§4.6) | 2 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here). List only ROMs actually investigated for this subsystem
(the reference ROM always present):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | 32-channel on-chip A/D front end: blocking 32-channel sweep, staged per-bank scan with end-of-conversion vectors, per-sensor scaling and window checks |

All content in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly
([`firmware_disassembly.asm`](../../reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm))
and the raw ROM bytes, except §4.5, which also lists the functions exercised
dynamically in the SH-2E emulator ([`utilities/scripts/emu/`](../../utilities/scripts/emu/README.md)).

## 1. Introduction — what this subsystem is and does

The PCM measures the engine's analogue quantities (air mass, pedal and throttle
position, coolant and intake-air temperature, battery voltage, manifold
pressure, exhaust-gas and knock-sensor signals, tank pressure, the position
feedback of the intake valve) with the SH7055 on-chip A/D converter. The
converter has 32 input channels, arranged in three banks of 12, 12 and 8
channels, and returns a 10-bit code per conversion.

Two acquisition paths share the same result block:

- a **full sweep** that starts all three banks at once and copies all 32 results
  into RAM, used by the sensor-poll task body;
- a **staged scan** that converts a rotating subset of each bank every pass, so
  a conversion set never blocks the rest of the control loop for the full
  32-channel time, and harvests the previous pass's results at the start of the
  next one.

Both paths latch every result as a **16-bit word** into a fixed array:
`0xffff9ee4 + 2 × channel`. The conversion is left-justified in that word, so
the array carries the full 10-bit code. Channels are referred to by their
converter input number, `AN0` … `AN31`.

Per-sensor code downstream converts a raw count into engineering units. For a
directly 5 V-referenced input the conversion is `count × 5 / 65536`, i.e. one
count is 76.3 µV; divider- and amplifier-scaled inputs multiply that base by
their own gain and offset (pedal, throttle plate, battery). Temperature inputs
are first converted to volts and then linearised through a calibration table.

Every analogue input is also checked against an upper and a lower window, and
each window has a fault code: `0` in band, `1` above the upper bound, `2` below
the lower bound. The front end itself substitutes nothing: an out-of-range
sample reaches its owning subsystem unchanged, carrying the flag and, on the
pedal path, a per-channel counter of consecutive out-of-range samples, and that
subsystem decides what to do (limp value, default substitution, diagnostic
trouble code).

## 2. How it works, step by step

### 2.1 Hardware setup

```text
engine sensors (MAF, APP1/APP2, TP1/TP2, ECT, IAT, battery, MAP/baro,
knock sensor + interface, rear O2, tank-pressure sensor, APV feedback)
        │
        ▼   board routing: sensor → PCM connector terminal → MCU package pin
            (not traced here; package-pin ↔ terminal is board-level, D2)
┌─────────────────────────────────────────────────────────────────────────┐
│ SH7055 A/D converter, result block at 0xfffff800                        │
│                                                                         │
│  bank 0  AN0..AN11    result words at 0xfffff800 + 2n                   │
│          ADCSR0 0xfffff818  ADCR0 0xfffff819                            │
│  bank 1  AN12..AN23   result words at 0xfffff820 + 2(n-12)              │
│          ADCSR1 0xfffff838  ADCR1 0xfffff839                            │
│  bank 2  AN24..AN31   result words at 0xfffff840 + 2(n-24)              │
│          ADCSR2 0xfffff858  ADCR2 0xfffff859                            │
│                                                                         │
│  ADCSRn bit 7 = ADF (conversion finished);  ADCRn bit 5 = ADST (start)  │
│  ADCRn bit 7 = external-trigger enable;     ADCSRn bit 6 = interrupt    │
│  trigger bytes 0xfffff72e and 0xfffff76e (bit 7 = request)              │
└─────────────────────────────────────────────────────────────────────────┘
        │                            │                       │
        │ vector 190 (slot 0x7ff48)  │ vector 194 (0x7ff58)  │ vector 196 (0x7ff60)
        ▼                            ▼                       ▼
  0x5ce2 → 0x6b5c               0x5cfe → 0x6b60          0x5d0a → 0x6b90
  (clear ADF, return)           (clear ADF, pair service) (clear ADF, return)
        │
        ▼  RAM result array 0xffff9ee4 + 2*AN  (words, AN0..AN31 = 0xffff9ee4..0xffff9f22)
   per-sensor scaling  →  window/rationality check  →  flags for the owning subsystem
```

The result registers are `ADDR0H/L` … `ADDR31H/L` on that banked addressing; §2.3
lists each channel's register and RAM cell.

The interrupt vector base is 0x7fc50 (`ldc` at 0xd206), so slot `0x7ff48` is
vector 190, `0x7ff58` vector 194 and `0x7ff60` vector 196. Firmware-level paths
(register writes, RAM cells, vectors) are what this report establishes; the
sensor → terminal → package-pin hop is board routing and stays unresolved
(D2, §4.6).

### 2.2 Structured overview — components and execution order

```mermaid
flowchart TD
    T17["task 17 body 0x60c8 ref_getSensorStuff__<br/>(sensor poll; pulses the external watchdog)"] --> SW["0x6884 adc_scan_sweep_all_channels<br/>path A: start all three banks, poll ADF,<br/>copy 32 words"]
    T7["task 7 entry 0x63f0 → 0x6a4c<br/>adc_scan_state_machine (every pass)"] --> HAR["harvest previous pass:<br/>0x6b94 bank0 · 0x6c4c bank1 · 0x6cdc bank2"]
    HAR --> PLAN["pass pattern (0xffff9f24):<br/>every 16th pass 12+12+8 ch,<br/>every 4th 12+8, else 4+4"]
    PLAN --> ST0["0x6d7c adc_bank0_scan_start<br/>ADCSR0 = 0x33/0x23/0x13/0x10"]
    PLAN --> ST1["0x6de2 adc_bank1_scan_start<br/>ADCSR1 same, +0x40 in ISR mode"]
    PLAN --> ST2["0x6ec4 adc_bank2_scan_start<br/>ADCSR2 = 0x2b/0x1b/0x18"]
    ST1 -.->|"ISR mode: conversion-end interrupt"| EOC["vec 194 → 0x5cfe → 0x6b60<br/>adc_bank1_eoc_pair_service"]
    EOC --> PAIR["0xb1da / 0xb0a6<br/>AN23/AN11 pair samples"]
    ARM["0x6f16 adc_external_trigger_arm<br/>ADCSR0/1 + trigger bytes, 0xffff9f27 = 1"] -.-> EOC
    SW --> RAM["result array 0xffff9ee4 + 2*AN"]
    HAR --> RAM
    KN["0xc276 knock_reference_adc_read<br/>(ISR 0x5a4c or task 5)"] --> B2["0x6fb0 adc_read_result_bank2<br/>single AN24 conversion"]
    B2 --> KV["0xffffa326 knock voltage reference"]
    RAM --> SC["per-sensor scaling<br/>MAF · pedal · plate · ECT · IAT · battery ·<br/>APV · tank pressure · O2 · pair ratio"]
    SC --> WIN["window / rationality checks<br/>flags + hold counters"]
    WIN --> OWN["owning subsystem (throttle, fueling,<br/>knock, emissions, DTC)"]
```

### 2.3 The result block and the channel map

The sweep copies 32 result words with `mov.w`, so the array stores the complete
16-bit `ADDRnH:ADDRnL` pair and the 10-bit code is left-justified in it. All
channels share one addressing rule: channel `ANn` lands at `0xffff9ee4 + 2n`,
and the harvest routines of the staged scan use the same rule for the channels
they refresh.

| Channel | Result register | RAM cell | ROM alias | Sensor path |
|---|---|---|---|---|
| AN3 | 0xfffff806 | 0xffff9eea | `maf_adc_raw_ffff9eea` | MAF |
| AN4 / AN5 | 0xfffff808 / 0xfffff80a | 0xffff9eec / 0xffff9eee | `adc_an4_pedal_raw_ffff9eec` / `adc_an5_pedal_raw_ffff9eee` | accelerator pedal APP1/APP2 |
| AN6 | 0xfffff80c | 0xffff9ef0 | `adc6_raw_apv_position_ffff9ef0` | intake-valve position feedback |
| AN9 | 0xfffff812 | 0xffff9ef6 | `adc_an9_raw_ffff9ef6` | tank-pressure sensor |
| AN10 | 0xfffff814 | 0xffff9ef8 | `knock_sensor_adc_raw_ffff9ef8` | knock sensor |
| AN14 | 0xfffff824 | 0xffff9f00 | `adc_an14_battery_raw_ffff9f00` | battery voltage |
| AN18 / AN19 | 0xfffff82c / 0xfffff82e | 0xffff9f08 / 0xffff9f0a | `adc_an18_plate_tp1_raw_ffff9f08` / `adc_an19_plate_tp2_raw_ffff9f0a` | throttle plate TP1/TP2 |
| AN21 | 0xfffff832 | 0xffff9f0e | `adc_an21_knock_reference_raw_ffff9f0e` | knock-sensor reference level |
| AN23 / AN11 | 0xfffff836 / 0xfffff816 | 0xffff9f12 / 0xffff9efa | — | correlation pair (§2.9) |
| AN28 / AN29 | 0xfffff848 / 0xfffff84a | 0xffff9f1c / 0xffff9f1e | `adc_an28_ect_raw_ffff9f1c` / `adc_an29_iat_raw_ffff9f1e` | coolant / intake-air temperature |
| AN8 | 0xfffff810 | 0xffff9ef4 | `adc_an8_raw` | generator-output voltage sense #2 (§2.10) |
| AN12 | 0xfffff820 | 0xffff9efc | `adc_an12_raw` | front wideband O2 / lambda raw (§2.10) |
| AN26 | 0xfffff844 | 0xffff9f18 | `adc_an26_raw` | barometric pressure (§2.10) |
| AN27 | 0xfffff846 | 0xffff9f1a | `adc_an27_raw` | cruise-control switch voltage (§2.10) |
| AN0–AN2, AN13, AN15–AN17, AN20, AN22, AN30, AN31 | per addressing rule | 0xffff9ee4 … 0xffff9f22 | — | no consumer traced (§2.10, §4.6) |

The staged scan writes only the channels of the group it just refreshed; a
group code `N` means "the `N` lowest channels of the bank" (`0xC` = 12,
`8` = 8, `4` = 4, `1` = 1), so cells of unrefreshed channels keep their previous
value. The full sweep refreshes all 32. Two further channels are latched into
this array but consumed by other subsystems — AN7 `0xffff9ef2` (rear O2) and
AN25 `0xffff9f16` (PCM board temperature, §2.11) — so they are listed in §4.6,
not here. The full per-channel census, incl. the terminal evidence, is §2.10.

### 2.4 Acquisition path A — the blocking full sweep

`adc_scan_sweep_all_channels` (0x6884) is called once per pass of the sensor-poll
task body `ref_getSensorStuff__` (0x60c8, task record 17). It performs, for each
bank in order:

1. clear ADST in the bank's control register (`ADCRn &= 0xdf`, aborting any run in
   progress);
2. write the scan-mode byte to `ADCSRn`: `0x33` for banks 0 and 1 (12-channel
   range), `0x2b` for bank 2 (8-channel range) — the `0x33` value is loaded once
   (`mov #0x33,r7` at 0x6890) and reused for bank 1, bank 2 loads `mov #0x2b,r7`
   at 0x68be;
3. set ADST again (`ADCRn = (ADCRn & 0x2f) | 0x20`), i.e. a software-started scan
   with external trigger and conversion-end interrupt left cleared.

It then seeds the scan-state cells — `0xffff9f27` (external trigger armed) = 0,
`0xffff9f28` (bump level) = 0xff, `0xffff9f2a` / `0xffff9f2d` / `0xffff9f30`
(group-stuck flags) = 0 — waits for ADF (bit 7) on each bank in turn, and copies
the 32 result words into `0xffff9ee4` … `0xffff9f22`. The wait is a simple poll
of `ADCSRn & 0x80` with the mask word `0x0080` (pool 0x6a06); the sweep therefore
blocks for the duration of the conversion.

### 2.5 Acquisition path B — the staged per-bank scan

Task record 7 (entry 0x63f0, `ref_interruptSetup___`) calls
`adc_scan_state_machine` (0x6a4c) every pass. One pass is:

1. **harvest** the previous pass: `adc_bank0_result_harvest` (0x6b94) copies the
   bank-0 group selected by `0xffff9f2b`, `adc_bank1_result_harvest` (0x6c4c) the
   bank-1 group selected by `0xffff9f2e`, and `adc_read_ect_iat_group` (0x6cdc)
   the bank-2 group selected by `0xffff9f31`; each clears its two flag cells
   (`0xffff9f29`/`0xffff9f2a`, `0xffff9f2c`/`0xffff9f2d`, `0xffff9f2f`/`0xffff9f30`);
2. bump the write-only counters `0xffff9ee0` / `0xffff9ee1` / `0xffff9ee2`
   according to the bump level read from `0xffff9f28` (0 = `0xffff9ee0` only,
   1 = the first two, 2 = all three);
3. increment the pass counter `0xffff9f24` and clear `0xffff9f25`;
4. select the next pass's group codes from the pass counter:

| pass counter | group codes bank0 / bank1 / bank2 | meaning |
|---|---|---|
| multiple of 16 | `0xC` / `0xC` / `8` | 12 + 12 + 8 channels — the full set, once per superframe; also increments `0xffff9f26` and, on the fourth such pass, sets `0xffff9f25` (ISR mode) |
| multiple of 4 (not 16) | `0xC` / `8` / `0` | 12 + 8 channels |
| otherwise | `4` / `4` / `0` | 4 + 4 channels |

5. start the banks whose code is non-zero: `adc_bank0_scan_start` (0x6d7c),
   `adc_bank1_scan_start` (0x6de2, called under SR mask 0x90),
   `adc_bank2_scan_start` (0x6ec4, tail-reached).

A superframe is therefore 16 passes; the 12-channel set is converted once,
the 8-channel set three more times and the 4-channel set twelve more times,
which makes the fast channels (throttle, pedal, MAF) refresh much more often
than the slow ones (temperatures).

The group-start routines translate the code into the scan-mode byte, always
bracketed by an ADST clear before and an ADST set after:

| code | channels | ADCSR0 / ADCSR1 | ADCSR1 in ISR mode (`0xffff9f25` = 1) | ADCSR2 |
|---|---|---|---|---|
| `0xC` | 12 | `0x33` | `0x73` | — (bank 2 has 8 channels) |
| `8` | 8 | `0x23` | `0x63` | `0x2b` |
| `4` | 4 | `0x13` | `0x53` | `0x1b` |
| `1` | 1 | `0x10` | `0x50` | `0x18` |

The `0x40` bit that ISR mode adds to the bank-1 byte is the conversion-end
interrupt enable for that bank: with it set, the bank-1 end-of-conversion vector
(194) services the result in interrupt context instead of waiting for the next
harvest.

### 2.6 End-of-conversion vectors and the triggered pair read

Each bank has its own vector, a shared context-save trampoline and a small body:

| Vector | IVT slot | Trampoline | Body | Action |
|---|---|---|---|---|
| 190 | 0x7ff48 = 0x2f38 | `jsr 0x3238`, `jmp 0x5ce2` | 0x5ce2 → 0x6b5c | clear ADF in ADCSR0, `rts` |
| 194 | 0x7ff58 = 0x2f50 | `jsr 0x3238`, `jmp 0x5cfe` | 0x5cfe → 0x6b60 | clear ADF in ADCSR1, then the pair service |
| 196 | 0x7ff60 = 0x2f68 | `jsr 0x3238`, `jmp 0x5d0a` | 0x5d0a → 0x6b90 | clear ADF in ADCSR2, `rts` |

0x3238 is the common interrupt context save. Bank-0 and bank-2 results are
therefore collected only by the next pass's harvest; only bank 1 runs code in
interrupt context, through `adc_bank1_eoc_pair_service` (0x6b60):

- if `0xffff9f27` (external trigger armed) is non-zero → `jsr 0xb1da`
  (re-samples the AN23/AN11 pair into `0xffffa1fc` / `0xffffa200` and sets the
  second-sample flag `0xffffa202`), then clears `0xffff9f27`;
- else, if `0xffff9f25` (ISR mode) is 1 → tail-jump to 0xb0a6 (samples ADDR23 and
  ADDR11 alternately into `0xffffa1fa` / `0xffffa1fe` and re-arms the trigger
  through 0x6f16);
- else return.

`adc_external_trigger_arm` (0x6f16) sets up a hardware-triggered conversion on
banks 0 and 1: ADCR bit 7 (external-trigger enable) is set, ADCSR0 becomes
`0x0b` (argument zero) or `0x0a` (argument non-zero), ADCSR1 follows as `0x4b`
or `0x4a`, and bit 7 of the trigger bytes 0xfffff72e and 0xfffff76e is raised.
It finishes by setting `0xffff9f27 = 1`, which routes the next bank-1
end-of-conversion through 0xb1da.

### 2.7 Single-channel bank-2 conversion

`adc_read_result_bank2` (0x6fb0) is independent of both scan paths. Under SR mask
0x90 it saves `ADCSR2` and `ADCR2`, aborts any bank-2 run, writes the
single-channel byte `0x18`, starts the conversion, polls ADF, reads the ADDR24
word, restores both registers and returns the word. Its only caller is
`knock_reference_adc_read` (0xc276), which stores the result in
`0xffffa326` — the knock interface's voltage reference measured once per knock
cycle.

### 2.8 Per-sensor scaling

Every chain starts from a raw word in the result array and applies
`count × 5 / 65536` (long constant `0x38a00000`, 7.6294 × 10⁻⁵) either directly
or multiplied by the input's divider/amplifier factor:

| Sensor | Channel / cell | Conversion | Outputs | Constants |
|---|---|---|---|---|
| MAF | AN3 `0xffff9eea` | `raw × 5/65536` → lookup of the MAF curve (32 cells) | `0xffff9f78` g/s-classified flow, status `0xffff9f7c` | scale 0x7490 = `0x38a00000`; table 0x69788; bounds 0x6c102 = `0xfae1`, 0x6c104 = `0x0ac0` |
| Accelerator pedal | AN4/AN5 `0xffff9eec`/`0xffff9eee` | APP1 `raw × 6.341 × 5/65536`; APP2 `3.488 + raw × 6.341 × 5/65536` | `0xffffa108` / `0xffffa10c` volts; faults `0xffffa110` / `0xffffa111` | gain 0x6eeb8 = `0x40cae979` (6.341), offset 0x6eec4 = `0x405f3b64` (3.488 V), scale 0x9610 |
| Throttle plate | AN18/AN19 `0xffff9f08`/`0xffff9f0a` | TP1 `raw × 25.0 × 5/65536`; TP2 `-31.25 + raw × 31.25 × 5/65536` | `0xffffa218` / `0xffffa21c` volts; faults `0xffffa220` / `0xffffa221`; out-of-band counters `0xffffa226` / `0xffffa227` | 0x6f3e4 = 25.0, 0x6f3e8 = 31.25, 0x6f3ec = 0.0, 0x6f3f0 = -31.25; windows 0x6f3dc/0x6f3e0 |
| Coolant temperature | AN28 `0xffff9f1c` | volts (`× 5/65536`, 0x18e62 → `0xffffa984`), then blend → curve (32 cells) | `0xffff9f70` °C, fault `0xffff9f74` | blend `0xffff9f76`; table 0x6977c; bounds 0x6c152 = `0xfcff`, 0x6c154 = `0x09ff` |
| Intake-air temperature | AN29 `0xffff9f1e` | volts (`× 5/65536`, 0x1be32 → `0xffffadd4`), then blend → curve (16 cells) | `0xffff9f60` °C, fault `0xffff9f64` | blend `0xffff9f66`; table 0x69824; bounds 0x6c146 = `0xf6c8`, 0x6c148 = `0x51e` |
| Battery voltage | AN14 `0xffff9f00` | blend → `raw / 65536 × 20.0` | `0xffff9f68` volts | 0x738c = 65536.0, 0x6c14c = 20.0, blend `0xffff9f6c` |
| Intake-valve position | AN6 `0xffff9ef0` | `raw × 5/65536` | `0xffffcab0` volts | 0x43a86 (`apv_position_voltage_scale`) |
| Tank pressure | AN9 `0xffff9ef6` | `raw >> 6 × 5/1024` (same value as `× 5/65536` on the 10-bit code) | `0xffffcfa0` volts, `0xffffcfa4` counts | 0x4e802, 0x4e894 = `0x3ba00000` |
| Knock reference | AN24, read by 0x6fb0 (§2.7) | raw word, no scaling | `0xffffa326` reference | 0x6fb0 |
| Generator-output voltage #2 | AN8 `0xffff9ef4` | `raw × 20/65536` (0x268dc) | `0xffffb650` / `0xffffb654` volts | scale 0x26928 = `0x39a00000` (20/65536); PID 0x16e9 on `0xffffb654` |
| Front wideband O2 / lambda | AN12 `0xffff9efc` | clamp ±0x41 vs `0xffffa1f8`, `raw × (−0.625) × 5/65536 + 1.75`, filter 0.3439, lookup | `0xffffa1e0` clamped, `0xffffa1d0` filtered, `0xffffa1cc` scaled | 0xad40 (called from 0xacfc); table `tbl_lambda_sensor_scaling_000697ec` 0x697ec; PID 0x1153 / 0x0034 |
| Barometric pressure | AN26 `0xffff9f18` | `raw × 5/65536` → volts (0x1ad3c → `0xffffad10`), kPa = V × 25.325 + 0.0182 (0xd13c) | `0xffffa3dc` kPa, fault `0xffffa3e0`, window cell `0xffffad14` | 0xd13c; data 0x6c170; PID 0x16b3 (raw `0xffffad10`) / 0x0033 |
| Cruise-control switch | AN27 `0xffff9f1a` | `raw × 5/65536` | `0xffffbc30` volts | 0x2be18 (`cruise_switch_volts_read`); switch-code chain 0x4c828; PID 0xa216 |
| PCM board temperature | AN25 `0xffff9f16` | `raw × 5/65536` | `0xffffc6ac` volts (no °C conversion; §2.11) | 0x3ebbc; scale 0x3ebd8 = `0x38a00000`; PID 0x1782 |
| AN23/AN11 pair | `0xffffa1fa`/`0xffffa1fc`, `0xffffa1fe`/`0xffffa200` | difference/200.0, then a ratio against the AN23 sample | `0xffffa1d4` filtered ratio, `0xffffa1d8` raw ratio | 0x6c10c = 200.0, 0x6c138 = 16.25, filter 0x6c108 = 0.25 |

The conversion factors are the calibration side of the subsystem; the curves
themselves (MAF scaling 0x69788, CLT sensor scaling 0x6977c, IAT sensor scaling
0x69824) are labelled calibration tables in the editor definitions.

### 2.9 Range checks, fault codes and the pedal out-of-band counter

Each chain compares the raw (or blended) count against a two-word window and
writes a code: `0` in band, `1` above the upper bound, `2` below the lower bound.

| Path | Window (raw counts) | Flag | Consumer |
|---|---|---|---|
| MAF | `0x0ac0` … `0xfae1` (below `0x0ac0` → 2, at/above `0xfae2` → 1) | `0xffff9f7c` | fueling |
| Pedal APP1/APP2 | `0x11ec` … `0xf5c3` (0.350 V … 4.804 V) | flag bytes `0xffffa110` / `0xffffa111`, word cells `0xffffa112` / `0xffffa114`, counters `0xffffa116` / `0xffffa117` (saturate at `0xff`, re-store gate 3 = pool 0x6c144) | throttle/DBW (P2258/P2259/P2260/P2270) |
| Throttle plate TP1/TP2 | windows at 0x6f3dc / 0x6f3e0, `0xffffa226`/`0xffffa227` sample counters | `0xffffa220` / `0xffffa221` | throttle/DBW |
| Coolant | `0x09ff` … `0xfcff` | `0xffff9f74` | cooling, fueling |
| Intake air | `0x051e` … `0xf6c8` | `0xffff9f64` | fueling |
| AN23/AN11 correlation | AN23 raw in `0x5c29` … `0xc28e`; ratio beyond ±0.005 = ±1.0 V of sensor difference | `0xffffa1dc` (range), `0xffffa1dd` (correlation) | DTC (P0131/P0132/P0133) |
| 5 V ratiometric sanity | `0.2 V` … `4.8 V` on the argument float | `0xffffc5d2` (below) / `0xffffc5d3` (above) | MAP/baro path (P0107/P0108) |

The generic window routine `ref_adcVoltageOutOfRangeCheck_` (0x3c55e) takes the
voltage in `fr4` and writes the two flag bytes unconditionally, so the flags
never latch on their own; the two call sites (0x3c2ac, 0x3c3c4) own the
13-sample debounce (reload byte 0x7ab64 = 13) in `0xffffc5d0` / `0xffffc5d1`, the
latches `0xffffc5d4` / `0xffffc5d5`, the in-band flag `0xffffc5d6` and the
fault-present byte `0xffffc5d7`, and report through `ref_getFaultStatus__`
(0x66a00) with slots `0xc` and `0xd`.

Two behaviours are worth naming because they are easy to misread as faults:

- **Per-sample flag and cells, persisted counter.** The pedal path keeps three
  kinds of cell apart: the flag bytes `0xffffa110`/`0xffffa111` (`0xffffa110 + ch`,
  one byte per channel), the 16-bit debounced-raw words `0xffffa112`/`0xffffa114`
  (`0xffffa112 + 2*ch`), and the out-of-band counter bytes `0xffffa116`/`0xffffa117`
  (`0xffffa116 + ch`). The flag is recomputed from the current sample on every
  call. The two words carry the current AN4/AN5 raw on every call: `0x94f0` copies
  both raws into them at entry, and the counter-gated store further down writes
  the same value, so an out-of-range sample is not held back and no cell is
  replaced by a default or limp value — the substitution (clamp, learned zero,
  limp plate) lives in the throttle subsystem. What does persist is the counter:
  it counts consecutive out-of-band samples, saturates at `0xff`, and is cleared
  by an in-band sample; the readers of the two word cells take the sample as
  measured and the counter as the persistence signal.
- **Write-only and unreachable state.** The bump counters `0xffff9ee0`…`e2` have
  no reader in the ROM, and the three group-stuck flags (`0xffff9f2a`,
  `0xffff9f2d`, `0xffff9f30`) are written 0 by every routine that touches them;
  `adc_group_stuck_check` (0x6a28) therefore always returns 0, so the internal
  record `0xDC` it feeds in 0xa3ac is unreachable in this build.

### 2.10 Converter input census — all 32 channels

Consumer search = every pc-relative pool in the disassembly resolved against the
raw ROM (32-bit `mov.l` pools hold the full `0xffff9exx`; 16-bit `mov.w` pools
hold the sign-extended low half, e.g. pool `0xc6ac` → `0xffffc6ac`; array-base
users address `0xffff9ee4 + offset`). Cell rule: `ANn` → RAM word
`0xffff9ee4 + 2n`, latched from `ADDRnH_B` (`0xfffff800 + 2n` for AN0–AN11,
`0xfffff820 + 2(n−12)` for AN12–AN23, `0xfffff840 + 2(n−24)` for AN24–AN31) by
the sweep `0x6884` and the harvests `0x6b94`/`0x6c4c`/`0x6cdc` (§2.3–§2.5).
Evidence: [`reviews/adc_input_map/channel_census.md`](../investigations/60E15120_N3J1E/reviews/adc_input_map/channel_census.md).

"Terminal" cites only the connector terminal in
[`mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md);
the package-pin ↔ connector-terminal hop is board routing and unresolved
(discrepancy D2). Emulator wiring (profiles under
[`utilities/scripts/emu/profiles/`](../../utilities/scripts/emu/profiles/)) is
emulator wiring only, never board routing.

| Ch | RAM cell | ADDRn | Consumer (firmware dataflow) | Meaning → output | UDS/CAN | Terminal evidence |
|---|---|---|---|---|---|---|
| AN0 | 0xffff9ee4 | 0xfffff800 | none (cell is the array base) | **no traced consumer** | — | none |
| AN1 | 0xffff9ee6 | 0xfffff802 | none | **no traced consumer** | — | none |
| AN2 | 0xffff9ee8 | 0xfffff804 | none | **no traced consumer** | — | none |
| AN3 | 0xffff9eea | 0xfffff806 | `maf_sensor_scaling` 0x7438, 0x19f4e | MAF volts → tbl 0x69788 → `0xffff9f78`, fault `0xffff9f7c` | PID 0x0010, 0x1177 | 5N MAF — D2 |
| AN4 / AN5 | 0xffff9eec / 0xffff9eee | 0xfffff808 / 0xfffff80a | `pedal_adc_raw_to_volts` 0x94f0, 0x18f60, 0x18fa4 | APP1/APP2 volts → `0xffffa108` / `0xffffa10c` + flags/counters | PID 0x0047/0x0049/0x004a/0x114a | 5F / 5C — D2 |
| AN6 | 0xffff9ef0 | 0xfffff80c | `apv_position_voltage_scale` 0x43a86 | APV position volts → `0xffffcab0` | PID 0x1634 | 3B — D2 (only candidate note "AN6 = pkg pin 92" exists) |
| AN7 | 0xffff9ef2 | 0xfffff80e | `ref_getRearO2Voltage` 0xd1e0 | rear HO2S volts → `0xffffa3e4` | 0x0015 family | 2Q — D2 |
| AN8 | 0xffff9ef4 | 0xfffff810 | `an8_volts_scaling` 0x268dc | `raw × 20/65536` → `0xffffb650` / `0xffffb654` V; charging/overvoltage DTC timers 0x257b4/0x2590a/0x25a3c/0x2635c | PID 0x16e9 | 2T generator output — candidate, D2 |
| AN9 | 0xffff9ef6 | 0xfffff812 | `ftp_adc_to_volts` 0x4e802 | tank pressure `raw>>6 × 5/1024` → `0xffffcfa0` / `0xffffcfa4` | none found | unresolved |
| AN10 | 0xffff9ef8 | 0xfffff814 | `knock_voltage_sample` 0xc3ce | knock signal → knock algorithm | — | 1T/1F — D2 |
| AN11 | 0xffff9efa | 0xfffff816 | cell unread; ADDR11H_B read by `an11_an23_pair_read` 0xb1da → `0xffffa200`, by 0xb0a6 → `0xffffa1fe` | O2 correlation pair with AN23 → ratio 0xaee8 → `0xffffa1d4`/`0xffffa1d8`, DTC P0131/32/33 | — | no sensor identified — open |
| AN12 | 0xffff9efc | 0xfffff820 | `an12_lambda_raw_process` 0xad40 (caller 0xacfc) | front wideband O2/lambda: clamp → `0xffffa1e0`, filter → `0xffffa1d0`, tbl 0x697ec → `0xffffa1cc`; gated by AN11/AN23 ratio | PID 0x1153, 0x0034 | 2B/2C — candidate, D2 |
| AN13 | 0xffff9efe | 0xfffff822 | none | **no traced consumer** | — | none |
| AN14 | 0xffff9f00 | 0xfffff824 | `ref_readECMVoltage__` 0x7330/0x7338; immo seed via base+0x1c | battery `raw/65536 × 20.0` → `0xffff9f68` V | PID 0x0042 | 2T / 5J / 5AC/5AF — D2 |
| AN15–AN17 | 0xffff9f02–06 | 0xfffff826–0a | none | **no traced consumer** | — | none |
| AN18 / AN19 | 0xffff9f08 / 0xffff9f0a | 0xfffff82c / 0xfffff82e | `plate_tp_range_check_and_scaling` 0xb398 (0xb3aa), 0x1b08e, 0x1b14c, 0x1b026 | TP1/TP2 volts → `0xffffa218` / `0xffffa21c` + faults/counters | PID 0x0011, 0x093c, 0x1154 | 1J / 1M — D2 |
| AN20 | 0xffff9f0c | 0xfffff830 | none | **no traced consumer** | — | none |
| AN21 | 0xffff9f0e | 0xfffff832 | `ref_knockSensorADCFault` 0xc290 | knock-reference window (0x6c17c = `0x3ef9` / 0x6c17e = `0xc831`) → DTC | — | none |
| AN22 | 0xffff9f10 | 0xfffff834 | none | **no traced consumer** | — | none |
| AN23 | 0xffff9f12 | 0xfffff836 | cell unread; ADDR23H_B read by 0xb0a6 → `0xffffa1fa`, by 0xb1da → `0xffffa1fc` | O2 correlation pair with AN11 | — | no sensor identified — open |
| AN24 | 0xffff9f14 | 0xfffff840 | cell unread; ADDR24 read by `adc_read_result_bank2` 0x6fb0 ← `knock_reference_adc_read` 0xc276 → `0xffffa326` | knock-sensor voltage reference (single-shot) | — | none |
| AN25 | 0xffff9f16 | 0xfffff842 | `pcm_board_temp_adc_to_volts` 0x3ebbc | **PCM board-temperature channel** → f32 volts `0xffffc6ac` (§2.11) | **PID 0x1782** | internal — no connector terminal |
| AN26 | 0xffff9f18 | 0xfffff844 | `an26_baro_kpa_calc` 0xd13c; `an26_volts_to_ad10` 0x1ad3c | BARO: kPa `0xffffa3dc` = V×25.325+0.0182, fault `0xffffa3e0`; volts `0xffffad10` (sole writer of the 0.2/4.8 V sanity-check input, P0107/P0108) | PID 0x16b3, 0x0033 | 5S / 4K / 4U — D2 |
| AN27 | 0xffff9f1a | 0xfffff846 | `cruise_switch_volts_read` 0x2be18 | cruise-switch volts `raw × 5/65536` → `0xffffbc30`; switch-code chain 0x4c828, fault 0x2e2cc | PID 0xa216 | 5V — D2 |
| AN28 | 0xffff9f1c | 0xfffff848 | `clt_sensor_scaling_fault` 0x7398/0x73a0; `ref_adcCoolantTemp2Volts` 0x18e62 | ECT volts → blend → tbl 0x6977c → `0xffff9f70` °C, fault `0xffff9f74`; volts `0xffffa984` | PID 0x0005, 0x114d | 2K — D2 |
| AN29 | 0xffff9f1e | 0xfffff84a | `iat_sensor_scaling_fault` 0x7290/0x7298; `ref_adcIAT2Volts` 0x1be32; immo via base+0x3a | IAT volts → blend → tbl 0x69824 → `0xffff9f60` °C, fault `0xffff9f64`; volts `0xffffadd4` | PID 0x000f | 5K — D2 |
| AN30 | 0xffff9f20 | 0xfffff84c | none | **no traced consumer** | — | none |
| AN31 | 0xffff9f22 | 0xfffff84e | none | **no traced consumer** | — | none |

Genuinely unconsumed cells: **AN0, AN1, AN2, AN13, AN15, AN16, AN17, AN20,
AN22, AN30, AN31** (11 channels). AN11/AN23/AN24 are consumed via their ADDR
registers only, so their cells have no consumer but the channels do.

### 2.11 PCM board-temperature channel (AN25) and its diagnostic exposure

ADDR25H_B `0xfffff842` → sweep `0x6884` / bank-2 harvest `0x6cdc` → cell
`0xffff9f16` → `pcm_board_temp_adc_to_volts` `0x3ebbc` (inherited `ref_` name
`ref_pcmBoardTempADCtoVolts`): 24-byte body, pool `0x3ebd8` = f32 `0x38a00000`
(5/65536) → `fr4`, pool `0x3ebdc` = `0xffff9f16`, `jsr rx8_decode_u16_affine`
`0x24c0` (pool `0x3ebe0`) → `fr0 = raw × 5/65536`, pool `0x3ebd4` = `0xc6ac`
sign-extends to `0xffffc6ac`, `fmov.s fr0,@r2` in the `rts` delay slot. The sole
writer of `0xffffc6ac`. Callers: `0x19720` in `FUN_00019640` (pool `0x198c8`,
periodic sensor batch ← `FUN_0001102a` ← `ref_mainInit__` `0x61a8`) and `0x19d7c`
in `FUN_00019d24` (pool `0x19e94`, under `dtc_fault_service_batch` `0x118d0` ←
task[13] `0x65b2`).

There is **no fault window and no °C conversion** on this channel; the readers
consume the volts directly with volt thresholds: idle-target `0x1506c`
(0x15084), alternator target `0x25c6c` (0x25c92, cold ≤ 0.0 V), A/C latch
`0x2f0c6` (≤ 1.94 / > 2.085 V hysteresis, ROM `0x77508`/`0x7750c`), fan
`0x2f65c` (0x2f664, 1.84 / 1.94 V), `0x5e7e4` (< 1.374 V, copies to
`0xffffd3a4`). The "board temperature" interpretation is inherited naming; the
firmware-proven fact is a 0–5 V channel with 1.374–2.085 V decision thresholds
(consistent with an NTC divider on the board).

**UDS exposure — PID 0x1782.** The Mode-22 dispatch table at `0x5f10c` holds a
12-byte record per PID; the record at **`0x5f3f4`** = `17 82 02 00 ff fc 00 00
00 05 70 98` → PID `0x1782`, response length 2, availability mask `0xfffc`,
handler **`0x57098`** (`diag22_pid1782_ram_c6ac_raw`). The handler reads f32
`0xffffc6ac` (pool `0x57174` = `0xc6ac`), re-encodes with step 5/65536
(pool `0x57184` = f32 `0x38a00000`) via `rx8_encode_u16_affine_saturate` `0x2490`
(pool `0x57188`), and appends big-endian (`0x57a0c`): the response is
`62 17 82 <u16 BE>` — the AN25 raw code round-tripped through the volts cell.
Emulator: AN25 `0x0000` → `62 17 82 00 00`, `0x8000` (2.5 V) → `62 17 82 80 00`,
`0xffff` → `62 17 82 ff ff`; with permission mask 0 the dispatcher answers
`7f 22 31` (NRC 0x31). Cross-ROM: the 24-byte `0x3ebbc` body plus the
`0xffff9f16` pool literal are byte-identical in all 10 stock ROMs
([`reviews/adc_input_map/rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/adc_input_map/rawbin_reverify_log.txt) §4).

## 3. Technical pseudocode

```python
# --- constants -------------------------------------------------------------------
RESULT_BASE = 0xffff9ee4        # ANn result word at RESULT_BASE + 2*n, AN0..AN31
BANK_AN = (0, 12, 24)           # bank 0/1/2 start at AN0 / AN12 / AN24
ADCSR = (0xfffff818, 0xfffff838, 0xfffff858)     # bank 0/1/2 status
ADCR  = (0xfffff819, 0xfffff839, 0xfffff859)     # bank 0/1/2 control
ADDR  = lambda n: 0xfffff800 + 2*n if n < 12 else (0xfffff820 + 2*(n-12) if n < 24
                                                   else 0xfffff840 + 2*(n-24))
ADF, ADST, TRGEN, EOCIE = 0x80, 0x20, 0x80, 0x40   # ADCSRn bit7, ADCRn bit5, ADCRn bit7, ADCSRn bit6

# --- path A: blocking full sweep, called from task record 17 (0x60c8) -------------
adc_scan_sweep_all_channels():                   # 0x6884
    for bank, scan_byte in ((0, 0x33), (1, 0x33), (2, 0x2b)):
        ADCR[bank] &= 0xdf                       # clear ADST
        ADCSR[bank] = scan_byte                  # scan mode; 0x33 reused for bank 1
        ADCR[bank] = (ADCR[bank] & 0x2f) | 0x20   # software start, no trigger, no EOC IRQ
    byte 0xffff9f27 = 0                          # external trigger not armed
    byte 0xffff9f28 = 0xff                       # bump level: no pass pattern matches
    byte 0xffff9f2a = byte 0xffff9f2d = byte 0xffff9f30 = 0   # group-stuck flags
    for bank in (0, 1, 2):
        while (ADCSR[bank] & ADF) == 0: pass      # blocking wait on the mask 0x0080
    for n in range(32):
        word[RESULT_BASE + 2*n] = word[ADDR(n)]   # mov.w: full 16-bit result

# --- path B: staged scan, called every pass from task record 7 (0x63f0) ----------
adc_scan_state_machine():                        # 0x6a4c
    adc_bank0_result_harvest()                   # 0x6b94, code 0xffff9f2b
    adc_bank1_result_harvest()                   # 0x6c4c, code 0xffff9f2e
    adc_read_ect_iat_group()                     # 0x6cdc, code 0xffff9f31 (bank 2)
    level = byte 0xffff9f28
    byte 0xffff9ee0 += 1
    if level >= 1: byte 0xffff9ee1 += 1
    if level >= 2: byte 0xffff9ee2 += 1
    byte 0xffff9f24 += 1                         # free-running pass counter
    byte 0xffff9f25 = 0                          # ISR mode is a one-pass flag
    if byte 0xffff9f24 & 0x0f == 0:
        byte 0xffff9f28, byte 0xffff9f2b = 2, 0x0C
        byte 0xffff9f2e, byte 0xffff9f31 = 0x0C, 8
        byte 0xffff9f26 += 1
        if byte 0xffff9f26 > 3: byte 0xffff9f25, byte 0xffff9f26 = 1, 0
    elif byte 0xffff9f24 & 0x03 == 0:
        byte 0xffff9f28, byte 0xffff9f2b = 1, 0x0C
        byte 0xffff9f2e, byte 0xffff9f31 = 8, 0
    else:
        byte 0xffff9f28, byte 0xffff9f2b = 0, 4
        byte 0xffff9f2e, byte 0xffff9f31 = 4, 0
    if byte 0xffff9f2b: adc_bank0_scan_start()
    if byte 0xffff9f2e:
        SR = raise_mask(0x90); byte 0xffff9f27 = 0
        adc_bank1_scan_start(); restore_sr(SR)
    if byte 0xffff9f31: return adc_bank2_scan_start()

adc_bank0_result_harvest():                      # 0x6b94 (0x6c4c / 0x6cdc identical shape)
    code = byte 0xffff9f2b
    if code == 0: return
    count = {0x0C: 12, 8: 8, 4: 4, 1: 1}[code]   # the code is a channel count, not an offset
    first = BANK_AN[bank]                        # every group starts at the bank's channel 0
    for n in range(first, first + count):
        word[RESULT_BASE + 2*n] = word[ADDR(n)]
    byte 0xffff9f29 = byte 0xffff9f2a = 0

adc_bank0_scan_start():                          # 0x6d7c; 0x6de2 bank 1; 0x6ec4 bank 2
    byte_for = {0x0C: 0x33, 8: 0x23, 4: 0x13, 1: 0x10}
    if isr_mode: byte_for = {k: v | EOCIE for k, v in byte_for.items()}   # bank 1 only
    ADCR[bank] &= 0xdf
    ADCSR[bank] = byte_for[code]
    ADCR[bank] = (ADCR[bank] & 0x2f) | 0x20

# --- end-of-conversion (vectors 190 / 194 / 196) ---------------------------------
adc_eoc_isr_bank0(): ADCSR[0] &= 0x7f; return                       # 0x5ce2 -> 0x6b5c
adc_eoc_isr_bank2(): ADCSR[2] &= 0x7f; return                       # 0x5d0a -> 0x6b90
adc_eoc_isr_bank1(): ADCSR[1] &= 0x7f; adc_bank1_eoc_pair_service()  # 0x5cfe -> 0x6b60

adc_bank1_eoc_pair_service():                    # 0x6b60
    if byte 0xffff9f27:
        0xb1da(); byte 0xffff9f27 = 0            # pair re-sample, sets 0xffffa202
    elif byte 0xffff9f25:
        0xb0a6()                                 # ADDR23/ADDR11 sample + re-arm

adc_external_trigger_arm(arg):                   # 0x6f16
    ADCR[0] = (ADCR[0] & 0xaf) | TRGEN
    ADCSR[0] = 0x0b if arg == 0 else 0x0a
    ADCR[1] = (ADCR[1] & 0xaf) | TRGEN
    ADCSR[1] = 0x4b if arg == 0 else 0x4a
    byte 0xfffff72e |= 0x80; byte 0xfffff76e |= 0x80
    byte 0xffff9f27 = 1

# --- single-channel bank-2 conversion -------------------------------------------
adc_read_result_bank2():                         # 0x6fb0, caller 0xc276 only
    SR = raise_mask(0x90)
    saved_csr, saved_cr = ADCSR[2], ADCR[2]
    ADCR[2] &= 0xdf; ADCSR[2] &= 0x7f
    ADCR[2] &= 0xdf; ADCSR[2] = 0x18             # single channel, software start
    ADCR[2] = (ADCR[2] & 0x2f) | 0x20
    while (ADCSR[2] & ADF) == 0: pass
    value = word[0xfffff840]                     # ADDR24
    ADCSR[2] = saved_csr | 0x80; ADCR[2] = saved_cr
    restore_sr(SR); return value

# --- scaling --------------------------------------------------------------------
maf_sensor_scaling():                            # 0x7438
    volts = word[0xffff9eea] * 5/65536
    0xffff9f78 = lookup2d(0x69788, volts)
    raw = word[0xffff9eea]
    0xffff9f7c = 2 if raw < 0x0ac0 else (1 if raw >= 0xfae2 else 0)

pedal_adc_raw_to_volts():                        # 0x94f0
    for ch in (0, 1):                            # word cells: 0xffffa112 + 2*ch
        word[0xffffa112 + 2*ch] = word[0xffff9eec + 2*ch]   # seed both raw cells
    for ch, offset in ((0, 0.0), (1, 3.488)):
        sample = word[0xffff9eec + 2*ch]
        in_band = 0x11ec <= sample <= 0xf5c3
        if in_band:
            byte 0xffffa116 + ch = 0             # out-of-band counter
        elif byte 0xffffa116 + ch < 0xff:
            byte 0xffffa116 + ch += 1            # saturates at 0xff
        if in_band or byte 0xffffa116 + ch >= 3:  # re-store: same word, same sample
            word[0xffffa112 + 2*ch] = sample
        raw = word[0xffffa112 + 2*ch]            # volts read the word cell back
        0xffffa108 + 4*ch = offset + raw * 6.341 * 5/65536   # float cells
        byte 0xffffa110 + ch = 2 if sample < 0x11ec else (1 if sample > 0xf5c3 else 0)

clt_sensor_scaling_fault():                      # 0x73a0 (head 0x7398)
    0xffff9f76 = blend(word[0xffff9f1c], previous, 0x100)
    volts = 0xffff9f76 * 5/65536
    0xffff9f70 = lookup2d(0x6977c, volts)
    0xffff9f74 = 2 if 0xffff9f76 < 0x09ff else (1 if 0xffff9f76 >= 0xfd00 else 0)

iat_sensor_scaling_fault():                      # 0x7298 (head 0x7290)
    0xffff9f66 = blend(word[0xffff9f1e], previous, 0x100)
    0xffff9f60 = lookup2d(0x69824, 0xffff9f66 * 5/65536)
    0xffff9f64 = 2 if 0xffff9f66 < 0x051e else (1 if 0xffff9f66 >= 0xf6c9 else 0)

ref_readECMVoltage__():                          # 0x7338 (head 0x7330)
    0xffff9f6c = blend(word[0xffff9f00], previous, 0x100)
    0xffff9f68 = 0xffff9f6c / 65536.0 * 20.0

ref_adcVoltageOutOfRangeCheck_(volts):           # 0x3c55e
    byte 0xffffc5d2 = 1 if volts < 0.2 else 0
    byte 0xffffc5d3 = 1 if volts > 4.8 else 0
```

## 4. Proof — evidence and validation

### 4.1 Memory map

**Functions (ROM addresses)**

| Address | Name | Role |
|---|---|---|
| 0x000060c8 | `ref_getSensorStuff__` | task record 17 body: sensor poll, calls the 0x6884 sweep and the scaling chain; pulses the external watchdog (0xa850) |
| 0x000063f0 | `ref_interruptSetup___` | task record 7 entry: calls 0x6a4c (staged scan) and 0xa3ac |
| 0x00006884 | `adc_scan_sweep_all_channels` | path A: software-starts all three banks (ADCSR 0x33/0x33/0x2b), polls ADF, copies 32 result words |
| 0x00006a4c | `adc_scan_state_machine` | path B: harvest, bump counters, 16-pass pattern, start the banks |
| 0x00006a28 | `adc_group_stuck_check` | returns 1 if any group-stuck flag is set (never happens in this build) |
| 0x00006b5c | `LAB_00006b5c` | bank-0 end-of-conversion body: `rts; nop` after the ADF clear |
| 0x00006b60 | `adc_bank1_eoc_pair_service` | bank-1 end-of-conversion body: 0xb1da / 0xb0a6 dispatch on 0xffff9f27, 0xffff9f25 |
| 0x00006b90 | `LAB_00006b90` | bank-2 end-of-conversion body: `rts; nop` after the ADF clear |
| 0x00006b94 | `adc_bank0_result_harvest` | copies the bank-0 group into 0xffff9ee4 + 2*AN, clears its flags |
| 0x00006c4c | `adc_bank1_result_harvest` | copies the bank-1 group (AN12..AN23 cells) |
| 0x00006cdc | `adc_read_ect_iat_group` | copies the bank-2 group (AN24..AN31, incl. ECT/IAT) |
| 0x00006d7c | `adc_bank0_scan_start` | ADCSR0 = 0x33/0x23/0x13/0x10 by group code |
| 0x00006de2 | `adc_bank1_scan_start` | ADCSR1 same values, +0x40 in ISR mode |
| 0x00006ec4 | `adc_bank2_scan_start` | ADCSR2 = 0x2b/0x1b/0x18 by group code |
| 0x00006f16 | `adc_external_trigger_arm` | ADCR bit 7 + trigger bytes + 0xffff9f27 = 1; argument selects `0x0b`/`0x0a` and `0x4b`/`0x4a` |
| 0x00006fb0 | `adc_read_result_bank2` | masked single AN24 conversion, returns the word |
| 0x00005ce2 | `adc_eoc_isr_bank0` | vector 190 body: clear ADF in ADCSR0, tail to 0x6b5c |
| 0x00005cfe | `adc_eoc_isr_bank1` | vector 194 body: clear ADF in ADCSR1, tail to 0x6b60 |
| 0x00005d0a | `adc_eoc_isr_bank2` | vector 196 body: clear ADF in ADCSR2, tail to 0x6b90 |
| 0x00003238 | `interrupt_entry_save_context` | shared ISR context save used by all three trampolines |
| 0x00007438 | `maf_sensor_scaling` | AN3 → 0xffff9f78 + status 0xffff9f7c |
| 0x000094f0 | `pedal_adc_raw_to_volts` | AN4/AN5 → 0xffffa108/0xffffa10c + faults 0xffffa110/0xffffa111 |
| 0x0000b3aa | `plate_tp_range_check_and_scaling` | AN18/AN19 → 0xffffa218/0xffffa21c + faults (head 0xb398) |
| 0x0000aee8 | `adc_pair_correlation_fault_compute` | AN23/AN11 ratio + range rationality |
| 0x0000ad2a | `jump_to_adc_pair_correlation_fault_compute` | thunk of 0xaee8 |
| 0x0000c276 | `knock_reference_adc_read` | calls 0x6fb0, stores the reference in 0xffffa326 |
| 0x000018e62 | `ref_adcCoolantTemp2Volts` | AN28 count → 0xffffa984 volts |
| 0x00001be32 | `ref_adcIAT2Volts` | AN29 count → 0xffffadd4 volts |
| 0x00007298 | `iat_sensor_scaling_fault` | IAT blend, table 0x69824, fault 0xffff9f64 (head 0x7290) |
| 0x000073a0 | `clt_sensor_scaling_fault` | coolant blend, table 0x6977c, fault 0xffff9f74 (head 0x7398) |
| 0x00007338 | `ref_readECMVoltage__` | battery blend → 0xffff9f68 = raw/65536 × 20.0 (head 0x7330) |
| 0x000043a86 | `apv_position_voltage_scale` | AN6 → 0xffffcab0 volts |
| 0x00004e802 | `ftp_adc_to_volts` | AN9 → 0xffffcfa0/0xffffcfa4 (`>>6`, × 5/1024) |
| 0x00003c55e | `ref_adcVoltageOutOfRangeCheck_` | 0.2 V / 4.8 V window on `fr4` → 0xffffc5d2/0xffffc5d3 |
| 0x000066a00 | `ref_getFaultStatus__` | fault-slot query used by the window callers (slots 0xc, 0xd) |
| 0x000268dc | `candidate_an8_volts_scaling` | AN8 `0xffff9ef4` → `0xffffb650`/`0xffffb654` (raw × 20/65536); §2.10 |
| 0x0000ad40 | `candidate_an12_lambda_raw_process` | AN12 `0xffff9efc` → clamp `0xffffa1e0` → filter `0xffffa1d0` → tbl 0x697ec `0xffffa1cc`; §2.10 |
| 0x0000d13c | `candidate_an26_baro_kpa_calc` | AN26 `0xffff9f18` → kPa `0xffffa3dc`, fault `0xffffa3e0`; §2.10 |
| 0x0001ad3c | `an26_volts_to_ad10` | AN26 `0xffff9f18` → volts `0xffffad10` (sole writer of the 0.2/4.8 V check input) |
| 0x0002be18 | `cruise_switch_volts_read` | AN27 `0xffff9f1a` → `0xffffbc30` volts; §2.10 |
| 0x0003ebbc | `pcm_board_temp_adc_to_volts` | AN25 `0xffff9f16` → f32 `0xffffc6ac` (× 5/65536); §2.11 |
| 0x0000b0a6 | `candidate_an11_an23_pair_read_alt` | ADDR23H_B/ADDR11H_B → `0xffffa1fa`/`0xffffa1fe` (pair service alternate) |
| 0x0000b1da | `candidate_an11_an23_pair_read` | ADDR11H_B/ADDR23H_B → `0xffffa200`/`0xffffa1fc` (pair service primary) |
| 0x00057098 | `diag22_pid1782_ram_c6ac_raw` | PID 0x1782 handler (record `0x5f3f4`): `62 17 82 <u16 BE>` from `0xffffc6ac`; §2.11 |

**RAM cells**

| Address | Name | Meaning |
|---|---|---|
| 0xffff9ee4 … 0xffff9f22 | `adc_result_array_base` … | 32 result words, `ANn` at `0xffff9ee4 + 2n` (§2.10 census) |
| 0xffff9ee4 | `adc_result_array_base` | array base of the 32 result words (sweep dest pool 0x6a1c) |
| 0xffff9ef4 | `adc_an8_raw` | AN8 cell → `0xffffb650`/`0xffffb654` |
| 0xffff9efc | `adc_an12_raw` | AN12 cell → lambda chain |
| 0xffff9f16 | `adc_an25_raw` | AN25 cell → `0xffffc6ac` (§2.11) |
| 0xffff9f18 | `adc_an26_raw` | AN26 cell → baro kPa / `0xffffad10` volts |
| 0xffff9f1a | `adc_an27_raw` | AN27 cell → `0xffffbc30` |
| 0xffffb650 | `an8_volts_a` | f32 volts from AN8 (second copy `0xffffb654`) |
| 0xffffa1e0 | `an12_lambda_raw_clamped` | clamped AN12 raw (chain → `0xffffa1d0`, `0xffffa1cc`) |
| 0xffffa3dc | `baro_pressure_kpa` | baro kPa from AN26 (fault `0xffffa3e0`) |
| 0xffffcfa0 | `ftp_tank_pressure_volts` | tank-pressure volts from AN9 |
| 0xffff9ee0 / e1 / e2 | — | write-only pass counters bumped per bump level; no reader in the ROM |
| 0xffff9f24 | `adc_scan_pass_counter` | free-running pass counter (low 4 bits select the pass pattern) |
| 0xffff9f25 | `adc_bank1_isr_mode` | bank-1 conversion-end interrupt enable flag for the next pass |
| 0xffff9f26 | `adc_superframe_subcount` | counts 12-channel passes; fourth one sets 0xffff9f25 |
| 0xffff9f27 | `adc_external_trigger_armed` | set by 0x6f16, cleared by 0x6a4c/0x6b60/0x6884 |
| 0xffff9f28 | `adc_bank_bump_level` | bump level of the previous pass; 0xff after a full sweep |
| 0xffff9f29 / 9f2c / 9f2f | — | base pointers of the three per-bank state triads; never read as data |
| 0xffff9f2a | `adc_group0_stuck_flag` | bank-0 group-stuck flag, written 0 only |
| 0xffff9f2b | `adc_bank0_group_code` | bank-0 group code (0xC / 8 / 4 / 0) |
| 0xffff9f2d | `adc_group1_stuck_flag` | bank-1 group-stuck flag, written 0 only |
| 0xffff9f2e | `adc_bank1_group_code` | bank-1 group code |
| 0xffff9f30 | `adc_group2_stuck_flag` | bank-2 group-stuck flag, written 0 only |
| 0xffff9f31 | `adc_bank2_group_code` | bank-2 group code (8 / 4 / 0) |
| 0xffff9eea | `maf_adc_raw_ffff9eea` | AN3 raw |
| 0xffff9eec / 9eee | `adc_an4_pedal_raw_ffff9eec` / `adc_an5_pedal_raw_ffff9eee` | AN4 / AN5 raw |
| 0xffff9ef0 | `adc6_raw_apv_position_ffff9ef0` | AN6 raw |
| 0xffff9ef6 | `adc_an9_raw_ffff9ef6` | AN9 raw |
| 0xffff9ef8 | `knock_sensor_adc_raw_ffff9ef8` | AN10 raw |
| 0xffff9f00 | `adc_an14_battery_raw_ffff9f00` | AN14 raw |
| 0xffff9f0e | `adc_an21_knock_reference_raw_ffff9f0e` | AN21 raw |
| 0xffff9f1c / 9f1e | `adc_an28_ect_raw_ffff9f1c` / `adc_an29_iat_raw_ffff9f1e` | AN28 / AN29 raw |
| 0xffff9f60 | `intake_air_temperature_ffff9f60` | IAT in °C |
| 0xffff9f64 | `iat_range_fault_ffff9f64` | IAT range code (0 / 1 / 2) |
| 0xffff9f66 | `adc_iat_blend_ffff9f66` | IAT blend word |
| 0xffff9f68 | `adc_battery_volts_ffff9f68` | battery voltage |
| 0xffff9f6c | `adc_battery_blend_ffff9f6c` | battery blend word |
| 0xffff9f70 | `coolant_temperature_ffff9f70` | coolant temperature °C |
| 0xffff9f74 | `clt_range_fault_ffff9f74` | coolant range code |
| 0xffff9f76 | `adc_clt_blend_ffff9f76` | coolant blend word |
| 0xffff9f78 / 9f7c | `maf_scaled_ffff9f78` / `maf_fault_status_ffff9f7c` | MAF flow / status |
| 0xffffa108 / a10c | — | pedal APP1 / APP2 volts |
| 0xffffa110 / a111 | — | pedal APP1 / APP2 range codes |
| 0xffffa112 / a114 | — | pedal debounced raw values |
| 0xffffa116 / a117 | — | pedal out-of-band counters (limit 3) |
| 0xffffa1d4 / a1d8 | `adc_pair_ratio_filtered` / `adc_pair_ratio_raw` | AN23/AN11 ratio |
| 0xffffa1dc / a1dd | `adc_pair_range_fault` / `adc_pair_correlation_fault` | pair codes |
| 0xffffa1e4 / a1e8 / a1ec / a1f0 | — | pair difference terms |
| 0xffffa1fa / a1fc / a1fe / a200 | `adc_an23_sample_a` / `b`, `adc_an11_sample_a` / `b` | pair samples |
| 0xffffa202 | `adc_pair_second_sample_ready` | pair-sample gate |
| 0xffffa218 / a21c | — | plate TP1 / TP2 volts |
| 0xffffa220 / a221 | — | plate TP1 / TP2 range codes |
| 0xffffa226 / a227 | — | plate out-of-band counters |
| 0xffffa326 | `knock_voltage_reference_ffffa326` | AN24 reference word from 0x6fb0 |
| 0xffffc5d0 / c5d1 | — | 0.2 V / 4.8 V debounce counters (reload 13) |
| 0xffffc5d2 / c5d3 | `adc_volts_below_window_flag_ffffc5d2` / `adc_volts_above_window_flag_ffffc5d3` | window flags written by 0x3c55e |
| 0xffffc5d4 / c5d5 | — | debounced low / high latches |
| 0xffffc5d6 / c5d7 | — | in-band flag / fault-present byte |

**ROM tables, pools and vectors**

| Address | Contents |
|---|---|
| 0x00069788 | MAF scaling curve (referent of 0x7438, 32 cells) |
| 0x0006977c | coolant sensor scaling curve (referent of 0x73a0, 32 cells) |
| 0x00069824 | intake-air sensor scaling curve (referent of 0x7298, 16 cells) |
| 0x0006a04 / 0x0006a06 / 0x0006a18 / 0x0006a1c | sweep pools: bump byte 0xff, ADF mask 0x0080, stuck-flag base 0xffff9f29, result base 0xffff9ee4 |
| 0x0006aec / 0x0006afc / 0x0006b00 | state-machine pools: 0xffff9f29, 0xffff9f25, 0xffff9f26 |
| 0x0006c16 … 0x0006c28 | bank-0 copy source words (ADDR11H … ADDR0H) |
| 0x0006d4e … 0x0006d60 | bank-1 copy source words (ADDR23H … ADDR12H) |
| 0x0006d62 … 0x0006d6c | bank-2 copy source words (ADDR31H … ADDR24H) |
| 0x0006e72 / 0x0006e74 / 0x0006e78 / 0x0006e7c | group-start pools: ADCSR0 0xf818, ADCSR1 0xf838, code base 0xffff9f29 / 0xffff9f2c |
| 0x0006f9e / 0x0006fa0 / 0x0006fa2 / 0x0006fa4 / 0x0006fa8 | group-start and arm pools: ADCSR2 0xf858, ADCSR0 0xf818, trigger byte 0xf72e, ADCR1 0xf839, code base 0xffff9f2f |
| 0x0007490 / 0x0007494 / 0x000749c / 0x00074a0 | MAF scale 0x38a00000, table 0x69788, outputs 0xffff9f78 / 0xffff9f7c |
| 0x0006c102 / 0x0006c104 | MAF bounds 0xfae1 / 0x0ac0 |
| 0x0009610 / 0x0006eeb0 / 0x0006eeb4 / 0x0006eeb8 / 0x0006eec4 / 0x0006c144 | pedal: scale 0x38a00000, bounds 0xf5c3 / 0x11ec, gain 6.341, APP2 offset 3.488 V, hold limit 3 |
| 0x00018f20 / 0x0001bf04 / 0x000738c / 0x0006c14c | temperature and battery scales: 0x38a00000, 65536.0, 20.0 |
| 0x0006c146 / 0x0006c148 / 0x0006c152 / 0x0006c154 | IAT bounds 0xf6c8 / 0x51e, coolant bounds 0xfcff / 0x09ff |
| 0x0006f3e4 / 0x0006f3e8 / 0x0006f3ec / 0x0006f3f0 | plate gains and offsets: 25.0, 31.25, 0.0, -31.25 |
| 0x0006c108 / 0x0006c10c / 0x0006c138 / 0x000b038 / 0x0007dd94 / 0x0007dd96 / 0x0007dd98 / 0x0007dd9c | pair rationality: filter 0.25, divisor 200.0, ratio offset 16.25, fallback 16383.75, bounds 0xc28f / 0x5c29, ratio limits ±0.005 |
| 0x0004e894 | tank-pressure scale 0x3ba00000 (5/1024) |
| 0x0007ab64 / 0x0007ab68 / 0x0007ab6c | window helper: debounce 13, bounds 0.2 V / 4.8 V |
| 0x0007fc50 / 0x0007ff48 / 0x0007ff58 / 0x0007ff60 | VBR and the three end-of-conversion slots (0x2f38 / 0x2f50 / 0x2f68) |
| 0x00002f48 / 0x00002f4c / 0x00002f60 / 0x00002f64 / 0x00002f78 / 0x00002f7c | trampoline targets: 0x5ce2 + 0x3238, 0x5cfe + 0x3238, 0x5d0a + 0x3238 |

**Peripheral registers (I/O window)**

| Address | Register | Use here |
|---|---|---|
| 0xfffff800 … 0xfffff84f | ADDR0H/L … ADDR31H/L | 16-bit conversion results, `ADDRn` at the banked offsets of §2.1 |
| 0xfffff818 / 0xfffff819 | ADCSR0 / ADCR0 | bank-0 status (ADF bit 7) and control (ADST bit 5, trigger bit 7) |
| 0xfffff838 / 0xfffff839 | ADCSR1 / ADCR1 | bank 1, same bits |
| 0xfffff858 / 0xfffff859 | ADCSR2 / ADCR2 | bank 2, same bits |
| 0xfffff72e / 0xfffff76e | trigger bytes | bit 7 = conversion request for banks 1 / 0 |

### 4.2 Labeling applied

- 10 new function aliases and 21 RAM aliases appended to
  [`accepted_function_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv)
  / [`accepted_ram_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_ram_aliases.tsv)
  by the idempotent
  [`review_sensor_acquisition_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_sensor_acquisition_labels.py)
  (wired into `rebuild.sh` after the power-management step).
- Label record: [`data/labels/60E15120_N3J1E/sensor_acquisition_labels.json`](../../data/labels/60E15120_N3J1E/sensor_acquisition_labels.json).
- Four entry points are tracked in the record's `code_entry_points` instead of
  being aliased, because each alias sits at the address after the head: 0x7290
  (head of 0x7298), 0x7330 (head of 0x7338),
  0x7398 (head of 0x73a0), 0xb398 (head of 0xb3aa). 0x6b5c and 0x6b90 are also
  entry points only — two-instruction `rts; nop` bodies reached from the
  end-of-conversion vectors.
- This report reuses these existing aliases rather than re-deriving them:
  `adc_scan_sweep_all_channels` (0x6884), `adc_read_ect_iat_group` (0x6cdc),
  `adc_read_result_bank2` (0x6fb0), `adc_eoc_isr_bank0/1/2`
  (0x5ce2/0x5cfe/0x5d0a), `maf_sensor_scaling` (0x7438),
  `pedal_adc_raw_to_volts` (0x94f0), `ref_adcCoolantTemp2Volts` (0x18e62),
  `ref_adcIAT2Volts` (0x1be32), `iat_sensor_scaling_fault` (0x7298),
  `clt_sensor_scaling_fault` (0x73a0), `ref_readECMVoltage__` (0x7338),
  `adc_pair_correlation_fault_compute` (0xaee8), `knock_reference_adc_read`
  (0xc276), `apv_position_voltage_scale` (0x43a86), `ftp_adc_to_volts` (0x4e802),
  `ref_getRearO2Voltage` (0xd1e0), `ref_adcVoltageOutOfRangeCheck_` (0x3c55e).
- Fold-back: the names were carried into the decompiled export (`functions/`,
  `firmware_decompiled.c`, `named/firmware_named.c`, `function_index.tsv`,
  `callgraph.tsv`, `symbols.tsv`, `integrated_names.json`) via
  `annotate_source_review.py` → `integrate_reviewed_names.py` →
  `refine_comment_merge.py`; `tests/test_reviewed_name_foldback.py` re-runs that
  chain and requires the committed export back unchanged.
- Input-map extension (§2.10/§2.11): 8 further function aliases and 10 RAM
  aliases appended by the idempotent
  [`review_adc_input_map_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_adc_input_map_labels.py)
  (wired into `rebuild.sh` after the limiter step), recorded in
  [`data/labels/60E15120_N3J1E/adc_input_map_labels.json`](../../data/labels/60E15120_N3J1E/adc_input_map_labels.json),
  and folded back through the same chain. New names: `an8_volts_scaling`
  (0x268dc), `an12_lambda_raw_process` (0xad40), `an26_baro_kpa_calc` (0xd13c),
  `an26_volts_to_ad10` (0x1ad3c), `cruise_switch_volts_read` (0x2be18, replacing
  the inherited `ref_calculateCruiseControlSwitchVolt` hypothesis),
  `pcm_board_temp_adc_to_volts` (0x3ebbc, replacing the inherited
  `ref_pcmBoardTempADCtoVolts` hypothesis), `an11_an23_pair_read(_alt)`
  (0xb1da/0xb0a6); cells `adc_an8/12/25/26/27_raw`, `adc_result_array_base`,
  `an8_volts_a`, `an12_lambda_raw_clamped`, `baro_pressure_kpa`,
  `ftp_tank_pressure_volts`.

### 4.3 Corrections

1. **Pedal / plate channel assignment.** The sensor wiring note in
   [`docs/architecture/emulator-re-guide.md`](../architecture/emulator-re-guide.md) §3
   listed `AN4/AN5=TP1/TP2`. AN4/AN5 are the two accelerator-pedal tracks that
   feed the pedal-to-demand chain, and the throttle-plate tracks TP1/TP2 are
   AN18/AN19 (`0xffff9f08`/`0xffff9f0a` read by `plate_tp_range_check_and_scaling`
   0xb3aa); [`docs/learnings.md`](../learnings.md) and
   [`throttle_dbw_control_report.md`](throttle_dbw_control_report.md) §2.3/§4.3
   carry the same assignment. The emulator guide and the four emulator profiles
   under [`utilities/scripts/emu/profiles/`](../../utilities/scripts/emu/profiles/)
   (the ADC note and the throttle sensor's ADC channel) name AN18 for TP1.
2. **Access width of the result copies.** The decompiled view renders the sweep's
   copies as byte stores (`DAT_ffff9ee4 = ADDR0H_B`) because Ghidra models the
   even-half result register as a byte. In the ROM every copy is a 16-bit
   `mov.w`, and the destination stride is 2 bytes across
   `0xffff9ee4`…`0xffff9f22`, so the full 16-bit result is latched. The
   emulator-verified sweep (§4.5) stores the complete word, not the high byte.
3. **Bank-1 result base.** The bank-1 harvest writes `AN12` to 0xffff9efc, not to
   0xffff9ef4 as an offset-based reading of the copy pool suggests; the copy
   words at 0x6d4e…0x6d60 start at `ADDR23H` and walk down, and the destination
   follows the `0xffff9ee4 + 2 × AN` rule for AN12…AN23.
4. **0x6cdc is the whole bank-2 harvest.** Its alias
   `adc_read_ect_iat_group` names only the coolant and intake-air channels, but
   the body refreshes the entire bank-2 group (AN24…AN31) selected by
   `0xffff9f31`, exactly like 0x6b94 and 0x6c4c do for banks 0 and 1. The alias is
   kept for continuity (§4.6).
5. **A group code is a channel count, not an offset.** Read from its compare chain
   alone, the harvest looked as if it skipped into the bank (`0x0C` → channel 0,
   `8` → 4, `4` → 8, `1` → 11). The store destinations settle it: each block copies
   from the top of its group downwards, the chain falls through to the `1` block,
   and the last store of every harvest takes its source from ADDR0H, ADDR12H,
   ADDR24H (pool words 0x6c28 = `0xf800`, 0x6d60 = `0xf820`, 0x6d6c = `0xf840`).
   Every group therefore starts at the bank's channel 0 (§2.3, §3).
6. **Unconsumed-channel list.** AN8, AN12, AN26 and AN27 do have traced
   consumers (§2.10: 0x268dc, 0xad40, 0xd13c/0x1ad3c, 0x2be18); the genuinely
   unconsumed cells are AN0–AN2, AN13, AN15–AN17, AN20, AN22, AN30, AN31
   (11 channels), and AN11/AN23/AN24 are consumed via their ADDR registers only.
7. **Writer of `0xffffad10`.** The 0.2 V/4.8 V sanity-check input is produced by
   `an26_volts_to_ad10` 0x1ad3c (AN26 raw × 5/65536), called at 0x1968a
   (`FUN_00019640`) and 0x19d70 (`FUN_00019d24`) — the previously unlocated
   writer is found.
8. **Board-temperature channel.** `0xffffc6ac` is consumed as volts (thresholds
   1.374–2.085 V across idle/alternator/A-C/fan logic) with no °C conversion,
   and UDS PID 0x1782 (record `0x5f3f4` → handler `0x57098`) returns the AN25 raw
   code round-tripped through the volts cell (§2.11).
9. **Pedal cell widths.** The three kinds of pedal cell differ in width: flag byte
   `0xffffa110 + ch`, raw word `0xffffa112 + 2*ch`, counter byte `0xffffa116 + ch`.
   `0x94f0` copies both raws into the word cells at entry (0x94f6/0x94fa, pool
   0x9604 = `0xffff9ee4`), so the counter-gated store at 0x957c re-writes the
   sample it has just read: no sample is held back, and the counter (cleared in
   band, saturating at `0xff`) is the state that outlives the call (§2.9, §3).

### 4.4 Files

| Artifact | Path |
|---|---|
| Review evidence + notes + validation | [`docs/investigations/60E15120_N3J1E/reviews/sensor_acquisition/`](../investigations/60E15120_N3J1E/reviews/sensor_acquisition/README.md) |
| Raw-bin re-verify log | [`reviews/sensor_acquisition/rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/sensor_acquisition/rawbin_reverify_log.txt), generator [`verify_sensor_acquisition_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_sensor_acquisition_chain.py) |
| Dynamic validation log | [`reviews/sensor_acquisition/dynamic_validation_log.txt`](../investigations/60E15120_N3J1E/reviews/sensor_acquisition/dynamic_validation_log.txt) |
| Label record (JSON) | [`data/labels/60E15120_N3J1E/sensor_acquisition_labels.json`](../../data/labels/60E15120_N3J1E/sensor_acquisition_labels.json) |
| Label generator (idempotent, in `rebuild.sh`) | [`review_sensor_acquisition_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_sensor_acquisition_labels.py) |
| Static tests | `tests/test_sensor_acquisition.py` |
| Dynamic emulator tests | `tests/test_sensor_acquisition_dynamic.py` |
| A/D input-map review evidence (census, board-temp + PID 0x1782 traces) | [`docs/investigations/60E15120_N3J1E/reviews/adc_input_map/`](../investigations/60E15120_N3J1E/reviews/adc_input_map/README.md) |
| Input-map raw-bin re-verify log | [`reviews/adc_input_map/rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/adc_input_map/rawbin_reverify_log.txt), generator [`verify_adc_input_map_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_adc_input_map_chain.py) |
| Input-map label record (JSON) | [`data/labels/60E15120_N3J1E/adc_input_map_labels.json`](../../data/labels/60E15120_N3J1E/adc_input_map_labels.json) |
| Input-map label generator (idempotent, in `rebuild.sh`) | [`review_adc_input_map_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_adc_input_map_labels.py) |
| Input-map static tests | `tests/test_adc_input_map.py` |
| Input-map dynamic emulator tests | `tests/test_adc_input_map_dynamic.py` |
| Editor-def tables used here | [`data/definitions/`](../../data/definitions/) (MAF, CLT and IAT scaling curves) |
| Hardware reference | [`docs/references/Sh7055h.pdf`](../references/Sh7055h.pdf) (A/D converter chapter, vector table) |

### 4.5 Validation

- ROM SHA-256 `a7cd953c…f264f1` verified by `validate_export.py` and by the
  re-filled [`data/labels/60E15120_N3J1E/validation.json`](../../data/labels/60E15120_N3J1E/validation.json)
  (3,355 function files, 168,592 instructions, 337,184 instruction bytes).
- [`verify_sensor_acquisition_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_sensor_acquisition_chain.py)
  — 115/115 raw-ROM checks pass: register symbols, the sweep's scan bytes and
  ADST clear/set, the result base and mask pools, the three IVT slots and
  trampoline targets, the end-of-conversion bodies, every state-machine and
  copy pool, every group-start immediate, every scaling constant and every
  window bound cited above.
- `python -m pytest tests/test_sensor_acquisition.py tests/test_sensor_acquisition_dynamic.py`
  — static and emulator tests pass. Dynamic coverage (log in the review folder):
  the sweep latches all 32 scripted channels into `0xffff9ee4`…`0xffff9f22` and
  seeds `0xffff9f27`/`0xffff9f28`/the three stuck flags; the three harvests
  refresh their channel groups for every group code (0x0C / 8 / 4 / 1), each
  group starting at the bank's first channel (AN0 / AN12 / AN24) and leaving the
  cells of the other channels untouched; the group-start routines write
  `0x33/0x23/0x13/0x10`, `0x73/0x63/0x53/0x50` (ISR mode) and
  `0x2b/0x1b/0x18`; the pass pattern produces the 12/12/8, 12/8 and 4/4
  groups and sets ISR mode on the fourth 12-channel pass; 0x6fb0 returns the
  scripted AN24 word and restores ADCSR2; 0x6f16 writes the trigger-mode bytes,
  sets both trigger-request bits and `0xffff9f27`; the scaling chains produce
  10.0 V from AN14 `0x8000`, 140.0 °C / -40.0 °C at the coolant bounds and
  -40.0 °C at the intake-air bound with the expected fault codes; the MAF,
  pedal and plate windows assert exactly at their bound words; the pedal chain
  keeps the current raw in the word cells `0xffffa112`/`0xffffa114`, counts
  consecutive out-of-band samples in `0xffffa116 + ch` (saturating at `0xff`,
  cleared in band) and recomputes the flag byte per sample; and the
  0.2 V / 4.8 V helper sets the two flag bytes.
- [`verify_adc_input_map_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_adc_input_map_chain.py)
  — 24/24 raw-ROM checks pass for the input-map sections (§2.10/§2.11): sweep/
  harvest dest pools, the `0x3ebbc` body and its pools, the PID 0x1782 dispatch
  record `0x5f3f4` and handler pools, and the AN8/AN12/AN26/AN27/AN9 consumer
  pools —
  [`reviews/adc_input_map/rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/adc_input_map/rawbin_reverify_log.txt).
  Emulator (profile `60E15120_N3J1E`): all 32 scripted ADDRn channels land in
  their cells after one `0x6884` call; `0x3ebbc` is bit-exact (AN25 `0x0000` →
  0.0, `0x1234` → 0.355529785, `0x8000` → 2.5, `0xffff` → 4.99992371 V at
  `0xffffc6ac`); the PID 0x1782 handler returns `62 17 82 80 00` at AN25
  `0x8000` (`62 17 82 00 00` at `0x0000`, `62 17 82 ff ff` at `0xffff`), NRC
  `7f 22 31` with mask 0 —
  [`reviews/adc_input_map/dyn_sweep_and_scaling.txt`](../investigations/60E15120_N3J1E/reviews/adc_input_map/dyn_sweep_and_scaling.txt),
  [`disasm_boardtemp_pid1782.txt`](../investigations/60E15120_N3J1E/reviews/adc_input_map/disasm_boardtemp_pid1782.txt).
  `tests/test_adc_input_map.py` (static) and `tests/test_adc_input_map_dynamic.py`
  (emulator) pass.
- `validate_reports.py` (this report's memory map is machine-checked),
  `verify_claims.py`, `verify_readability.py`, `verify_math_units.py` and
  `tests/test_reviewed_name_foldback.py` pass on this tree, and
  `python -m pytest tests/` reports 517 passed, 3 failed and 1 skipped (521
  cases). The three failures are line-ending byte comparisons on files outside
  this subsystem's artifacts (`data/maps/60E15120_N3J1E/scalars.tsv`, the upstream
  defs snapshot under `data/definitions/romraider/`, and
  `review_throttle_dbw_labels_apply.py`'s CRLF-written `function_index.tsv`):
  this checkout materialises CRLF where the generators write LF, and
  `git status` reports those files unchanged.

### 4.6 Limits

- **Board routing.** Which physical sensor drives which `AN` input is firmware
  dataflow (which cell a subsystem reads), not a traced connection. The
  package-pin ↔ connector-terminal hop is board-level (D2,
  [`ROADMAP.md`](../../ROADMAP.md) discrepancy register); the two correlation
  inputs AN11/AN23 have no identified sensor at all, and the throttle/DBW report
  keeps that open.
- **Unconsumed channels.** 11 of the 32 channel cells have a sweep destination
  but no traced consumer: AN0–AN2, AN13, AN15–AN17, AN20, AN22, AN30, AN31
  (§2.10). AN11/AN23/AN24 are consumed via their ADDR registers only. Whether the
  11 unconsumed cells are unused pins, mirrored inputs of the external SCI0
  expander (covered by its own subsystem report) or untraced monitors is not
  established; they are therefore not labelled.
- **Channels and entry points of neighbouring subsystems.** Mapped while tracing
  the converter, consumed elsewhere, and not analysed here, with the result
  register each channel is latched from: AN7 `0xffff9ef2` (ADDR7 `0xfffff80e`,
  rear-O2 voltage `0xffffa3e4` via `ref_getRearO2Voltage` 0xd1e0); AN10
  `0xffff9ef8` (ADDR10 `0xfffff814`, knock signal via `knock_voltage_sample`
  0xc3ce); AN21 `0xffff9f0e` (ADDR21 `0xfffff832`, knock reference, window words
  0x6c17c = `0x3ef9` / 0x6c17e = `0xc831` read by `ref_knockSensorADCFault`
  0xc290); AN25 `0xffff9f16` (ADDR25 `0xfffff842`, PCM board temperature
  `0xffffc6ac` via `ref_pcmBoardTempADCtoVolts` 0x3ebbc, exposed as UDS PID
  0x1782); and the external-watchdog heartbeat `external_wdt_heartbeat_pulse`
  0xa850 that the 0x60c8 task body pulses around the sweep
  ([power_management_report.md](power_management_report.md) covers it).
- **Write-only and unreachable state.** `0xffff9ee0`…`e2` have no reader; the
  three group-stuck flags are never written non-zero, so `adc_group_stuck_check`
  (0x6a28) and the internal record `0xDC` of 0xa3ac are dead code in this build.
- **Naming continuity.** `adc_read_ect_iat_group` (0x6cdc) is narrower than its
  body (§4.3); the alias is kept because the existing scheduling and label
  records reference it.
- **Hardware bits not pinned to the manual.** ADCSR bits 5:4 behave as a channel
  range (12/8/4/1 channels → `0x33`/`0x23`/`0x13`/`0x10`), and bit 6 (`0x40`) as
  the conversion-end interrupt enable. The manual chapter is not quoted
  line-by-line here, so the bit-level interpretation of those fields is
  behaviour-derived, not manual-derived. The register names `ADDR0H_B`,
  `ADCSR0_B`, `ADCR0_B` and the trigger-byte symbols come from
  [`symbols.tsv`](../../reverse-engineered/decompiled/60E15120_N3J1E/symbols.tsv);
  the trigger bytes are resolved from the pool literals (0xfffff72e occurs once
  in the ROM, 0xfffff76e is `+0x40`), not from their symbol names.
- **Neighbouring items kept out of scope.** The knock algorithm itself, the
  lambda/rear-O2 conversion and the tank-pressure leak model belong to their own
  reports; the pedal-to-demand, plate-limp and learned-zero handling belongs to
  [`throttle_dbw_control_report.md`](throttle_dbw_control_report.md). The PCM
  board-temperature channel and the converter-input census are covered by this
  report (§2.10/§2.11). `0xffffad10` (the voltage the 0.2 V/4.8 V helper checks)
  is written by `an26_volts_to_ad10` 0x1ad3c from AN26 (§4.3 item 8).
- **Emulator model.** The emulated converter returns scripted per-channel results
  and raises ADF one tick after ADST, so the dynamic checks §4.5 lists prove the
  firmware's stores, polling and group selection, not conversion timing or bank
  sequencing ([`emulator-re-guide.md`](../architecture/emulator-re-guide.md)).
- No hardware execution was performed; nothing here flashes a vehicle.

### 4.7 Related reports

- Accelerator-pedal and throttle-plate chains, demand and limp handling:
  [`throttle_dbw_control_report.md`](throttle_dbw_control_report.md)
- MAF scaling inside the load model:
  [`load_fueling_report.md`](../investigations/60E15120_N3J1E/load_fueling_report.md)
  and [`fueling_control_report.md`](../investigations/60E15120_N3J1E/fueling_control_report.md)
- Knock sensor front end and its own fault path:
  [`knock_control_report.md`](knock_control_report.md)
- Tank-pressure channel: [`emissions_monitor_framework_report.md`](emissions_monitor_framework_report.md)
- Intake-valve position feedback: [`intake_solenoids_report.md`](../investigations/60E15120_N3J1E/intake_solenoids_report.md)
- How the ADC fault flags become trouble codes:
  [`dtc_control_report.md`](../investigations/60E15120_N3J1E/dtc_control_report.md)
- Task table, tick sources and the vector layout:
  [`os_scheduler_can_ivt_report.md`](../investigations/60E15120_N3J1E/os_scheduler_can_ivt_report.md),
  [`os_scheduling_deep_dive_report.md`](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md)
- Emulator A/D model and sensor injection:
  [`docs/architecture/emulator-re-guide.md`](../architecture/emulator-re-guide.md),
  [`docs/learnings.md`](../learnings.md)
