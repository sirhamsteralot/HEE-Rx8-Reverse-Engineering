/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffff9f68 adc_battery_volts (float): Battery voltage = 0xffff9f6c / 65536.0 * 20.0 (long pools 0x738c, 0x6c14c); written by 0x7330 and 0x7338. Emulator: AN14 0x8000 -> 10.0 V.
 * RAM 0xffff9f6c adc_battery_blend (uint16): Battery blend cell: 0x7330 stores the AN14 word here and blends it toward 0xffff9f00 with weight 0x100; 0x7338 blends it again before scaling.
 */
/* ROM address: 0x00007338; body bytes: 66; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00007338 (66 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined4 * ref_readECMVoltage__(void)

{
  adc_battery_blend_ffff9f6c = rx8_blend_s32_u16_weight_over_256(adc_an14_battery_raw_ffff9f00,adc_battery_blend_ffff9f6c,0x100);
  adc_battery_volts_ffff9f68 = ((float)adc_battery_blend_ffff9f6c / 65536.0) * 20.0;
  return &DAT_0000738c;
}


