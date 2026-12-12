# Review notes — A/D input map + PCM board-temperature channel (60E15120_N3J1E)

Scope: close the §4.6 gaps of `docs/subsystem-logic/sensor_acquisition_report.md` — the full
32-channel census and the AN25 board-temperature chain incl. UDS PID 0x1782. Evidence files
in this folder: `channel_census.md`, `disasm_boardtemp_pid1782.txt`,
`disasm_channel_consumers.txt`, `rawbin_reverify_log.txt`, `dyn_sweep_and_scaling.txt`,
`dyn_can_uds_rxbuf.txt`, `dyn_can_autonomous_limit.txt`, `validation.json`.

## 1. Board-temperature chain, end to end (all addresses 60E15120_N3J1E)

1. **Acquisition.** ADDR25 = `0xfffff842` (bank 2; ADCSR2 `0xfffff858`, ADCR2 `0xfffff859`).
   Latched into cell `0xffff9f16` by the sweep 0x6884 (dest base pool 0x6a1c = 0xffff9ee4) and
   by the bank-2 harvest 0x6cdc (source base pool 0x6d60 = 0xf820, dest base pool 0x6d74 =
   0xffff9ee4). Emulator: scripted AN25 appears at `0xfffff842` and after 0x6884 at
   `0xffff9f16` (dyn log §1/§2b).
2. **Scaling.** `ref_pcmBoardTempADCtoVolts` **0x3ebbc** (24 bytes,
   `4f 22 f5 8d c7 05 f4 08 d4 05 d3 06 43 0b 64 41 92 02 4f 26 00 0b f2 0a`):
   - pool 0x3ebd8 = f32 `0x38a00000` = 5/65536 loaded into fr4;
   - pool 0x3ebdc = `0xffff9f16` (AN25 cell) → r4, `mov.w @r4,r4` in the jsr delay slot;
   - pool 0x3ebe0 = `0x000024c0` (`rx8_decode_u16_affine`) — `jsr @r3` computes
     fr0 = raw × 5/65536 + 0;
   - pool 0x3ebd4 = w16 `0xc6ac`, sign-extended by `mov.w @(disp,pc)` (emulator sh2e.py:263
     "mov.w @(disp,pc) sign-extends") → r2 = `0xffffc6ac`; `fmov.s fr0,@r2` in the rts delay
     slot stores the float volts.
   Emulator-verified bit-exact: AN25 0x0000→0.0, 0x1234→0.355529785 (bits 0x3eb60800),
   0x8000→2.5, 0xffff→4.99992371 (dyn log §2).
3. **Callers / task context.** Two call sites, both pool literals to 0x3ebbc:
   - 0x19720 in `FUN_00019640` (pool 0x198c8) — the periodic sensor batch that also calls
     `FUN_000268dc` (AN8), `FUN_0001ad3c` (AN26 volts), `ref_calculateCruiseControlSwitchVolt`
     (AN27) at 0x19654/0x1968a/0x196f6. `FUN_00019640` ← `FUN_0001102a` @0x1103e (pool
     0x11264) ← `ref_mainInit__` 0x61a8 @0x61e2 (pool 0x628c).
   - 0x19d7c in `FUN_00019d24` (pool 0x19e94) — runs under raised interrupt mask
     (`sh_raise_interrupt_mask_return_previous(0x10)`) next to `ref_adcCoolantTemp2Volts` /
     `ref_adcIAT2Volts` / `FUN_0001ad3c`; called from `dtc_fault_service_batch` 0x118d0
     @0x118d2 ← task-table record [13] entry `task13_temp_sensor_dtc_entry` 0x65b2
     (task table 0x4990, rec[13] = entry 0x000065b2, mask 0x02000000; `slow_task_batch_main`
     0x117ac is task [11] entry 0x6584). So the board-temp volts are refreshed both in the
     main sensor batch and in the temp-sensor/DTC task.
