/* [ADDITIONAL SOURCE REVIEW]
 * adc_read_ect_iat_group [high]: was ref_readADCs_coolantTempInHere__. Reads ADDR24H-ADDR31H into 0xffff9f14-0xffff9f22 when DAT_ffff9f31 selects the group (ECT ADDR28H -> 0xffff9f1c, IAT ADDR29H -> 0xffff9f1e per fueling labels). | promoted to high (data/labels/60E15120_N3J1E/os_scheduler_can_ivt_labels.json/function_aliases)
 * RAM 0xffff9f1c adc_an28_ect_raw (uint16): ADDR28 result word (0xfffff848); the bank-2 harvest 0x6cdc writes it, 0x73a0 converts it through tbl 0x6977c into coolant_temperature_ffff9f70 with range fault 0xffff9f74 (< 0x9ff -> 2, >= 0xfd00 -> 1).
 * RAM 0xffff9f1e adc_an29_iat_raw (uint16): ADDR29 result word (0xfffff84a); the bank-2 harvest 0x6cdc writes it, 0x7298 converts it through tbl 0x69824 into intake_air_temperature_ffff9f60 with range fault 0xffff9f64 (< 0x51e -> 2, >= 0xf6c9 -> 1).
 * RAM 0xffff9f31 adc_bank2_group_code (uint8): Bank-2 group code written by 0x6a4c (8 on the 12-channel pass, 0 otherwise) and consumed by the harvest 0x6cdc and the scan start 0x6ec4.
 */
/* ROM address: 0x00006cdc; body bytes: 114; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006cdc (114 bytes). Names prefixed ref_
   are inherited hypotheses. */

char adc_read_ect_iat_group(void)

{
  char cVar1;
  
  if (adc_bank2_group_code_ffff9f31 == '\0') {
    return '\0';
  }
  if (adc_bank2_group_code_ffff9f31 == '\b') {
    DAT_ffff9f22 = ADDR31H_B;
    DAT_ffff9f20 = ADDR30H_B;
    adc_an29_iat_raw_ffff9f1e = ADDR29H_B;
    adc_an28_ect_raw_ffff9f1c = ADDR28H_B;
  }
  else if (adc_bank2_group_code_ffff9f31 != '\x04') {
    cVar1 = '\x01';
    if (adc_bank2_group_code_ffff9f31 != '\x01') {
      DAT_ffff9f2f = 0;
      adc_group2_stuck_flag_ffff9f30 = 0;
      return adc_bank2_group_code_ffff9f31;
    }
    goto LAB_00006d42;
  }
  adc_an27_raw_ffff9f1a = ADDR27H_B;
  adc_an26_raw_ffff9f18 = ADDR26H_B;
  cVar1 = '2';
  adc_an25_raw_ffff9f16 = ADDR25H_B;
LAB_00006d42:
  DAT_ffff9f14 = ADDR24H_B;
  adc_group2_stuck_flag_ffff9f30 = 0;
  DAT_ffff9f2f = 0;
  return cVar1;
}


