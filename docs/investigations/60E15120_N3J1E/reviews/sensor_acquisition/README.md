# Sensor acquisition / A/D front end — review evidence (60E15120_N3J1E)

Evidence for [`docs/subsystem-logic/sensor_acquisition_report.md`](../../../../subsystem-logic/sensor_acquisition_report.md)
and the label record
[`data/labels/60E15120_N3J1E/sensor_acquisition_labels.json`](../../../../../data/labels/60E15120_N3J1E/sensor_acquisition_labels.json).

## What was checked

- **Register map and bank split.** `symbols.tsv` gives ADDR0H_B … ADDR31H_B plus
  ADCSR0/ADCR0 0xfffff818/0xfffff819, ADCSR1/ADCR1 0xfffff838/0xfffff839 and
  ADCSR2/ADCR2 0xfffff858/0xfffff859. The banked result offsets
  (`0xfffff800 + 2n` for AN0–AN11, `0xfffff820 + 2(n-12)` for AN12–AN23,
  `0xfffff840 + 2(n-24)` for AN24–AN31) are pinned by the copy pools the harvest
  routines use: 0xf816/0xf800 (bank 0), 0xf836 (bank 1 top), 0xf840/0xf848/0xf84e
  (bank 2).
- **Blocking sweep 0x6884.** `mov #0x33,r7` at 0x6890 (0xe733) is reused for bank 1
  — the bank-1 start block contains `mov.b r7,@r5` (0x2570 at 0x68a8, r5 = ADCSR1
  0xfffff838 from pool 0x6a00) and no second
  literal; bank 2 loads `mov #0x2b,r7` (0xe22b) at 0x68be. ADST is cleared with
  `and #0xdf` and set again with `or #0x20`; the ADF poll mask is the pool word
  0x6a06 = 0x0080; the destination base is the long pool 0x6a1c = 0xffff9ee4; the
  state seeds are the byte 0xff at pool 0x6a04 (cell 0xffff9f28) and the group-stuck
  base long pool 0x6a18 = 0xffff9f29. Emulator: all 32 scripted channels land at
  `0xffff9ee4 + 2n`; 0xffff9f27 = 0, 0xffff9f28 = 0xff and the three stuck flags are
  cleared, while the group codes and the pass counter are left alone.
- **End-of-conversion vectors.** VBR = 0x7fc50 (long pool 0xd2c0). Slot 0x7ff48
  (vector 190) = 0x2f38, slot 0x7ff58 (194) = 0x2f50, slot 0x7ff60 (196) = 0x2f68;
  each trampoline calls 0x3238 (`interrupt_entry_save_context`, long pools
  0x2f4c/0x2f64/0x2f7c) and tail-jumps its body (long pools 0x2f48/0x2f60/0x2f78 =
  0x5ce2/0x5cfe/0x5d0a). The bodies read their own ADCSR address from the word pools
  0x5d4c = 0xf818, 0x5d50 = 0xf838, 0x5d52 = 0xf858, clear bit 7 and jump through
  0x5d60 = 0x6b5c, 0x5d68 = 0x6b60, 0x5d6c = 0x6b90; 0x6b5c and 0x6b90 are `rts; nop`
  (`000b 0009`), so only bank 1 runs code in interrupt context.
- **Staged scan 0x6a4c.** State pools 0x6aec = 0xffff9f29, 0x6afc = 0xffff9f25,
  0x6b00 = 0xffff9f26; the body harvests with bsr 0x6b94 / 0x6c4c / 0x6cdc, bumps the
  counters selected by 0xffff9f28, increments 0xffff9f24, clears 0xffff9f25 and then
  writes the group codes. Emulator pass pattern: `0xffff9f24` = 0x0f → codes
  0xC/0xC/8 with 0xffff9f28 = 2; 0x10/0x11/0x12 → 4/4/0; 0x13 → 0xC/8/0; with
  `0xffff9f26` = 3 on a 12-channel pass the pass sets 0xffff9f25 = 1 and resets the
  sub-counter.
