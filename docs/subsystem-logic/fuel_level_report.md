# Fuel level (CAN input, scaling/filter, OBD PID 0x2F, sender-circuit DTCs) — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-12-04 | Initial report | 1 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here). List only ROMs actually investigated for this subsystem
(the reference ROM always present):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | Fuel level arrives over CAN 0x430; the PCM scales/filters it, exports OBD PID 0x2F, and runs the fuel-gauge-sender fault monitors (P0461/P0462/P0463) |

All content in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly and the raw ROM bytes; the input path, scaling, filter, window
flags, E2RAM store and PID byte were additionally exercised dynamically in the
SH-2E emulator (§4.5).

## 1. Introduction — what this subsystem is and does

The PCM does not read the fuel tank sender itself: the wiring table
([`docs/architecture/hardware/pcm_connections.tsv`](../architecture/hardware/pcm_connections.tsv))
lists only the coolant-level and oil-level switches as PCM inputs — there is no
fuel-level pin. The fuel gauge sender unit sits on the instrument cluster side,
and the level reaches the PCM as a byte in CAN message **0x430** (mailbox 36 on
HCAN1, 7 data bytes, buffer `0xffffbff8`). Byte 0 is the level as 0–255
(0xff marks "invalid"), bytes 1 and 2 are the two sender-channel references used
for the circuit fault checks.

From that byte the PCM builds a filtered fuel-level percentage
(`0xffffcf90`, range 0–100 %) and stores it in a checksummed E2RAM cell
(`0xffff867c`) so it survives key-off. The percentage feeds the EVAP leak-test
enable window (15–85 %) and the leak thresholds, the misfire-detection windows,
and the OBD **Mode 01 PID 0x2F / UDS 0x22 0x002F** fuel-level input byte
(`0xffffd287`). The raw sender-channel bytes drive the **P0462 (low) / P0463
(high)** circuit monitors, and a plausibility monitor compares the level against
the fuel actually consumed and raises **P0461** (range/performance). If CAN 0x430
stops arriving while the engine runs, a freshness counter expires and a
communication-timeout flag is set.

The gauge needle and the low-fuel warning lamp are driven by the instrument
cluster from its own sender reading; the PCM only consumes the level and reports
it to scanners — no PCM output pin carries the level.

## 2. How it works, step by step

### 2.1 Hardware setup

```text
fuel gauge sender unit (in tank, main + sub rheostat)
        |
        |  (sender wiring is on the cluster side, not a PCM pin —
        |   pcm_connections.tsv has no fuel-level terminal)
        v
instrument cluster ── CAN 0x430, mailbox 36 (HCAN1), 7 bytes ──> PCM CAN buffer 0xffffbff8
                                                                   |
                                                                   v
                                              firmware: 0xffffc000..0xffffc002 (active bytes)
```

The only firmware-level path into the PCM is the CAN RX mailbox; the
sender-to-cluster wiring is not traced in this repo (board/harness routing).

### 2.2 Structured overview — which tasks run what, in what order

```mermaid
flowchart TD
    CAN["CAN RX interrupt path: task 0x648e -> 0x114d0 -> ref_CANHandler 0x2a266 -> can_rx_main_key_gated 0xdbf6"] --> R["can430_rx_main 0x32d24: copy mailbox 0x430 -> 0xffffbff8; can430_rx_unpack 0x32d4e -> shadow 0xffffc003..; fuel_level_bytes_activate 0x32d7c -> 0xffffc000..0xffffc002; can430_rx_freshness_reload 0x32d96 -> 0xffffbfff = cal byte 0x6c183"]
    T11["task[11] 0x117ac -> 0x2a30e"] --> CD["can430_rx_freshness_countdown 0x32da0 (decrement 0xffffbfff) + can430_comm_timeout_check 0xdf6a -> 0xffffa403"]
    INIT["init ref_mainInit__ 0x61a8 -> 0x1102a -> 0x38a18"] --> SC["fuel_level_raw_to_percent 0x4e60a + fuel_level_percent_snap 0x4e5f0 (filter bypass) + fuel_level_monitor_state_init 0x3b614"]
    T13["task[13] 0x65b2 -> dtc_fault_service_batch 0x118d0"] --> EB["evap_monitor_eval_batch 0x3957c: 0x4e60a, fuel_level_filter_and_store 0x4e622, fuel_level_window_flags 0x4e692, then fault monitors 0x3b564/0x3b6a0/0x3b9ea/0x3bd60/0x3bf68/0x3bbc4/0x3bf3c/0x3bc86/0x3bd20"]
    T13 --> PID["obd_pid2f_fuel_level_byte 0x5a2f4 -> 0xffffd287 (read by diag_read_d287 0x5562c / diag22_pid002f_ram_d287_raw 0x56ad2)"]
    T15["task[15] 0x65da -> 0x11b08 -> 0x39ca8"] --> PM["fuel_level_pacing_counters 0x3b854 + fuel_level_minmax_track 0x3b906"]
    EC["engine control task 0x661e -> 0x11ba4 -> 0x38dca"] --> ACC["fuel_consumed_accumulate 0x3b7e8: 0xffff86ec += fuel_volume_final 0xffffbeb0"]
```

### 2.3 Input path — CAN 0x430 to the active level bytes

