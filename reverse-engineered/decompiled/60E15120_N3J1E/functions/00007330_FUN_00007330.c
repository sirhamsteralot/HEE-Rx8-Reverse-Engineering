/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffff9f00 adc_an14_battery_raw (uint16): ADDR14 result word (0xfffff824) latched by the acquisition front end; 0x7330 / 0x7338 blit it through 0xffff9f6c into 0xffff9f68 = raw / 65536 * 20.0 V (long pools 0x738c = 65536.0, 0x6c14c = 20.0). Emulator: 0x8000 -> 10.0 V.
 */
/* ROM address: 0x00007330; body bytes: 8; decompiled */

undefined4 * FUN_00007330(void)

{
  adc_battery_blend_ffff9f6c = adc_an14_battery_raw_ffff9f00;
  adc_battery_blend_ffff9f6c = rx8_blend_s32_u16_weight_over_256(adc_an14_battery_raw_ffff9f00,adc_an14_battery_raw_ffff9f00,0x100);
  adc_battery_volts_ffff9f68 = ((float)adc_battery_blend_ffff9f6c / 65536.0) * 20.0;
  return &DAT_0000738c;
}