- **Group-start immediates.** 0x6d7c carries 0xe233 / 0xe323 / 0xe213 / 0xe310;
  0x6de2 carries 0xe133 / 0xe223 / 0xe113 and the ISR-mode set 0xe173 / 0xe263 /
  0xe153 / 0xe250; 0x6ec4 carries 0xe22b / 0xe31b / 0xe218. ADCSR address pools
  0x6e72 = 0xf818, 0x6e74 = 0xf838, 0x6f9e = 0xf858; group-code base pools
  0x6e78/0x6e7c/0x6fa8 = 0xffff9f29/0xffff9f2c/0xffff9f2f. Emulator read-back matches
  for every code, including the 0x40 variant.
- **External-trigger arm 0x6f16.** `tst r4,r4` at 0x6f16 with `bf/s` to 0x6f5a means
  the argument **zero** takes the 0x0b/0x4b path (`mov #0xb,r3`, `mov #0x4b,r3`) and
  a non-zero argument the 0x0a/0x4a path. ADCR bit 7 is set through `and #0xaf` +
  `or #0x80`; the trigger byte 0xfffff72e is the only 0xf72e literal in the ROM (word
  scan over the whole image) and 0xfffff76e is that address plus 0x40. Emulator:
  arm(0) → ADCSR0 0x0b, ADCSR1 0x4b, both ADCR bit 7 and both trigger bytes 0x80,
  0xffff9f27 = 1.
- **Single-channel bank-2 read 0x6fb0.** Masks SR 0x90, saves/restores ADCSR2 (the
  restore is the saved value OR 0x80) and ADCR2, writes ADCSR2 = 0x18, starts the
  conversion and reads the ADDR24 word. Emulator: scripted AN24 0xbeef comes back in
  r0 and ADCSR2 returns to its saved value.
- **Scaling and window constants.** Every literal re-read from the raw ROM: MAF
  0x7490 = 0x38a00000 and bounds 0x6c102 = 0xfae1 / 0x6c104 = 0x0ac0; pedal
  0x9610 = 0x38a00000, gain 0x6eeb8 = 6.341, APP2 offset 0x6eec4 = 3.488 V, bounds
  0xf5c3 / 0x11ec, out-of-band-counter gate byte 0x6c144 = 3; temperature scales
  0x18f20 / 0x1bf04
  = 0x38a00000 with bounds 0xfcff / 0x9ff (coolant) and 0xf6c8 / 0x51e (intake air);
  battery 0x738c = 65536.0 and 0x6c14c = 20.0; plate 25.0 / 31.25 / 0.0 / -31.25 at
  0x6f3e4–0x6f3f0; tank pressure 0x4e894 = 5/1024; knock reference window 0x6c17c =
  0x3ef9 / 0x6c17e = 0xc831; pair rationality 0xc28f / 0x5c29, ±0.005 at
  0x7dd98/0x7dd9c, divisor 200.0, filter 0.25, ratio offset 16.25, fallback
  16383.75; window helper 0.2 V / 4.8 V at 0x7ab68/0x7ab6c with debounce byte
  0x7ab64 = 13.
- **Window behaviour.** Emulator: coolant code 2 at 0x09fe, 0 at 0x09ff, 1 at 0xfd00;
  intake-air 2 at 0x051d, 0 at 0x051e, 1 at 0xf6c9; MAF status 2 at 0x0abf, 0 at
  0x0ac0, 1 at 0xfae2; pedal flags 2 at 0x11eb, 0 at 0x11ec, 1 at 0xf5c4; the
  0.2 V/4.8 V helper sets the low flag below 0.2 V and the high flag above 4.8 V.
- **Group-stuck check 0x6a28.** Emulator: returns 1 for any one of the three flags and
  0 when all are clear; every writer in the ROM stores 0, so the internal record 0xDC
  of 0xa3ac is unreachable in this build.
- **Raw-bin re-verification.** Every pool word, immediate, vector slot and symbol
  above is re-read from the ROM by
  [`verify_sensor_acquisition_chain.py`](../../../../../utilities/scripts/rx8-pcm-pipeline/verify_sensor_acquisition_chain.py)
  — log [`rawbin_reverify_log.txt`](rawbin_reverify_log.txt) (115/115 pass).
