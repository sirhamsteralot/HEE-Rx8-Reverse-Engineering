# Sensor acquisition / A/D front end — review notes (60E15120_N3J1E)

Working notes behind [`sensor_acquisition_report.md`](../../../../subsystem-logic/sensor_acquisition_report.md).
The consolidated checks are in [`README.md`](README.md); this file records how the
two acquisition paths were separated and which readings were corrected by which
evidence.

## A. Two acquisition paths, one result array

The subsystem looks like a single "read the sensors" routine only until the callers
are separated:

- task record 17 (body 0x60c8) calls the 32-channel sweep 0x6884 once per pass;
- task record 7 (entry 0x63f0) calls the staged scheduler 0x6a4c once per pass.

Both write the same array. The distinguishing evidence is the state block: 0x6a4c
writes the group codes 0xffff9f2b/0xffff9f2e/0xffff9f31, the pass counter
0xffff9f24 and the ISR-mode flag 0xffff9f25, while 0x6884 only seeds 0xffff9f27,
0xffff9f28 and the three stuck flags. Emulator runs of both confirmed that split:
the sweep leaves the group codes and pass counter untouched, and the scheduler
leaves 0xffff9f27/0xffff9f28 at the values it writes.

The pass arithmetic was read off the branch tests at the end of 0x6a4c (`and 0xf`
and `and 3`) and then confirmed by calling the function with a seeded counter:
0x0f → 0xC/0xC/8 with bump level 2, 0x10/0x11/0x12 → 4/4/0, 0x13 → 0xC/8/0.

## B. Width of the result latch

The decompiled view renders the copies as byte stores, which would mean only the
high byte of a result reaches RAM. The disassembly shows `mov.w` for every copy and
a 2-byte destination stride across 0xffff9ee4…0xffff9f22, and the emulator round
trip of a scripted channel value (0x1000 + n for all 32 channels) returns identical
16-bit words. The byte view is a decompiler artifact of the even-half register name;
the report states the 16-bit reading.

## C. Corrections applied during review

1. **0x6f16 branch polarity.** The first reading of the arm routine had the ADCSR0
   value following the argument (`0x0b` for non-zero). `tst r4,r4` at 0x6f16 with
   `bf/s` to 0x6f5a means the *zero* argument takes the 0x0b/0x4b path; the emulator
   call with argument 0 writes 0x0b and 0x4b. Label evidence and report pseudocode
   use the corrected polarity.
2. **Bank-1 result base.** The bank-1 harvest writes AN12 to 0xffff9efc (offset +0x18
   from 0xffff9ee4), not to 0xffff9ef4; the copy words at 0x6d4e…0x6d60 start at
   ADDR23H and walk down, and the destination follows `0xffff9ee4 + 2 × AN`.
3. **Register column for AN18/AN19.** 0xfffff82c/0xfffff82e (bank-1 offset rule), not
   the bank-0 arithmetic a first pass applied.
4. **Pedal/plate channel naming.** The emulator guide listed AN4/AN5 as throttle
   plate; they are the accelerator-pedal tracks, and the plate is AN18/AN19. Corrected
   in [`docs/architecture/emulator-re-guide.md`](../../../../architecture/emulator-re-guide.md).
5. **Alias width.** `adc_read_ect_iat_group` (0x6cdc) names two channels but the body
   refreshes the whole bank-2 group; kept as-is for continuity and noted in the report.

## D. Dead state

- `0xffff9ee0`/`e1`/`e2` are bumped every pass and read nowhere.
- `0xffff9f2a`/`0xffff9f2d`/`0xffff9f30` are cleared by the sweep and by every
  harvest and written non-zero nowhere, so 0x6a28 always returns 0 and the 0xDC
  record it feeds in 0xa3ac never fires.
- `0xffff9f29`, `0xffff9f2c`, `0xffff9f2f` are base pointers only (+1/+4/+7
  displacements reach the flag and code bytes).

## E. Where neighbouring behaviour stops

The pedal-to-demand transform, plate limp substitution and learned-zero handling in
0x18f60/0x1933a live in the throttle subsystem; the knock algorithm, the lambda
conversion and the tank-pressure leak model live in their own reports. The front end
in this report ends where a scaled value or a fault flag leaves the acquisition
chain.