`can430_rx_main` (`0x32d24`, called from `can_rx_main_key_gated` `0xdbf6`,
which runs only while key-on `0xffffaa68` == 1 and the engine-stopped latch
`0xffffb578` != 1) copies the mailbox-36 data into buffer `0xffffbff8` via
`can_rx_copy_mailbox_to_buffer` `0x9890` with the ROM mailbox descriptor
`0x4e23c` (id 0x430, receive, mailbox 0x24, DLC 7, buffer `0xffffbff8`). On
success it calls `can430_rx_unpack` (`0x32d4e`), which copies the 7 buffer bytes
to the shadow cells `0xffffc003`–`0xffffc009`, then
`fuel_level_bytes_activate` (`0x32d7c`), which promotes bytes 0–2 to the active
cells `0xffffc000` (level), `0xffffc001` and `0xffffc002` (sender channels), and
finally reloads the freshness counter `0xffffbfff` from the calibration byte at
ROM `0x6c183` (0x10 = 16 ticks) via `can430_rx_freshness_reload` (`0x32d96`).

`can430_rx_freshness_countdown` (`0x32da0`, run from the CAN handler pass
`0x2a30e` in task[11]) reloads the same counter while the CAN-RX-active flag
`0xffffa400` is positive, otherwise decrements it. When it reaches 0 while the
engine runs, `can430_comm_timeout_check` (`0xdf6a`) sets the communication
flag `0xffffa403` — unless a fault with id 0x81 is already stored (id 0x81 maps
through the id→slot table `0x7df42` to slot 0x77, code 0xc155 in the code table
`0x7e560`).

### 2.4 Scaling, filtering and the E2RAM cell

`fuel_level_raw_to_percent` (`0x4e60a`) converts the raw byte to a percentage:
`0xffffcf8c = 0xffffc000 * 0.390625` (100/256, so 255 → 99.6 %) through the
affine u8 helper `0x2500` (`rx8_decode_u8_affine`) with scale float 0.390625
(pool `0x4e6fc` = `0x3ec80000`) and offset 0. It runs at init (`0x38a18`) and in
every `0x3957c` pass.

`fuel_level_percent_snap` (`0x4e5f0`, init only) copies `0xffffcf8c` straight to
`0xffffcf90`, bypassing the filter at start-up.

`fuel_level_filter_and_store` (`0x4e622`, every `0x3957c` pass) applies a
first-order filter to `0xffffcf90` via `rx8_first_order_filter` `0x23b0` with
gain `1 − 0.99219` (coefficient float at ROM `0x7d4f8` = 0.99219, so the gain is
≈ 0.00781 per pass) and a snap threshold of 1e-5 (pool `0x4e70c`), unless the
diagnostic-mode flag `0xffffd1ad` is set, in which case it snaps. When
(`0xffffcfb5` & 0x80) == 0 and the known-value flag `0xffff8e7c` == 1 (latched
into `0xffffcf96`) the filtered value is written to the checksummed E2RAM cell
`0xffff867c` via `ref_updateMemoryAtAddress_float_VAL_ADDR` `0x3dcd0`, so the
level persists across key-off and is valid at the next start-up.

`fuel_level_window_flags` (`0x4e692`) derives the EVAP enable window from the
E2RAM cell: `0xffffcf94` = 1 while the level is at or above 15 % (float at ROM
`0x7d6bc`), cleared below 15 − 0.3921 = 14.608 % (float `0x7d6c8`); `0xffffcf95`
= 1 at or above 85 % (`0x7d6c0`), cleared below 84.608 % (`0x7d6cc`). The 0.3921
hysteresis is one raw count.

### 2.5 OBD export — PID 0x2F

`obd_pid2f_fuel_level_byte` (`0x5a2f4`, in `dtc_fault_service_batch` `0x118d0`)
builds the byte `0xffffd287`: normally `0xffffc000 * 0xff >> 8`; if the level byte
is 0xff (invalid) and either sender byte is ≥ 0x80 (ROM bytes `0x7ab7d`/`0x7ab83`)
the PID reads 0xff; if the level byte is 0xff and a sender byte is < 0x80 it
reads 0. `diag_read_d287` (`0x5562c`) returns the byte for Mode 01 PID 0x2F and
`diag22_pid002f_ram_d287_raw` (`0x56ad2`, dispatch record `0x5f208`) appends it
for UDS mode 0x22 identifier 0x002F.

### 2.6 Fault monitors — P0462/P0463 circuit checks and P0461 plausibility

All monitors run in the `0x3957c` section of task[13], except the pacing/min-max
helpers (task[15]) and the consumed-fuel accumulator (engine control task):

- `fuel_level_range_check` (`0x3b6a0`) reads the E2RAM cell and sets
  `0xffffc5bf` (full) when level ≥ 100.0 with 0.1 hysteresis, `0xffffc5c0`
  (not below zero) when level ≥ 0.0 with 0.1 hysteresis, and `0xffffc5ac`
  (in-range) = c5c0 && !c5bf. It also maintains two more E2RAM cells:
  `0xffff86f4` = running min and `0xffff86fc` = running max of `0xffffcf90`.
  When the DTC-clear flag `0xffffd1c5` is set, all three cells are reset
  (accumulator 0, min 100.0, max 0).