- **Static tests.** [`tests/test_sensor_acquisition.py`](../../../../../tests/test_sensor_acquisition.py)
  (15 tests) — ROM hash, register addresses, sweep bytes and state seeds, IVT slots
  and trampolines, EOC bodies, state-machine and copy pools, group-start immediates,
  trigger-literal uniqueness, scaling and window constants, callgraph edges,
  labels-JSON ↔ TSV coverage, export integration and generator idempotency.
- **Harvest group start.** `adc_bank0_result_harvest` 0x6b94 is a fall-through chain
  (`cmp/eq 0xc` at 0x6bac → 0x6bc8, `8` at 0x6bb2 → 0x6be0, `4` at 0x6bb8 → 0x6bf8,
  `1` at 0x6bbe → 0x6c0a) that runs from the top of the group down; each block
  stores `mov.w` copies at descending displacements and the last store is the pool
  word 0x6c28 = 0xf800 = ADDR0H (`mov.w r3,@r4`, r4 = 0xffff9ee4). The bank-1 harvest
  ends at 0x6cd6 with pool 0x6d60 = 0xf820 = ADDR12H (+0x18 = 0xffff9efc), the
  bank-2 one at 0x6d48 with pool 0x6d6c = 0xf840 = ADDR24H (`add 0x30,r4`). Every
  group therefore starts at the bank's channel 0; the code selects a channel count,
  not an offset. Emulator: each of the 12 (entry, code) cases refreshes exactly the
  low channels of its bank and leaves the rest at their previous value.
- **Pedal cell granularity and counter.** 0x94f0 copies both raws into the word cells
  0xffffa112/0xffffa114 at entry (`mov.w r0,@r4` at 0x94f6/0x94fa, r4 = pool 0x9608 =
  0xffffa112), recomputes the flag bytes through pool 0x960c = 0xffffa110
  (`mov.b r2,@(r0,r3)` at 0x95c4, `mov.b r12,@r9` at 0x95de, `mov.b r6,@r10` at
  0x95e0) and keeps the byte counters at 0xffffa116/0xffffa117 (pool 0x9614) with the
  gate byte 0x6c144 = 3 (pool 0x9620). The counter-gated store is the word write
  `mov.w r3,@(r0,r13)` at 0x957c (r13 = 0xffffa112, r0 = 2*k), the in-band one at
  0x9588, and the volts are read back from 0xffffa112 + 2*k at 0x9590. Emulator: the
  word cells carry the current raw on every call, the counters step 1/2/3 and reset
  in band, and saturate at 0xff.
- **Dynamic tests.** [`tests/test_sensor_acquisition_dynamic.py`](../../../../../tests/test_sensor_acquisition_dynamic.py)
  (26 tests, one skipped: bank 2 has no 12-channel group) — log
  [`dynamic_validation_log.txt`](dynamic_validation_log.txt).

## Unresolved

- Which physical sensor drives each `AN` input stays firmware dataflow only; the
  package-pin ↔ connector-terminal hop is board routing (D2). AN11/AN23 still have no
  identified sensor.
- 16 channels have a sweep destination but no traced consumer; they are not labelled.
  AN7 (rear O2) and AN25 (PCM board temperature, 0x3ebbc → 0xffffc6ac, UDS PID
  0x1782) have consumers outside this subsystem.
- `0xffffad10`, the voltage the 0.2 V/4.8 V helper checks, has readers in 0x1ad4c,
  0x3c2bc, 0x3c3d4, 0x556da and 0x56fb0 but no located writer.
- ADCSR bits 5:4 (channel range) and bit 6 (conversion-end interrupt enable) are
  behaviour-derived from this ROM, not quoted from the manual.
- The PCM board-temperature channel `ref_pcmBoardTempADCtoVolts` (0x3ebbc, UDS PID
  0x1782) is a further A/D input without a subsystem report; tracked as its own
  ROADMAP item.
