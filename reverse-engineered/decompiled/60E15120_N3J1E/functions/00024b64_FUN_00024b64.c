/* [ADDITIONAL SOURCE REVIEW]
 * expander_ch1_bit0_switch_read [medium]: Reads ch1 latch 0xffff9ecd (pool 0x24c4a region), tst 0x1 at 0x24b6e, stores NOT bit0 to 0xffffb53b (also at 0x24b8c). Emulator: bit0=1 -> 0xffffb53b=0. Vehicle-side signal unidentified.
 */
/* ROM address: 0x00024b64; body bytes: 40; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000253ec (40 bytes). Names prefixed ref_
   are inherited hypotheses. */

bool candidate_expander_ch1_bit0_switch_read(void)

{
  inferred_ram_b53b_ffffb53b_ffffb53b = (vehicle_inputs_expander_ch1_latch_ffff9ecd & 1) == 0;
  return inferred_ram_b53b_ffffb53b_ffffb53b;
}


