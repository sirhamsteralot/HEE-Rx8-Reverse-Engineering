/* [ADDITIONAL SOURCE REVIEW]
 * expander_ch1_bit6_switch_read [medium]: Reads ch1 latch 0xffff9ecd, tst 0x40 at 0x3209c, stores NOT bit6 to 0xffffbf9c (pool 0x320b4). Emulator: bit6=1 -> 0xffffbf9c=0. Called from FUN_00019640 / FUN_00019ae8 batches.
 */
/* ROM address: 0x00032094; body bytes: 32; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003253c (32 bytes). Names prefixed ref_
   are inherited hypotheses. */

bool candidate_expander_ch1_bit6_switch_read(void)

{
  inferred_ram_bf9c_ffffbf9c_ffffbf9c = (vehicle_inputs_expander_ch1_latch_ffff9ecd & 0x40) == 0;
  return inferred_ram_bf9c_ffffbf9c_ffffbf9c;
}


