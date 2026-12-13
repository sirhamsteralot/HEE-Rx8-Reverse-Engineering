/* [ADDITIONAL SOURCE REVIEW]
 * get_ac_switch_status [high]: A/C request switch input: 0xffffbdb8 (pool 0x2f888) = (0xffff9ecd & 4) == 0 (pool 0x2f88c; SCI0 input-expander latch byte, active-low switch on bit 2). Consumer: idle target/idle air chains and the fan decisions; also read by 0x2ebda (pool 0x2ec94).
 */
/* ROM address: 0x0002f868; body bytes: 32; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002fd20 (32 bytes). Names prefixed ref_
   are inherited hypotheses. */

bool get_ac_switch_status(void)

{
  inferred_ram_bdb8_ffffbdb8_ffffbdb8 = (vehicle_inputs_expander_ch1_latch_ffff9ecd & 4) == 0;
  return inferred_ram_bdb8_ffffbdb8_ffffbdb8;
}