4. **No fault/range check, no °C conversion.** The only writer of `0xffffc6ac` is 0x3ebbc;
   its readers (pool w16 `0xc6ac`, sign-extended) are:
   - 0x15084 in `idle_target_rpm_calculate` 0x1506c;
   - 0x25c92 in `candidate_alternator_voltage_target_select` 0x25c6c (cold mode when
     `c6ac <= 0.0`; comment references "battery temp b5c4" table 0x6a5b0);
   - 0x2f0c6 `candidate_ac_low_threshold_latch`: latch `0xffffbd6a` set while
     `0xffffc6ac <= 1.94` (ROM 0x77508), cleared only above 2.085 (0x7750c) — hysteresis;
   - 0x2f664 in `fan_high_speed_decision` 0x2f65c (thresholds 1.84 / 1.94 V);
   - 0x5e7f4 `FUN_0005e7e4` (threshold 1.374 V, copies to `0xffffd3a4`, counters
     `0xffffd3a8/a`);
   - 0x570a0 = the PID 0x1782 handler.
   All thresholds are **volts** (1.374–2.085 V), so the firmware consumes the channel as a
   voltage — consistent with an NTC divider on the board — and no lookup converts it to °C
   anywhere in this ROM. The `ref_pcmBoardTempADCtoVolts` name is an inherited `ref_`
   hypothesis; the volts dataflow is proven, the "temperature" interpretation is not.
5. **UDS exposure — PID 0x1782.** Mode-22 dispatch table at 0x5f10c (99 × 12-byte records
   `{u16 pid, u8 len, u8 byte3, u16 availability_mask, u16 unk, u32 handler}`), scanned by
   `diag22_find_and_dispatch_identifier` 0x5774c. Record for PID 0x1782 at **0x5f3f4**:
   raw bytes `17 82 02 00 ff fc 00 00 00 05 70 98` → pid 0x1782, response_len 2,
   availability_mask 0xfffc, handler **0x57098** (`diag22_pid1782_ram_c6ac_raw`).
   Handler 0x57098 (30 bytes): pool 0x57174 = w16 `0xc6ac` → `fmov.s @r3,fr4` reads f32
   `0xffffc6ac`; pool 0x57184 = f32 `0x38a00000` (5/65536), pool 0x57188 = `0x00002490`
   (`rx8_encode_u16_affine_saturate`) → u16 = trunc(volts/step + 0.5) saturated to 0xffff;
   tail-jump `bra 0x57a0c` = `diag_append_u16_be` appends it big-endian. Response on the
   channel-0 ring 0xffffd962: `62 17 82 <u16 BE>`, return value 5 = len+3.
   Emulator: AN25 0x0000 → `62 17 82 00 00`; 0x8000 (2.5 V) → `62 17 82 80 00`;
   0xffff (4.99992 V) → `62 17 82 ff ff` — i.e. PID 0x1782 returns the AN25 raw code
   round-tripped through the volts cell; with permission mask 0 the dispatcher answers
   `7f 22 31` (NRC 0x31) (dyn log §4). CAN-level: injecting ISO-TP SF `03 22 17 82` on 0x7e0
   lands in UDS RX buffer `0xffffddc8` via the ROM's own RX poll 0x11d88 (dyn_can_uds_rxbuf);
   the scheduled-task hop needs the OS tick (emulator limit E6), so the dispatch was driven
   by calling 0x5774c directly — same ROM code path (dyn_can_autonomous_limit.txt).

## 2. Cross-ROM spot check

All 10 stock ROMs in `submodules/.../Stock_ROMs/` contain the **identical 24-byte body** of
0x3ebbc and a `0xffff9f16` pool literal at body+0x20 (rawbin log §4): 60E0E500@0x3f6e4,
60E0E700_N3YLEE@0x3f93c, 60E0FB00@0x3f158, 60E0FC00@0x3f158, 60E15120_N3J1E@0x3ebbc,
60E1B900@0x3f3f0, 60E1C500_N3J6EB@0x3f9a8, 60E1D400@0x3fda4, 60E32000_N3M5E@0x41e40,
60E32000_N3N5EB@0x4137c. So the AN25→`0xffffc6ac` scaling (5/65536) is common to the whole
corpus; per-ROM handler/PID-table addresses differ and are propagated by the existing
cross-ROM labeling.

## 3. Proposed label aliases (label ladder — none upgraded without evidence)

