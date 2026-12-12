/* [ADDITIONAL SOURCE REVIEW]
 * cruise_switch_volts_read [high]: Inherited ref_ label ref_calculateCruiseControlSwitchVolt. Reads AN27 cell 0xffff9f1a (pool 0x2beec), scales raw x 5/65536 (via 0x24c0, pool 0x2bef4) -> f32 0xffffbc30 (pool 0x2bedc); fault path 0x8664 (pool 0x2bede), switch-code chain 0x3dc70 (pool 0x2bef8); read by 0x2be28/0x2be50 and 0x2e2cc; PID 0xa216 (handler 0x5705c). Terminal 5V cruise control switch (D2).
 * RAM 0xffff9f1a adc_an27_raw (uint16): AN27 result cell (ADDR27H_B 0xfffff846); consumed by 0x2be18 cruise_switch_volts_read -> 0xffffbc30. Previously listed as unconsumed - corrected.
 */
/* ROM address: 0x0002be18; body bytes: 24; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002c5d0 (24 bytes). Names prefixed ref_
   are inherited hypotheses. */

void cruise_switch_volts_read(void)

{
  inferred_ram_bc30_ffffbc30_ffffbc30 = rx8_decode_u16_affine(0x38a00000,0,(int)adc_an27_raw_ffff9f1a);
  return;
}


