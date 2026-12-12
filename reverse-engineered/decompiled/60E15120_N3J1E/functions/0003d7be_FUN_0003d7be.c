/* [ADDITIONAL SOURCE REVIEW]
 * expander_ch2_bit2_switch_read [medium]: Reads ch2 latch 0xffff9ece, tst 0x4 at 0x3d7c6, stores bit2 DIRECT (not inverted) to 0xffffc637 (pool 0x3d8b8). Emulator: bit2=1 -> 0xffffc637=1. Called from evap_pressure_frontend_batch 0x38e1c.
 */
/* ROM address: 0x0003d7be; body bytes: 32; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003dd46 (32 bytes). Names prefixed ref_
   are inherited hypotheses. */

bool candidate_expander_ch2_bit2_switch_read(void)

{
  bool bVar1;
  
  bVar1 = (vehicle_inputs_expander_ch2_latch_ffff9ece & 4) == 0;
  DAT_ffffc637 = !bVar1;
  return bVar1;
}