| Address / cell | Proposed alias | Rung | Confidence | Evidence |
|---|---|---|---|---|
| 0x268dc | `candidate_an8_volts_to_b650_b654` | candidate_ | high dataflow / medium meaning | pool 0x26924=0xffff9ef4; 0x26928=0x39a00000 (20/65536); stores 0xb650/0xb654; consumers are charging/overvoltage DTC timers |
| 0xad40 | `candidate_an12_lambda_raw_process` | candidate_ | high dataflow / medium meaning | pool 0xae88=0xffff9efc; tbl_ 0x697ec lambda scaling; caller 0xacfc via pool 0x6520 |
| 0xd13c | `candidate_an26_baro_kpa` | candidate_ | high | pool 0xd1b0=0xffff9f18; ×25.325+0.0182 kPa → 0xffffa3dc; matches load_fueling_report baro chain (0xd144 → 0xffffad14) |
| 0x1ad3c | `candidate_an26_volts_to_ad10` | candidate_ | high — **resolves the §4.6 "no located writer" for 0xffffad10** | pool 0x1ad78=0xffff9f18; 0x38a00000 → 0xffffad10; readers 0x3c2bc/0x3c3d4 (0.2/4.8 V check), 0x556da, 0x56fb0 (PID 0x16b3) |
| 0x2be18 | `ref_calculateCruiseControlSwitchVolt` (existing) — channel confirmed AN27 | ref_ kept | high | pool 0x2beec=0xffff9f1a → 0xffffbc30; cruise switch-code chain 0x4c828; PID 0xa216 |
| 0x3ebbc | `ref_pcmBoardTempADCtoVolts` (existing) — channel confirmed AN25 | ref_ kept | high dataflow; meaning "board temp" medium | pool 0x3ebdc=0xffff9f16 → 0xffffc6ac ×5/65536 |
| 0xffffc6ac | keep `inferred_ram_c6ac_ffffc6ac_ffffc6ac`; add alias `candidate_an25_board_temp_volts_c6ac` | candidate_ | medium | writer 0x3ebbc only; readers use volt thresholds 1.374–2.085 V; PID 0x1782 |
| 0x57098 | `diag22_pid1782_ram_c6ac_raw` (existing) | FUN_-derived, already named | high | record 0x5f3f4; emulator `62 17 82 <raw>` |
| 0xffff9f16 | add `inferred_adc_an25_raw_ffff9f16` | inferred_ | high | sweep/harvest dest rule; pool 0x3ebdc |

## 4. Corrections to existing docs

1. `sensor_acquisition_report.md` §4.6 "Unconsumed channels": AN8, AN12, AN26, AN27 **have**
   traced consumers (see census). True unconsumed cells: AN0, AN1, AN2, AN13, AN15, AN16, AN17,
   AN20, AN22, AN30, AN31. AN11/AN23 and AN24 are consumed via their ADDR registers only.
2. Same §4.6 note "`0xffffad10` … no located writer": writer is `FUN_0001ad3c` 0x1ad3c
   (AN26 volts), called at 0x1968a (FUN_00019640) and 0x19d70 (FUN_00019d24).
3. Same report §4.6 board-temp bullet: add that 0xffffc6ac is consumed as **volts** by
   idle-target/alternator/AC/fan logic with volt thresholds, no °C conversion exists, and the
   UDS path is dispatch record 0x5f3f4 → handler 0x57098 → `62 17 82 <u16>`.
4. `emulator-re-guide.md` §3 channel list omits AN8/AN12/AN26/AN27/AN25; the emulator profile
   wires only AN3/AN4/AN6/AN10/AN18/AN28/AN29 — that is emulator wiring, not board routing.

## 5. Open questions

- Sensor identity of AN11/AN23 (pair read from ADDR11/ADDR23 by 0xb0a6/0xb1da; ratio gates the
  AN12 lambda chain) — candidates: second front-HO2S input; unproven.
- Physical use of the 11 unconsumed channels (unused pins vs. external expander inputs vs.
  untraced monitors) — no firmware evidence.
- AN-pin ↔ package-pin table from `docs/references/Sh7055h.pdf` not extracted; only the
  AN6/pin-92 candidate note exists in `firmware_annotations.tsv`. All terminal attributions
  above remain D2 (board routing unresolved).
- Is `0xffffc6ac` really "board temperature"? Firmware only proves a 0–5 V channel with
  1.374–2.085 V decision thresholds; the °C interpretation is inherited naming.
- Which OS task record drives `FUN_0001102a` (caller `ref_mainInit__` 0x61a8) periodically —
  caller chain above is static only.
- PID 0x172a reads `0xffffc4c8` ("temp_c" label) — a different cell, not derived from
  0xffffc6ac in any traced path.
