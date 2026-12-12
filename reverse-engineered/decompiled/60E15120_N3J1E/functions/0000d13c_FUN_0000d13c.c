/* [ADDITIONAL SOURCE REVIEW]
 * an26_baro_kpa_calc [medium]: Reads AN26 cell 0xffff9f18 (pool 0xd1b0), converts to kPa 0xffffa3dc = V x 25.325 + 0.0182 (pools 0xd1b4 = 0xffffa3e2, 0xd1bc = 0x2510, data 0x6c170) and fault flag 0xffffa3e0, window check -> 0xffffad14 (0xd144). Matches the baro chain of load_fueling_report. PID 0x16b3 / 0x0033. Terminals 5S/4K (candidate, D2).
 * RAM 0xffff9f18 adc_an26_raw (uint16): AN26 result cell (ADDR26H_B 0xfffff844); consumed by 0xd13c an26_baro_kpa_calc and 0x1ad3c an26_volts_to_ad10. Previously listed as unconsumed - corrected.
 * RAM 0xffffa3dc baro_pressure_kpa (float): Baro pressure kPa = V x 25.325 + 0.0182 from AN26, written by 0xd13c; fault flag 0xffffa3e0, window cell 0xffffad14.
 */
/* ROM address: 0x0000d13c; body bytes: 8; decompiled */

undefined4 candidate_an26_baro_kpa_calc(void)

{
  undefined4 uVar1;
  float fVar2;
  
  DAT_ffffa3e2 = adc_an26_raw_ffff9f18;
  DAT_ffffa3e2 = rx8_blend_s32_u16_weight_over_256(adc_an26_raw_ffff9f18,adc_an26_raw_ffff9f18,0x100);
  fVar2 = (float)rx8_decode_u16_affine(0x38a00000,0,(int)(short)DAT_ffffa3e2);
  baro_pressure_kpa_ffffa3dc = fVar2 * 25.325 + 0.0182;
  if (DAT_ffffa3e2 < 0xf5c3) {
    if (0xa3c < DAT_ffffa3e2) {
      DAT_ffffa3e0 = 0;
      return 0xa3d;
    }
    uVar1 = 2;
  }
  else {
    uVar1 = 1;
  }
  DAT_ffffa3e0 = (char)uVar1;
  return uVar1;
}