- `fuel_consumed_accumulate` (`0x3b7e8`, from `0x38dca` in the engine control
  task `0x661e`): while in-range and `0xffffb0ca`/`0xffffa914` are clear, adds
  `fuel_volume_final` `0xffffbeb0` into the E2RAM accumulator `0xffff86ec`.
- `fuel_level_sender_a_fault_check` (`0x3b9ea`) and
  `fuel_level_sender_b_fault_check` (`0x3bd60`): when the level byte is 0xff,
  the corresponding sender byte decides the fault direction — below 0x80 is
  "low" (P0462), above 0x80 is "high" (P0463); a byte of exactly 0x80 is the
  in-band value. Each direction has a debounce counter (prime 0x27 = 39, ROM
  `0x7ab7e`/`0x7ab84`) that counts down only while the level byte is invalid and
  the battery voltage `0xffffb590` is inside 11.0–16.0 V (floats ROM
  `0x7ab94`/`0x7ab98`); when the counter expires with no stored fault of that
  id, the fault flag is set. Sender A drives ids 0x34 (low) / 0x36 (high),
  sender B ids 0x35 (low) / 0x37 (high) — ids 0x34/0x35 map to slot 0x33 = P0462,
  0x36/0x37 to slot 0x34 = P0463.
- `fuel_level_p0461_plausibility_check` (`0x3bbc4`): when the consumed-fuel
  accumulator `0xffff86ec` reaches 100000.0 (float ROM `0x7ab8c`), it compares
  the window max `0xffff86fc` against the window min `0xffff86f4`; a difference
  below −100.0 (float ROM `0x7ab90`) raises the P0461 flag, otherwise the OK
  flag is set — then the accumulator and both window cells are reset from the
  current level. Pacing is handled by `fuel_level_pacing_counters` (`0x3b854`)
  and `fuel_level_minmax_track` (`0x3b906`) in task[15]: the min/max of
  `0xffffcf8c` are tracked with a 0.0625 %/pass slew (float ROM `0x7aba0`) and
  two debounce counters (prime 0x1b/0x06, ROM `0x7ab80`/`0x7ab7f`), re-armed
  whenever a fault is active or in diagnostic modes, counting down once the
  engine-running timer `0xffffa424` passes 0x320 (800 ticks, ROM `0x7ab8a`)
  with the vehicle at standstill.
- `fuel_level_p0461_set_fault` (`0x3bf3c`) and `fuel_level_circuit_set_fault`
  (`0x3bf68`) publish the flags through the `dtc_set_fault` trampoline `0x5fd38`
  with the ids above (x = 1 pending, x = 2 confirmed); id 0x33 maps to slot 0x32
  = P0461. `fuel_level_fault_aggregate` (`0x3bc86`) and
  `fuel_level_pacing_flags` (`0x3bd20`) fold the individual flags into the
  aggregate cells `0xffffc5b5`–`0xffffc5b8`.

### 2.7 Consumers of the filtered level

- EVAP leak test: enable window `0xffffcf94`/`0xffffcf95` and all leak
  thresholds are keyed on the E2RAM cell `0xffff867c` — see
  [`emissions_monitor_framework_report.md`](emissions_monitor_framework_report.md).
- Misfire windows: `0xffffcf90 <= 0` disables parts of the misfire detection
  (`0x26d70`, `0x4458a`, `0x44b16`) — see
  [`misfire_detection_report.md`](misfire_detection_report.md).
- OBD/UDS PID 0x2F as above.

## 3. Technical pseudocode

