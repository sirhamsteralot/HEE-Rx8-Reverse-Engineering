# Fuel level — review notes

Method, in order:

1. Located the level consumers first (`0xffffcf90` readers, the EVAP leak
   tables keyed on `0xffff867c`, OBD PID 0x2F at `0xffffd287`), then traced
   backwards: `0xffffc000` (raw level byte) is written only by `0x32d7c` from
   the shadow `0xffffc003`, which `0x32d4e` fills from the CAN 0x430 buffer
   `0xffffbff8` — so the level enters over CAN, not over an ADC pin
   (`pcm_connections.tsv` has no fuel-level terminal; only coolant/oil level
   switches).
2. Read every function in the chain at the disassembly level (committed
   `firmware_disassembly.asm` + literal pools from the raw ROM): `0x32d24`,
   `0x32d4e`, `0x32d7c`, `0x32d96`, `0x32da0`, `0xdf6a`, `0x4e5f0`, `0x4e60a`,
   `0x4e622`, `0x4e692`, `0x5a2f4`, `0x5562c`, `0x56ad2`, `0x3b564`, `0x3b614`,
   `0x3b6a0`, `0x3b7e8`, `0x3b854`, `0x3b906`, `0x3b9ea`, `0x3bd60`, `0x3bbc4`,
   `0x3bc86`, `0x3bd20`, `0x3bf3c`, `0x3bf68` — branch words and pool operands
   recorded per function; the 188 checks in
   `utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py` re-read them
   all from the raw ROM.
3. DTC id/slot/code mapping verified against the ROM tables: id→slot u16
   `0x7df42`, slot→code u16 `0x7e560`, mask u32 `0x7e934`; ids 0x33–0x37 →
   P0461/P0462/P0462/P0463/P0463, id 0x81 → slot 0x77 → code 0xc155. The
   set_fault calls use `mov #id,r4` in the jsr delay slots (`0x3bf3c`,
   `0x3bf68`).
4. Callers from `callgraph.tsv` (see README); task attribution cross-checked
   against [`os_scheduling_deep_dive_report.md`](../../os_scheduling_deep_dive_report.md)
   (task[11] `0x117ac`, task[13] `0x65b2`, task[15] `0x65da`) and the init chain
   `ref_mainInit__` `0x61a8` → `0x1102a` → `0x38a18`.
5. E2RAM cell layout confirmed from `ref_readValue_float_DEFAULTVAL_ADDRESS`
   `0x3dc22`: w32 value at +0, w16 checksum `~(lo+hi)` at +4, backup at +6 —
   used to hand-set cell `0xffff867c` in the dynamic window-flag test.
6. Dynamic discrimination in the SH-2E emulator (`harness.call`):
   - `0x32d4e` + `0x32d7c` with buffer `80 40 c0 11 22 33 44` → active bytes
     `0xffffc000`=0x80, `0xffffc001`=0x40, `0xffffc002`=0xc0; `0x32d96` →
     `0xffffbfff` = 0x10.
   - `0x4e60a`: `0xffffc000` = 128 → `0xffffcf8c` = 50.0; 0xff → 99.609375.
   - `0x4e622`: `0xffffd1ad`=1 snaps `0xffffcf90` = `0xffffcf8c`; with the gate
     (`0xffffcfb5` bit 0x80 clear, `0xffff8e7c`=1, `0xffffcf96`=1) the filtered
     value lands in cell `0xffff867c`; otherwise one filter step (0 < step
     < 5 from 0 toward 100).
   - `0x4e692`: cell 50 % → `0xffffcf94`=1, `0xffffcf95`=0; 90 % → both 1;
     10 % → both 0.
   - `0x5a2f4`: 128 → `0xffffd287` = 127; 0xff level with sender byte ≥ 0x80 →
     0xff; with sender byte < 0x80 → 0.

## Open questions

- Which module transmits CAN 0x430 (expected: the instrument cluster) is not
  provable from firmware; bytes 3–6 of the message (`0xffffc006`–`0xffffc009`)
  have no consumer in this ROM.
- The P0461 plausibility comparison (`0xffff86fc` − `0xffff86f4` vs −100.0) passes
  for any valid in-range window, so the fault branch is effectively gated on
  invalid E2RAM reads; recorded as observed in the report §4.6.
