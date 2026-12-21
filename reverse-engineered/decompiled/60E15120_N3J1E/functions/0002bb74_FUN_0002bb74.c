/* [ADDITIONAL SOURCE REVIEW]
 * oil_gauge_flag_force_set [medium]: 6-byte body at 0x2bb74: mov.b r3=1 -> 0xffffbc14 (pool 0x2bc04 = 0xbc14 sign-extends), rts r0=1. Called at 0x196e4 in FUN_00019640. Emulator: 0xffffbc14 = 1 after the call.
 */
/* ROM address: 0x0002bb74; body bytes: 8; decompiled */

void candidate_oil_gauge_flag_force_set(void)

{
  candidate_oil_pressure_gauge_flag_ffffbc14 = 1;
  return;
}