```c
// CAN RX path (task 0x648e -> 0x114d0 -> 0x2a266 -> 0xdbf6)
void can430_rx_main(void) {                    // 0x32d24
    if (can_rx_copy_mailbox_to_buffer(0x4e23c) == 0) {   // mb 36, id 0x430, DLC 7
        FUN_0000e048();
        can430_rx_unpack();                    // 0x32d4e: 0xffffbff8..bffe -> 0xffffc003..c009
        fuel_level_bytes_activate();           // 0x32d7c: c003..c005 -> c000..c002
        can430_rx_freshness_reload();          // 0x32d96: 0xffffbfff = ROM[0x6c183] (0x10)
    }
}

// task[11] CAN pass 0x117ac -> 0x2a30e
void can430_rx_freshness_countdown(void) {     // 0x32da0
    if (0xffffa400 > 0) 0xffffbfff = ROM[0x6c183];
    else if (0xffffbfff != 0) 0xffffbfff--;
}
char can430_comm_timeout_check(void) {         // 0xdf6a
    if (engine_running_0xffffaa68 == 1 && engine_stopped_latch_0xffffb578 != 1) {
        if (0xffffbfff == 0 && !ref_getFaultStatus__(0x81)) { 0xffffa403 = 1; return 0; }
        0xffffa403 = 0;
    }
    ...
}

// scaling + filter, task[13] batch 0x3957c (0x4e60a also at init 0x38a18)
void fuel_level_raw_to_percent(void) {         // 0x4e60a
    fuel_level_percent_raw_0xffffcf8c = rx8_decode_u8_affine(0.390625f, 0.0f, fuel_level_raw_0xffffc000);
}
void fuel_level_percent_snap(void) {           // 0x4e5f0 (init)
    fuel_level_percent_filtered_0xffffcf90 = fuel_level_percent_raw_0xffffcf8c;
}
void fuel_level_filter_and_store(void) {       // 0x4e622
    known = ref_getKnownBooleanValue__();      // 0x11edc: (0xffff8e7c == 1)
    if (0xffffd1ad == 1) 0xffffcf90 = 0xffffcf8c;                 // snap
    else 0xffffcf90 = filter(0xffffcf8c, 0xffffcf90, gain = 1 - ROM[0x7d4f8]f /*0.99219*/, snap = 1e-5f);
    if ((0xffffcfb5 & 0x80) == 0 && known == 1 && 0xffffcf96 == 1)
        e2ram_store_float(0xffff867c, 0xffffcf90);               // 0x3dcd0
    0xffffcf96 = known;
}
void fuel_level_window_flags(void) {           // 0x4e692
    level = e2ram_read_float(0xffff867c, default 0.0f);           // 0x3dc22
    0xffffcf94 = hyst(level >= 15.0f, level < 15.0f - 0.3921f);   // ROM 0x7d6bc/0x7d6c8
    0xffffcf95 = hyst(level >= 85.0f, level < 85.0f - 0.3921f);   // ROM 0x7d6c0/0x7d6cc
}

// OBD PID 0x2F, dtc_fault_service_batch 0x118d0
void obd_pid2f_fuel_level_byte(void) {          // 0x5a2f4
    if (0xffffc000 == 0xff && (0xffffc001 >= 0x80 || 0xffffc002 >= 0x80)) 0xffffd287 = 0xff;
    else if (0xffffc000 == 0xff && (0xffffc001 < 0x80 || 0xffffc002 < 0x80)) 0xffffd287 = 0;
    else 0xffffd287 = (0xffffc000 * 0xff) >> 8;
}

// fault monitors, task[13] batch 0x3957c
void fuel_level_range_check(void) {            // 0x3b6a0
    level = e2ram_read_float(0xffff867c, 0.0f);
    0xffffc5bf = level >= 100.0f;              // full (hysteresis 0.1, ROM 0x7aba4/0x7abac)
    0xffffc5c0 = level >= 0.0f;                // not empty (hysteresis 0.1)
    0xffffc5ac = 0xffffc5c0 && !0xffffc5bf;    // in range
    if (0xffffd1c5 == 1) { 0xffff86ec = 0; 0xffff86f4 = 100.0f; 0xffff86fc = 0; }
    else if (0xffffc5ac) { 0xffff86f4 = min(0xffff86f4, 0xffffcf90);
                           0xffff86fc = max(0xffff86fc, 0xffffcf90); }
}
void fuel_consumed_accumulate(void) {          // 0x3b7e8, engine control task
    if (0xffffc5ac && !0xffffb0ca && !0xffffa914)
        0xffff86ec += fuel_volume_final_0xffffbeb0;
}
void fuel_level_sender_a_fault_check(void) {   // 0x3b9ea (sender B: 0x3bd60 on 0xffffc002)
    if (0xffffc000 == 0xff) {
        lo = 0xffffc001 < 0x80;  hi = 0xffffc001 > 0x80;      // ROM 0x7ab7d/0x7ab7c
        ... debounce 0x27 passes while battery in [11.0, 16.0] V ...
        if (lo && counter_a_lo == 0 && !fault(0x34)) 0xffffc5af = 1;   // P0462
        if (hi && counter_a_hi == 0 && !fault(0x36)) 0xffffc5b0 = 1;   // P0463
    }
}
void fuel_level_p0461_plausibility_check(void) {  // 0x3bbc4
    if (0xffff86ec >= 100000.0f && !0xffffc5b1 && !fault(0x33)) {   // ROM 0x7ab8c
        if (0xffff86fc - 0xffff86f4 < -100.0f) 0xffffc5b3 = 1; else 0xffffc5b4 = 1;  // ROM 0x7ab90
        if (0xffffc5ac) { 0xffff86ec = 0; 0xffff86f4 = 0xffff86fc = 0xffffcf90; }
    }
}
void fuel_level_p0461_set_fault(void) {        // 0x3bf3c
    if (0xffffc5b3) dtc_set_fault_x0(0x33, 1); else if (0xffffc5b4) dtc_set_fault_x0(0x33, 2);
}
void fuel_level_circuit_set_fault(void) {      // 0x3bf68
    if (0xffffc5af) dtc_set_fault_x0(0x34, 1); else if (0xffffc5b2) dtc_set_fault_x0(0x34, 2);
    if (0xffffc5b0) dtc_set_fault_x0(0x36, 1); else if (0xffffc5b2) dtc_set_fault_x0(0x36, 2);
    if (0xffffc5bb) dtc_set_fault_x0(0x35, 1); else if (0xffffc5be) dtc_set_fault_x0(0x35, 2);
    if (0xffffc5bc) dtc_set_fault_x0(0x37, 1); else if (0xffffc5be) dtc_set_fault_x0(0x37, 2);
}
```

## 4. Proof — evidence and validation

### 4.1 Memory map (mandatory)

Functions:

