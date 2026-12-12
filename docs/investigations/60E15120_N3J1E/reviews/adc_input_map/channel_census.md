# A/D converter input map — 32-channel census (60E15120_N3J1E)

Reference ROM: `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin`
(512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`, untouched).
All addresses are from this ROM. Result cell rule: `ANn` → RAM word `0xffff9ee4 + 2n`
(`0xffff9ee4`…`0xffff9f22`), latched by the sweep `adc_scan_sweep_all_channels` 0x6884 and the
bank harvests 0x6b94/0x6c4c/0x6cdc from `ADDRn` at `0xfffff800+2n` (AN0–11), `0xfffff820+2(n-12)`
(AN12–23), `0xfffff840+2(n-24)` (AN24–31). Consumer search = every pc-relative pool in
`firmware_disassembly.asm` resolved against raw ROM bytes (32-bit `mov.l` pools hold the full
`0xffff9exx`; 16-bit `mov.w` pools hold the sign-extended low half, e.g. pool `0xc6ac` →
`0xffffc6ac`; array-base users address `0xffff9ee4 + offset`). Raw evidence:
`rawbin_reverify_log.txt`, `disasm_channel_consumers.txt`; dynamic: `dyn_sweep_and_scaling.txt`.

"Pin/terminal" cites only `docs/architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md`
(connector terminals); package-pin ↔ terminal is board routing, unresolved (D2).
Emulator wiring (`utilities/scripts/emu/profiles/60E15120_N3J1E.json`) is cited as emulator
wiring only, never as board routing.

| Ch | RAM cell | ADDRn | Firmware consumer(s) (pool addr → value) | Meaning / scaling → output | UDS/CAN exposure | Pin / terminal evidence |
|----|----------|-------|------------------------------------------|---------------------------|-------------------|-------------------------|
| AN0 | 0xffff9ee4 | 0xfffff800 | none channel-specific — cell is the array base (pools 0x6a1c, 0x6c48, 0x6d74, 0x9604, 0xb4b8, 0x1b11c, 0x35968 are base+offset uses) | **no traced consumer** | — | none |
| AN1 | 0xffff9ee6 | 0xfffff802 | none | **no traced consumer** | — | none |
| AN2 | 0xffff9ee8 | 0xfffff804 | none | **no traced consumer** | — | none |
| AN3 | 0xffff9eea | 0xfffff806 | `maf_sensor_scaling` 0x7438 (pool 0x748c); `maf_voltage_and_fault_counters` 0x19f4e (pool 0x1a004) | MAF: volts `raw×5/65536` → tbl 0x69788 → `0xffff9f78` g/s-class; fault `0xffff9f7c` (bounds pool 0x6c102=0xfae1 / 0x6c104=0x0ac0); latched V `0xffffa9e4` | PID 0x0010 (MAF g/s), 0x1177 (MAF voltage, enc step pool 0x39800000) | terminal 5N "MAF sensor" Y/R (pinout doc); 5U MAF GND — D2 unresolved |
| AN4 | 0xffff9eec | 0xfffff808 | `pedal_adc_raw_to_volts` 0x94f0 (base+4, pool 0x9604); `pedal_volts_clamp_latch` 0x18f60 (pool 0x19058) | APP1: `raw×6.341×5/65536` (gain pool 0x6eeb8=0x40cae979) → `0xffffa108` V; flag `0xffffa110`, word `0xffffa112`, counter `0xffffa116` (window 0x11ec…0xf5c3) | PID 0x0047/0x0049/0x114a | terminal 5F "APP sensor 1" W/R, 4Y supply — D2 |
| AN5 | 0xffff9eee | 0xfffff80a | 0x94f0 (base+6); `FUN_00018fa4` 0x18fa4 (pool 0x1907c) | APP2: `3.488 + raw×6.341×5/65536` (offset pool 0x6eec4=0x405f3b64) → `0xffffa10c` V; flag `0xffffa111`, word `0xffffa114`, counter `0xffffa117`; `0xffffa9c6` | PID 0x004a | terminal 5C "APP sensor 2" R/W, 4X supply — D2 |
| AN6 | 0xffff9ef0 | 0xfffff80c | `apv_position_voltage_scale` 0x43a86 (pool 0x43ae0) | APV position feedback: `raw×5/65536` → `0xffffcab0` V; range logic 0x43a9e | PID 0x1634 | terminal 3B "APV opening angle" R/G; annotation: "PCM 3B → AN6 (pkg pin 92) not board-verified" (firmware_annotations.tsv 0x43a86) — D2 |
| AN7 | 0xffff9ef2 | 0xfffff80e | `ref_getRearO2Voltage` 0xd1e0 (pool 0xd1f8) | rear HO2S: `raw×5/65536` → `0xffffa3e4` V | (rear-O2 trim PID 0x0015 family) | terminal 2Q "Rear HO2S" Y — D2 |
| AN8 | 0xffff9ef4 | 0xfffff810 | `FUN_000268dc` 0x268dc (pool 0x26924) | **battery/generator voltage sense #2**: `raw×20/65536` (pool 0x26928 f32 0x39a00000) → `0xffffb650` and `0xffffb654` V; read by `candidate_charging_dtc_timer_a/b` 0x257b4/0x2590a, `candidate_overvoltage_flags` 0x25a3c, `candidate_low_voltage_dtc_timer` 0x2635c | PID 0x16e9 (`0xffffb654`/8, handler 0x56fe6) | terminal 2T "Generator output voltage" W/G — candidate, D2. **Correction: §4.6 of the sensor report listed AN8 as unconsumed — it has this consumer** |
| AN9 | 0xffff9ef6 | 0xfffff812 | `ftp_adc_to_volts` 0x4e802 (pool 0x4e890) | tank-pressure (FTP): `raw>>6 ×5/1024` → `0xffffcfa0` V, `0xffffcfa4` counts; read by `candidate_ftp_battery_comp_integrator` 0x4f444 | no PID found | no terminal identified in pinout doc — unresolved |
| AN10 | 0xffff9ef8 | 0xfffff814 | `knock_voltage_sample` 0xc3ce (pool 0xc448) | knock sensor signal → knock algorithm (own report); no direct PID (knock retard PID 0x1746 is derived) | — | terminal 1T/1F knock sensor Y/R, Y/B — D2 |
| AN11 | 0xffff9efa | 0xfffff816 | no cell consumer; read **from ADDR11** by pair service 0xb1da (r1 = 0xf836 − 0x20) → `0xffffa200`; also 0xb0a6 alternate → `0xffffa1fe` | correlation pair with AN23 (§2.9 of sensor report): ratio chain 0xaee8 → `0xffffa1d4`/`0xffffa1d8`, flags `0xffffa1dc/dd`, DTC P0131/P0132/P0133 | — | no sensor identified — open |
| AN12 | 0xffff9efc | 0xfffff820 | `FUN_0000ad40` 0xad40 (pool 0xae88; called from `FUN_0000acfc` via pool 0x6520 @0x6406) | **front wideband O2 / lambda raw processing**: clamp vs `0xffffa1f8 ± 0x41` → `0xffffa1e0 = raw×(−0.625)×5/65536 + 1.75`; filter (k=0.3439) → `0xffffa1d0`; tbl `tbl_lambda_sensor_scaling_000697ec` → `0xffffa1cc`; gated by AN23/AN11 ratio ≥ 15233.0 | PID 0x1153 (lambda, `0xffffa834`), 0x0034 (AFR words) | terminals 2B/2C "Front HO2S" V, P — candidate, D2. **Correction: §4.6 listed AN12 as unconsumed** |
| AN13 | 0xffff9efe | 0xfffff822 | none | **no traced consumer** | — | none |
| AN14 | 0xffff9f00 | 0xfffff824 | `ref_readECMVoltage__` 0x7330/0x7338 (pool 0x737c); `immo_random_seed_gen` 0x3587c via base+0x1c (pool 0x35968) | battery voltage: blend `0xffff9f6c` → `0xffff9f68 = raw/65536×20.0` (pools 0x738c=65536.0, 0x6c14c=20.0) | PID 0x0042 (battery V, handler 0x56b76 via `diag_encode_battery_v`) | terminals 2T (gen output) / 5J (KAM) / 5AC/5AF (power) — D2 |
| AN15 | 0xffff9f02 | 0xfffff826 | none | **no traced consumer** | — | none |
| AN16 | 0xffff9f04 | 0xfffff828 | none | **no traced consumer** | — | none |
| AN17 | 0xffff9f06 | 0xfffff82a | none | **no traced consumer** | — | none |
| AN18 | 0xffff9f08 | 0xfffff82c | `plate_tp_range_check_and_scaling` 0xb398 (base+0x24, pool 0xb4b8); `plate_tp1_volts_latch` 0x1b08e (pool 0x1b12c); `FUN_0001afb0` 0x1b026 | TP1: `raw×25.0×5/65536` (pool 0x6f3e4) → `0xffffa218` V; fault `0xffffa220`, counter `0xffffa226`; latch `0xffffad5c` | PID 0x0011, 0x093c, 0x1154 | terminal 1J "Throttle valve opening angle No. 1" G/R — D2 |
| AN19 | 0xffff9f0a | 0xfffff82e | 0xb398 (base+0x26); `plate_tp2_volts_latch` 0x1b14c (pool 0x1b1d0) | TP2: `−31.25 + raw×31.25×5/65536` (pools 0x6f3e8/0x6f3f0) → `0xffffa21c` V; fault `0xffffa221`, counter `0xffffa227`; latch `0xffffad5e` | PID 0x0011, 0x093c | terminal 1M "…No. 2" B/L — D2 |
| AN20 | 0xffff9f0c | 0xfffff830 | none | **no traced consumer** | — | none |
| AN21 | 0xffff9f0e | 0xfffff832 | `ref_knockSensorADCFault` 0xc290 (pool 0xc328) | knock reference window (words pool 0x6c17c=0x3ef9 / 0x6c17e=0xc831) → DTC path | — | none (knock interface) |
| AN22 | 0xffff9f10 | 0xfffff834 | none | **no traced consumer** | — | none |
| AN23 | 0xffff9f12 | 0xfffff836 | no cell consumer; read **from ADDR23** by 0xb0a6 (pool 0xb13c) and 0xb1da (pool 0xb212) → `0xffffa1fa`/`0xffffa1fc` | correlation pair with AN11 (see AN11) | — | no sensor identified — open |
| AN24 | 0xffff9f14 | 0xfffff840 | cell never read; channel consumed **from ADDR24** by `adc_read_result_bank2` 0x6fb0 (pool 0x7066 @0x7012) ← `knock_reference_adc_read` 0xc276 → `0xffffa326` | knock-sensor voltage reference (single-shot conversion) | — | none |
| AN25 | 0xffff9f16 | 0xfffff842 | `ref_pcmBoardTempADCtoVolts` 0x3ebbc (pool 0x3ebdc) | **PCM board-temperature channel**: `raw×5/65536` (pool 0x3ebd8 f32 0x38a00000 via `rx8_decode_u16_affine` 0x24c0) → f32 volts `0xffffc6ac`; no °C conversion, no window check — consumers use the volts directly (see REVIEW_NOTES) | **PID 0x1782** (record 0x5f3f4 → handler 0x57098): response `62 17 82 <u16 BE>` = volts re-encoded with step 5/65536 = AN25 raw round-trip | internal board sensor — no connector terminal (not in pinout doc) |
| AN26 | 0xffff9f18 | 0xfffff844 | `FUN_0000d13c` 0xd13c (pool 0xd1b0; baro kPa: `0xffffa3dc = V×25.325+0.0182`, fault `0xffffa3e0`, window 0xa3c…0xf5c3, also `0xffffad14` @0xd144); `FUN_0001ad3c` 0x1ad3c (pool 0x1ad78) → `0xffffad10 = raw×5/65536` V | **BARO sensor**: kPa chain + volts cell `0xffffad10` = the input of the 0.2/4.8 V sanity check 0x3c55e (P0107/P0108) — **this is the writer §4.6 could not locate** | PID 0x16b3 (`0xffffad10` raw, handler 0x56faa), 0x0033 (scaled) | terminals 5S "BARO sensor" B/R, 4K Vref B/L, 4U GND — D2. **Correction: §4.6 listed AN26 as unconsumed** |
| AN27 | 0xffff9f1a | 0xfffff846 | `ref_calculateCruiseControlSwitchVolt` 0x2be18 (pool 0x2beec) → `0xffffbc30 = raw×5/65536` V; read by 0x2be28/0x2be50, `FUN_0002e2cc` 0x2e2cc (fault 0x3f timer) | **cruise-control switch voltage** (switch-code decode chain 0x4c828 uses it) | PID 0xa216 (handler 0x5705c) | terminal 5V "Cruise control switch" G/Y — D2. **Correction: §4.6 listed AN27 as unconsumed** |
| AN28 | 0xffff9f1c | 0xfffff848 | `clt_sensor_scaling_fault` 0x7398/0x73a0 (pool 0x7408) → blend `0xffff9f76`, tbl 0x6977c → `0xffff9f70` °C, fault `0xffff9f74`; `ref_adcCoolantTemp2Volts` 0x18e62 (pool 0x18f1c) → `0xffffa984` V | ECT: volts then 32-cell curve; window 0x09ff…0xfcff | PID 0x0005 (ECT °C), 0x114d (`0xffffa984` raw) | terminal 2K "ECT sensor" G/W — D2 |
| AN29 | 0xffff9f1e | 0xfffff84a | `iat_sensor_scaling_fault` 0x7290/0x7298 (pool 0x7300) → blend `0xffff9f66`, tbl 0x69824 → `0xffff9f60` °C, fault `0xffff9f64`; `ref_adcIAT2Volts` 0x1be32 (pool 0x1bf00) → `0xffffadd4` V; `immo_random_seed_gen` via base+0x3a | IAT: volts then 16-cell curve; window 0x051e…0xf6c8 | PID 0x000f (IAT °C) | terminal 5K "IAT sensor" R/B (MAF/IAT combo) — D2 |
| AN30 | 0xffff9f20 | 0xfffff84c | none | **no traced consumer** | — | none |
| AN31 | 0xffff9f22 | 0xfffff84e | none | **no traced consumer** | — | none |

**Summary of corrections to `docs/subsystem-logic/sensor_acquisition_report.md` §4.6:**
the "16 unconsumed channels" list is wrong for **AN8, AN12, AN26, AN27** — each has a traced
pool-literal consumer (above). The genuinely unconsumed cells are **AN0, AN1, AN2, AN13, AN15,
AN16, AN17, AN20, AN22, AN30, AN31** (11 channels). AN11/AN23 are consumed only via their
ADDR registers (pair service), AN24 only via ADDR24 (single-channel read), so their *cells*
have no consumer but the *channels* do.

Emulator wiring (NOT board routing): profile `60E15120_N3J1E.json` sensors map
`maf→AN3, throttle→AN18, knock→AN10, apv→AN6, coolant_temp→AN28, iat→AN29, rpm→ATU-II`;
`hee_set_sensor` / `ui.apply_sensor` write the ADDRn registers the firmware sweep reads.
