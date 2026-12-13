/* [ADDITIONAL SOURCE REVIEW]
 * expander_ch1_bit3_switch_read [medium]: Reads ch1 latch 0xffff9ecd, tst 0x8 at 0x31300, stores NOT bit3 to 0xffffbf3d (pool 0x31334; also 0x31318). Emulator: bit3=1 -> 0xffffbf3d=0.
 */
/* ROM address: 0x000312f8; body bytes: 32; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000317a0 (32 bytes). Names prefixed ref_
   are inherited hypotheses. */

bool candidate_expander_ch1_bit3_switch_read(void)

{
  DAT_ffffbf3d = (vehicle_inputs_expander_ch1_latch_ffff9ecd & 8) == 0;
  return DAT_ffffbf3d;
}