| Address | Label | Role |
|---------|-------|------|
| 0x00032d24 | `can430_rx_main` | CAN 0x430 RX handler: mailbox copy, unpack, activate, freshness reload; from `0xdbf6` |
| 0x00032d4e | `can430_rx_unpack` | buffer `0xffffbff8`..`0xffffbffe` → shadow `0xffffc003`..`0xffffc009` |
| 0x00032d7c | `fuel_level_bytes_activate` | shadow `0xffffc003`..`0xffffc005` → active `0xffffc000`..`0xffffc002` |
| 0x00032d96 | `can430_rx_freshness_reload` | `0xffffbfff` = cal byte ROM `0x6c183` (0x10) |
| 0x00032da0 | `can430_rx_freshness_countdown` | decrement `0xffffbfff` (reload while `0xffffa400` > 0); from `0x2a30e` |
| 0x0000df6a | `can430_comm_timeout_check` | engine running && `0xffffbfff` == 0 && !fault(0x81) → `0xffffa403` = 1 |
| 0x0004e5f0 | `fuel_level_percent_snap` | `0xffffcf90` = `0xffffcf8c` (init filter bypass, from `0x38a18`) |
| 0x0004e60a | `fuel_level_raw_to_percent` | `0xffffcf8c` = `0xffffc000` × 0.390625 (helper `0x2500`); from `0x38a18`, `0x3957c` |
| 0x0004e622 | `fuel_level_filter_and_store` | filter `0xffffcf90` (gain 1 − ROM `0x7d4f8`), E2RAM store to `0xffff867c` |
| 0x0004e692 | `fuel_level_window_flags` | `0xffffcf94`/`0xffffcf95` 15 %/85 % window with 0.3921 hysteresis |
| 0x0005a2f4 | `obd_pid2f_fuel_level_byte` | `0xffffd287` = PID 0x2F byte with 0xff/0 fault fallbacks; from `0x118d0` |
| 0x00056ad2 | `diag22_pid002f_ram_d287_raw` | UDS 0x22 0x002F handler, appends `0x5562c`'s byte |
| 0x0005562c | `diag_read_d287` | returns `0xffffd287` (Mode 01 PID 0x2F) |
| 0x0003b564 | `fuel_level_debounce_tick` | decrements `0xffffc58f`; first call of the `0x3957c` monitor section |
| 0x0003b614 | `fuel_level_monitor_state_init` | primes pacing/debounce counters and min/max; from `0x38a18` |
| 0x0003b6a0 | `fuel_level_range_check` | in-range flag `0xffffc5ac`, full/empty flags, E2RAM min/max cells |
| 0x0003b7e8 | `fuel_consumed_accumulate` | `0xffff86ec` += `0xffffbeb0`; from `0x38dca` (engine control task) |
| 0x0003b854 | `fuel_level_pacing_counters` | pacing counters `0xffffc5a4`/`0xffffc5a5`; from `0x39ca8` |
| 0x0003b906 | `fuel_level_minmax_track` | slew-limited min/max `0xffffc59c`/`0xffffc5a0` of `0xffffcf8c`; from `0x39ca8` |
| 0x0003b9ea | `fuel_level_sender_a_fault_check` | sender-A (`0xffffc001`) low/high debounce → ids 0x34/0x36 |
| 0x0003bd60 | `fuel_level_sender_b_fault_check` | sender-B (`0xffffc002`) low/high debounce → ids 0x35/0x37 |
| 0x0003bbc4 | `fuel_level_p0461_plausibility_check` | accumulator ≥ 100000.0 → min/max window check → `0xffffc5b3`/`0xffffc5b4` |
| 0x0003bc86 | `fuel_level_fault_aggregate` | folds monitor flags into `0xffffc5b5`/`0xffffc5b6` |
| 0x0003bd20 | `fuel_level_pacing_flags` | folds pacing counters into `0xffffc5b7`/`0xffffc5b8` |
| 0x0003bf3c | `fuel_level_p0461_set_fault` | `dtc_set_fault_x0(0x33, 1/2)` → P0461 |
| 0x0003bf68 | `fuel_level_circuit_set_fault` | `dtc_set_fault_x0(0x34/0x36/0x35/0x37, 1/2)` → P0462/P0463 |

RAM:

| Address | Label | Type | Written by | Read by |
|---------|-------|------|-----------|---------|
| 0xffffbff8 | `can430_rx_buffer` | u8[7] | CAN mailbox 36 (`0x9890` via `0x32d24`) | `0x32d4e` |
| 0xffffbfff | `can430_rx_freshness_counter` | u8 | `0x32d96`, `0x32da0` | `0x32da0`, `0xdf6a` |
| 0xffffc000 | `fuel_level_raw_u8` | u8 | `0x32d7c` | `0x4e60a`, `0x3b9ea`, `0x3bd60`, `0x5a2f4` |
| 0xffffc001 | `candidate_fuel_sender_a_raw` | u8 | `0x32d7c` | `0x3b9ea`, `0x5a2f4` |
| 0xffffc002 | `candidate_fuel_sender_b_raw` | u8 | `0x32d7c` | `0x3bd60`, `0x5a2f4` |
| 0xffffc003 | `can430_rx_shadow_byte0` | u8 | `0x32d4e` | `0x32d7c` |
| 0xffffc004 | `can430_rx_shadow_byte1` | u8 | `0x32d4e` | `0x32d7c` |
| 0xffffc005 | `can430_rx_shadow_byte2` | u8 | `0x32d4e` | `0x32d7c` |
| 0xffffcf8c | `fuel_level_percent_raw` | f32 | `0x4e60a` | `0x4e5f0`, `0x4e622`, `0x3b906`, `0x3b614` |
| 0xffffcf90 | `fuel_level_percent_filtered` | f32 | `0x4e5f0`, `0x4e622` | `0x4e622`, `0x4e692` consumers, `0x3b6a0`, misfire windows |
| 0xffffcf94 | `fuel_level_ge15_flag` | u8 | `0x4e692` | EVAP enable window (emissions monitor) |
| 0xffffcf95 | `fuel_level_ge85_flag` | u8 | `0x4e692` | EVAP enable window (emissions monitor) |
| 0xffffcf96 | `fuel_level_known_latch` | u8 | `0x4e622` | `0x4e622` (E2RAM store gate) |
| 0xffffd287 | `inferred_ram_d287_ffffd287` | u8 | `0x5a2f4` | `0x5562c` (Mode 01 0x2F), `0x56ad2` (UDS 22 002F) |
| 0xffff867c | `fuel_level_e2ram_cell` | f32 (E2RAM) | `0x4e622` via `0x3dcd0` | `0x4e692`, `0x3b6a0`, EVAP leak tables |
| 0xffff86ec | `fuel_consumed_accumulator` | f32 (E2RAM) | `0x3b7e8`, reset in `0x3bbc4`/`0x3b6a0` | `0x3bbc4` |
| 0xffff86f4 | `fuel_level_window_min_e2ram` | f32 (E2RAM) | `0x3b6a0`, reset in `0x3bbc4` | `0x3bbc4` |
| 0xffff86fc | `fuel_level_window_max_e2ram` | f32 (E2RAM) | `0x3b6a0`, reset in `0x3bbc4` | `0x3bbc4` |
| 0xffffc58f | `fuel_level_debounce_counter` | u8 | `0x3b564` | `0x3b564` |
| 0xffffc59c | `fuel_level_tracked_min` | f32 | `0x3b906`, `0x3b614` | `0x3b854` |
| 0xffffc5a0 | `fuel_level_tracked_max` | f32 | `0x3b906`, `0x3b614` | `0x3b854` |
| 0xffffc5a4 | `fuel_level_pace_counter_a` | u8 | `0x3b614`, `0x3b854` | `0x3bd20` |
| 0xffffc5a5 | `fuel_level_pace_counter_b` | u8 | `0x3b614`, `0x3b854` | `0x3bd20` |
| 0xffffc5a6 | `fuel_level_min_slew_counter` | u8 | `0x3b614`, `0x3b906` | `0x3b906` |
| 0xffffc5a7 | `fuel_level_max_slew_counter` | u8 | `0x3b614`, `0x3b906` | `0x3b906` |
| 0xffffc5a8 | `fuel_level_sender_a_debounce_lo` | u8 | `0x3b614`, `0x3b9ea` | `0x3b9ea` |
| 0xffffc5a9 | `fuel_level_sender_a_debounce_hi` | u8 | `0x3b614`, `0x3b9ea` | `0x3b9ea` |
| 0xffffc5aa | `fuel_level_sender_b_debounce_lo` | u8 | `0x3b614`, `0x3bd60` | `0x3bd60` |
| 0xffffc5ab | `fuel_level_sender_b_debounce_hi` | u8 | `0x3b614`, `0x3bd60` | `0x3bd60` |
| 0xffffc5ac | `fuel_level_in_range` | u8 | `0x3b6a0` | `0x3b7e8`, `0x3bbc4` |
| 0xffffc5ad | `fuel_level_sender_a_low` | u8 | `0x3b9ea` | `0x3b9ea` |
| 0xffffc5ae | `fuel_level_sender_a_high` | u8 | `0x3b9ea` | `0x3b9ea` |
| 0xffffc5af | `fuel_level_sender_a_low_fault` | u8 | `0x3b9ea` | `0x3bf68` |
| 0xffffc5b0 | `fuel_level_sender_a_high_fault` | u8 | `0x3b9ea` | `0x3bf68` |
| 0xffffc5b1 | `fuel_level_circuit_fault_active` | u8 | `0x3b9ea`, `0x3bd60` | `0x3bbc4`, `0x3bc86`, `0x3b854` |
| 0xffffc5b2 | `fuel_level_circuit_in_band` | u8 | `0x3b9ea`, `0x3bd60` | `0x3bf68`, `0x3bc86` |
| 0xffffc5b3 | `fuel_level_p0461_fault` | u8 | `0x3bbc4` | `0x3bf3c`, `0x3bc86` |
| 0xffffc5b4 | `fuel_level_p0461_ok` | u8 | `0x3bbc4` | `0x3bf3c`, `0x3bc86` |
| 0xffffc5b5 | `fuel_level_fault_aggregate_a` | u8 | `0x3bc86` | — |
| 0xffffc5b6 | `fuel_level_fault_aggregate_b` | u8 | `0x3bc86` | — |
| 0xffffc5b7 | `fuel_level_pacing_flag_a` | u8 | `0x3bd20` | — |
| 0xffffc5b8 | `fuel_level_pacing_flag_b` | u8 | `0x3bd20` | `0x3bd20` |
| 0xffffc5b9 | `fuel_level_sender_b_low` | u8 | `0x3bd60` | `0x3bd60` |
| 0xffffc5ba | `fuel_level_sender_b_high` | u8 | `0x3bd60` | `0x3bd60` |
| 0xffffc5bb | `fuel_level_sender_b_low_fault` | u8 | `0x3bd60` | `0x3bf68` |
| 0xffffc5bc | `fuel_level_sender_b_high_fault` | u8 | `0x3bd60` | `0x3bf68` |
| 0xffffc5bd | `fuel_level_circuit_fault_active_b` | u8 | `0x3bd60` | `0x3b854`, `0x3bc86` |
| 0xffffc5be | `fuel_level_circuit_in_band_b` | u8 | `0x3bd60` | `0x3bf68`, `0x3bc86` |
| 0xffffc5bf | `fuel_level_full_flag` | u8 | `0x3b6a0` | `0x3b6a0` |
| 0xffffc5c0 | `fuel_level_not_below_zero_flag` | u8 | `0x3b6a0` | `0x3b6a0` |
| 0xffffa403 | `can430_comm_timeout_flag` | u8 | `0xdf6a` | `0x547ee` |

