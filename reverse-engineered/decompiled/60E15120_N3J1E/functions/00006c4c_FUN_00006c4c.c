/* [ADDITIONAL SOURCE REVIEW]
 * adc_bank1_result_harvest [high]: Bank-1 harvest of the staged scan: group code from 0xffff9f2e, copies ADDR23..ADDR12 into 0xffff9ee4 + 2*AN (AN12 = 0xffff9efc .. AN23 = 0xffff9f12; source words 0x6d4e-0x6d60), then clears 0xffff9f2c and 0xffff9f2d. Destination base long pool 0x6d74 = 0xffff9ee4, state base 0x6d70 = 0xffff9f2c. Called from 0x6a4c (bsr at 0x6a58). Emulator: code 0xC with AN12..AN23 = 0x100c..0x1017 landed in 0xffff9efc..0xffff9f12.
 */
/* ROM address: 0x00006c4c; body bytes: 116; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006c4c (116 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint adc_bank1_result_harvest(void)

{
  uint uVar1;
  
  if (adc_bank1_group_code_ffff9f2e == 0) {
    return 0;
  }
  uVar1 = (uint)adc_bank1_group_code_ffff9f2e;
  if (uVar1 == 0xc) {
    DAT_ffff9f12 = ADDR23H_B;
    DAT_ffff9f10 = ADDR22H_B;
    adc_an21_knock_reference_raw_ffff9f0e = ADDR21H_B;
    DAT_ffff9f0c = ADDR20H_B;
LAB_00006ca0:
    adc_an19_plate_tp2_raw_ffff9f0a = ADDR19H_B;
    adc_an18_plate_tp1_raw_ffff9f08 = ADDR18H_B;
    DAT_ffff9f06 = ADDR17H_B;
    DAT_ffff9f04 = ADDR16H_B;
  }
  else {
    if (uVar1 == 8) goto LAB_00006ca0;
    if (uVar1 != 4) {
      if (uVar1 != 1) {
        DAT_ffff9f2c = 0;
        adc_group1_stuck_flag_ffff9f2d = 0;
        return uVar1;
      }
      goto LAB_00006cd2;
    }
  }
  DAT_ffff9f02 = ADDR15H_B;
  adc_an14_battery_raw_ffff9f00 = ADDR14H_B;
  DAT_ffff9efe = ADDR13H_B;
LAB_00006cd2:
  adc_an12_raw_ffff9efc = ADDR12H_B;
  adc_group1_stuck_flag_ffff9f2d = 0;
  DAT_ffff9f2c = 0;
  return (int)adc_an12_raw_ffff9efc;
}


