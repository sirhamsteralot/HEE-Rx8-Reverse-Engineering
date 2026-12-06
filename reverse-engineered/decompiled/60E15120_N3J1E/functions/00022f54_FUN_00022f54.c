/* [ADDITIONAL SOURCE REVIEW]
 * power_latch_init_batch [medium]: Init batch called from the 0x1102a start-up fan-out (callgraph 0x1102a->0x22f54): jsr 0x48670, 0x47570, 0x48538, 0x228d4, 0x23188, then relay_hold_output_pd11 0x251d0 (callgraph 0x22f54->0x251d0), then 0x25216. First drive of the PD11 relay-hold output at init.
 */
/* ROM address: 0x00022f54; body bytes: 44; decompiled */

void candidate_power_latch_init_batch(void)

{
  FUN_00048670();
  FUN_00047570();
  FUN_00048538();
  FUN_000228d4();
  FUN_00023188();
  relay_hold_output_pd11();
  FUN_00025216();
  return;
}