ROM descriptors, tables and literal-pool constants:

| Address | Role |
|---------|------|
| 0x0004e23c | CAN 0x430 mailbox descriptor: id 0x430, receive, mailbox 0x24 (36, HCAN1), DLC 7, buffer 0xffffbff8 |
| 0x00006c183 | calibration byte 0x10: CAN 0x430 freshness reload value |
| 0x0007df42 | DTC id→slot table (u16 per id); ids 0x33–0x37 → slots 0x32/0x33/0x33/0x34/0x34, id 0x81 → slot 0x77 |
| 0x0007e560 | DTC slot→code table (u16 per slot); slots 0x32/0x33/0x34 → 0x0461/0x0462/0x0463 (P0461/P0462/P0463), slot 0x77 → 0xc155 |
| 0x0007d4f8 | filter coefficient f32 0.99219 (gain 0.00781) |
| 0x0007d6bc / 0x0007d6c0 | window thresholds f32 15.0 / 85.0 |
| 0x0007d6c8 / 0x0007d6cc | window hysteresis f32 0.3921 |
| 0x0007ab7c / 0x0007ab7d | sender-A high/low threshold byte 0x80 |
| 0x0007ab82 / 0x0007ab83 | sender-B high/low threshold byte 0x80 |
| 0x0007ab7e / 0x0007ab84 | debounce prime byte 0x27 (39) |
| 0x0007ab7f / 0x0007ab80 / 0x0007ab81 | pacing primes 0x06 / 0x1b / slew debounce 0x02 |
| 0x0007ab8a | engine-running-timer threshold w16 0x320 (800) |
| 0x0007ab8c / 0x0007ab90 | P0461 trigger f32 100000.0 / compare f32 −100.0 |
| 0x0007ab94 / 0x0007ab98 | battery window f32 11.0 / 16.0 V |
| 0x0007ab9c | pacing span threshold f32 200.0 |
| 0x0007aba0 | min/max slew f32 0.0625 |
| 0x0007aba4 / 0x0007abac / 0x0007abb0 | range check 100.0 / 0.1 / 0.1 hysteresis |
| 0x0007deea | PID 0x2F fault value byte 0xff |

### 4.2 Labeling applied

