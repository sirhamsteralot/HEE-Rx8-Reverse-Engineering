# Fuel level — review evidence (60E15120_N3J1E)

Evidence for [`docs/subsystem-logic/fuel_level_report.md`](../../../../subsystem-logic/fuel_level_report.md)
and the label record
[`data/labels/60E15120_N3J1E/fuel_level_labels.json`](../../../../../data/labels/60E15120_N3J1E/fuel_level_labels.json).

## What was checked

- Input path: CAN 0x430 mailbox descriptor `0x4e23c` (id 0x430, receive,
  mailbox 0x24 = 36 on HCAN1, DLC 7, buffer `0xffffbff8`) re-read from ROM;
  `can430_rx_main` `0x32d24` (pools `0x32dd8`/`0x32ddc`/`0x32de0`), the unpack
  `0x32d4e` (buffer → `0xffffc003`–`0xffffc009`), the activate `0x32d7c`
  (→ `0xffffc000`–`0xffffc002`), the freshness reload `0x32d96` (cal byte
  ROM `0x6c183` = 0x10), the countdown `0x32da0` and the comm-timeout check
  `0xdf6a` (flag `0xffffa403`, fault id 0x81) — all pools and branch words
  re-read from the raw ROM.
- Scaling/filter/store: `0x4e60a` (scale 0.390625 pool `0x4e6fc`, helper
  `0x2500` pool `0x4e700`), snap `0x4e5f0`, `0x4e622` (diag snap on `0xffffd1ad`,
  coef ROM `0x7d4f8` = 0.99219, snap 1e-5 pool `0x4e70c`, helper `0x23b0`, gate
  `tst 0x80` on `0xffffcfb5` at `0x4e65c`, E2RAM store `0x3dcd0` into cell
  `0xffff867c`), window flags `0x4e692` (15.0/85.0 ROM `0x7d6bc`/`0x7d6c0`,
  hysteresis 0.3921 ROM `0x7d6c8`/`0x7d6cc`).
- OBD export: `0x5a2f4` (thresholds ROM `0x7ab7d`/`0x7ab83` = 0x80, fault value
  ROM `0x7deea` = 0xff, dest `0xffffd287`), `0x5562c`, `0x56ad2`.
- Fault monitors: `0x3b614` (primes ROM `0x7ab7e`/`0x7ab7f`/`0x7ab80`/`0x7ab81`/
  `0x7ab84`), `0x3b6a0` (range 100.0/0.1, E2RAM cells `0xffff86ec/f4/fc`),
  `0x3b7e8` (accumulator += `0xffffbeb0`), `0x3b854` (200.0 span ROM `0x7ab9c`,
  timer 0x320 ROM `0x7ab8a`), `0x3b906` (slew 0.0625 ROM `0x7aba0`),
  `0x3b9ea`/`0x3bd60` (sender thresholds 0x80, debounce 0x27, battery 11.0/16.0
  ROM `0x7ab94`/`0x7ab98`, fault ids 0x34/0x36 and 0x35/0x37),
  `0x3bbc4` (trigger 100000.0 ROM `0x7ab8c`, compare −100.0 ROM `0x7ab90`, id 0x33),
  `0x3bc86`, `0x3bd20`, `0x3bf3c`/`0x3bf68` (set_fault ids via `mov #imm` delay
  slots at `0x3bf4e`/`0x3bf7e`/`0x3bfa6`/`0x3bfce`/`0x3bff6`).
- DTC tables re-read from ROM: id→slot `0x7df42` (0x33→0x32, 0x34/0x35→0x33,
  0x36/0x37→0x34, 0x81→0x77), slot→code `0x7e560` (0x32→0x0461, 0x33→0x0462,
  0x34→0x0463, 0x77→0xc155) — the two ids per circuit direction both map to the
  same P-code.
- Caller inventory from `callgraph.tsv`: `0x32d24` ← `0xdbf6` ← `0x2a266`;
  `0x32da0`/`0xdf6a` ← `0x2a30e` ← task[11] `0x117ac`; `0x4e60a`/`0x4e5f0` ←
  `0x38a18` ← `0x1102a` ← `ref_mainInit__` `0x61a8`; `0x4e60a`/`0x4e622`/
  `0x4e692`/monitors ← `0x3957c` ← `0x118d0` ← task[13] `0x65b2`;
  `0x5a2f4` ← `0x118d0`; `0x3b854`/`0x3b906` ← `0x39ca8` ← `0x11b08` ←
  task[15] `0x65da`; `0x3b7e8` ← `0x38dca` ← `0x11ba4` ← `0x661e`;
  `0x3b614` ← `0x38a18`.
- Raw-bin re-verification of every cited pool word, instruction word, ROM
  constant, DTC table entry and the CAN descriptor:
  [`rawbin_reverify_log.txt`](rawbin_reverify_log.txt) — 188/188 PASS, produced
  by
  [`utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py`](../../../../../utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py)
  (ROM SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`).
- Static label tests: `tests/test_fuel_level.py` (11 tests) — function index
  membership, descriptor/pool/constant words, DTC tables, set_fault
  immediates, TSV mirroring, `symbols.tsv` coverage, and a regeneration test
  that re-runs the verifier and compares the committed log.
- Dynamic (SH-2E emulator, `harness.call` against the real ROM code):
  `tests/test_fuel_level_dynamic.py` (5 tests) — scripted CAN buffer through
  `0x32d4e`/`0x32d7c`/`0x32d96`; `0x4e60a` scaling (128 → 50.0 %, 0xff →
  99.609375 %); `0x4e622` snap, filter step and E2RAM store into `0xffff867c`;
  `0x4e692` window flags from a hand-set checksummed cell (50 % → ge15 only,
  90 % → both, 10 % → neither); `0x5a2f4` PID byte normal (127) and fault
  fallbacks (0xff / 0).

## Corrections folded into the record

- `0x3b7e8` inherited the misnomer `ref_setFuelingRequestPointer`; renamed
  `fuel_consumed_accumulate` (it only adds `fuel_volume_final` into the E2RAM
  accumulator `0xffff86ec`).
- `0x32d24`/`0x32d4e` inherited `ref_CAN430RX_Main`/`ref_can430rx_unpack`;
  renamed `can430_rx_main`/`can430_rx_unpack` now that the mailbox descriptor
  pins them to CAN 0x430.
- DTC id mapping for the sender monitors: ids 0x34/0x35 both map to P0462 and
  0x36/0x37 to P0463 (id→slot table `0x7df42`), one id per direction per sender
  channel, published by `0x3bf68`.