`data/labels/60E15120_N3J1E/fuel_level_labels.json` (26 function + 51 RAM
aliases, each with raw-bin evidence); mirrored as rows in
[`accepted_function_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv)
and
[`accepted_ram_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_ram_aliases.tsv),
generated by
[`review_fuel_level_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_fuel_level_labels.py);
the names are folded into the decompiled export (`function_index.tsv`,
`symbols.tsv`, `functions/`, `firmware_decompiled.c`,
`named/firmware_named.c`, `integrated_names.json`) by the annotation +
integration + comment-merge passes. The two sender-channel bytes keep the
`candidate_` prefix — their rheostat meaning is not provable from firmware
alone. `0x32d24`/`0x32d4e` replace the inherited `ref_CAN430RX_Main` /
`ref_can430rx_unpack` hypotheses with the CAN-0x430-specific names; `0x3b7e8`
replaces the inherited misnomer `ref_setFuelingRequestPointer`.

### 4.3 Corrections

- `0x3b7e8` was inherited as `ref_setFuelingRequestPointer`; its body only
  accumulates `fuel_volume_final` `0xffffbeb0` into the E2RAM cell `0xffff86ec`
  when the level is in range (pools 0x3b828/0x3b834/0x3b836/0x3b82e/0x3b838,
  jsr `0x3dc22`/`0x3dcd0` pools 0x3b850/0x3b84c) — renamed to
  `fuel_consumed_accumulate`.
- The DTC ids used by the sender monitors are 0x34/0x35 (P0462 low) and
  0x36/0x37 (P0463 high), not one id per direction per sender: the id→slot table
  `0x7df42` maps both 0x34 and 0x35 to slot 0x33 and both 0x36 and 0x37 to slot
  0x34 (verified against ROM bytes, §4.5).

### 4.4 Files

- [`data/labels/60E15120_N3J1E/fuel_level_labels.json`](../../data/labels/60E15120_N3J1E/fuel_level_labels.json)
- [`utilities/scripts/rx8-pcm-pipeline/review_fuel_level_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_fuel_level_labels.py) (label generator)
- [`utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py) (rule-7 re-verifier)
- [`tests/test_fuel_level.py`](../../tests/test_fuel_level.py), [`tests/test_fuel_level_dynamic.py`](../../tests/test_fuel_level_dynamic.py)
- [`docs/investigations/60E15120_N3J1E/reviews/fuel_level/`](../investigations/60E15120_N3J1E/reviews/fuel_level/) — evidence, raw-bin re-verification log, validation record

### 4.5 Validation

- Rule-7 binary checks: every literal pool, instruction word, ROM constant, DTC
  table entry and the CAN mailbox descriptor cited above is re-read from the
  raw ROM (SHA-256 pinned) by
  [`verify_fuel_level_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py);
  its output is
  [`reviews/fuel_level/rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/fuel_level/rawbin_reverify_log.txt)
  (188/188 checks pass).
- Static: `tests/test_fuel_level.py` (11 tests) checks the label record against
  the ROM bytes, the function index, `symbols.tsv` and the two alias TSVs, and
  regenerates the re-verification log.
- Dynamic (SH-2E emulator, profile `60E15120_N3J1E`):
  `tests/test_fuel_level_dynamic.py` (5 tests) calls `0x32d4e`/`0x32d7c`/`0x32d96`
  with a scripted CAN buffer, `0x4e60a` for the 0.390625 scaling, `0x4e622` for
  snap/filter/E2RAM-store, `0x4e692` for the window flags against a hand-set
  checksummed cell, and `0x5a2f4` for the PID byte including both fault
  fallbacks — all through `harness.call` against the real ROM code.
- Pipeline validators + full pytest suite run from the repo root (see
  [`reviews/fuel_level/validation.json`](../investigations/60E15120_N3J1E/reviews/fuel_level/validation.json)).

### 4.6 Limits

- Which module transmits CAN 0x430 is not established from firmware alone; the
  dataflow shows the PCM consumes bytes 0–2 as level/sender data. The remaining
  unpacked bytes `0xffffc006`–`0xffffc009` (CAN 0x430 bytes 3–6) have no consumer
  in this ROM — out of scope here.
- The sender-to-cluster wiring and the cluster-side gauge/low-fuel lamp drive
  are not traced in this repo; the PCM has no fuel-level output pin
  ([`pcm_connections.tsv`](../architecture/hardware/pcm_connections.tsv) lists
  only coolant-level and oil-level switches).
- The meanings of `0xffffc001`/`0xffffc002` as sender rheostat positions are
  `candidate_` labels: the fault logic only proves they are compared against
  0x80 when the level byte is invalid.
- The P0461 window comparison (`0xffff86fc` − `0xffff86f4` vs −100.0) passes
  for any in-range min/max span (max − min ≥ 0), so in this bin the fault branch
  is only reachable if the E2RAM cells read back invalid (defaults 0 and 100.0
  give a difference of exactly −100.0, which still passes); the pacing counters
  `0xffffc5a4`/`0xffffc5a5` and the 200.0 span branch of `0x3b854` are
  additionally unreachable with in-range levels (span ≤ 99.6 %). The practical
  effect is that P0461 effectively requires the plausibility bookkeeping to be
  invalid to fire; this is stated as observed, not as intended design.
- The units of the consumed-fuel accumulator `0xffff86ec` are those of
  `fuel_volume_final` `0xffffbeb0`; the 100000.0 trigger (ROM `0x7ab8c`) is
  quoted as-is.
- `0xffffcfb5` (bit 0x80 gates the E2RAM store) is shared state owned by the
  EVAP/NV code (`0x4e8c6`, `0x4e784`); only its use here is described.
- `0xffffd1ad` (snap/diagnostic gate) and `0xffffd1c5` (DTC-clear in progress)
  are shared diagnostic-mode flags; only their use here is described.
- Only the reference ROM `60E15120_N3J1E` was investigated; no cross-ROM
  byte-match was run for this chain yet (the shared-logic assumption stands
  until proven otherwise).

### 4.7 Related reports

- [`emissions_monitor_framework_report.md`](emissions_monitor_framework_report.md) — EVAP leak test consuming the level window and the E2RAM cell (`0x4e692`, `0x4fe9c`, tables `0x6b404`–`0x6b52c`)
- [`misfire_detection_report.md`](misfire_detection_report.md) — misfire windows gated on `0xffffcf90`
- [`can_mailbox_config_report.md`](../investigations/60E15120_N3J1E/can_mailbox_config_report.md) — mailbox descriptor layout and HCAN1 blocks (mailbox 36 = CAN 0x430)
- [`dtc_control_report.md`](../investigations/60E15120_N3J1E/dtc_control_report.md) — DTC id/slot/code tables (`0x7df42`, `0x7e560`, mask `0x7e934`) and `dtc_set_fault` `0x5fe20`
- [`uds_mode22_dispatch_report.md`](../investigations/60E15120_N3J1E/uds_mode22_dispatch_report.md) — UDS 0x22 dispatch record `0x5f208` → `0x56ad2`
- [`os_scheduling_deep_dive_report.md`](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md) — task[11]/[13]/[15] and the engine control task entries cited in §2.2
- [`e2ram_nv_storage_report.md`](../investigations/60E15120_N3J1E/e2ram_nv_storage_report.md) — checksummed-cell layout used by `0xffff867c`/`0xffff86ec`/`0xffff86f4`/`0xffff86fc`
