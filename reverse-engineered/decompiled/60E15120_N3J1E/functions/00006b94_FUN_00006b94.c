/* [ADDITIONAL SOURCE REVIEW]
 * adc_bank0_result_harvest [high]: Bank-0 harvest of the staged scan: returns at once when 0xffff9f2b == 0, otherwise copies the group's ADDR words into 0xffff9ee4 + 2*AN (code 0xC -> AN11..AN8, 8 -> AN7..AN4, 4 -> AN3..AN1, 1 -> AN0; source words 0x6c16-0x6c28, destination base long pool 0x6c48 = 0xffff9ee4), then clears 0xffff9f29 and 0xffff9f2a. Called from 0x6a4c (bsr at 0x6a54). Emulator: code 0xC with AN0..AN11 = 0x1000..0x100b landed in 0xffff9ee4..0xffff9efa.
 */
/* ROM address: 0x00006b94; body bytes: 128; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006b94 (76 bytes). Names prefixed ref_
   are inherited hypotheses.
   
   [WIRING REVIEW 2026-09-08]
   Firmware fact: alternate ADC acquisition also writes RAM 0xffff9ef0 from register 0xfffff80c.
   Candidate APV input; the hardware diagram does not itself assign ADC channels. */

uint adc_bank0_result_harvest(void)

{
  uint uVar1;
  uint uVar2;
  
  if (adc_bank0_group_code_ffff9f2b == 0) {
    return 0;
  }
  uVar1 = (uint)adc_bank0_group_code_ffff9f2b;
  if (uVar1 == 0xc) {
    DAT_ffff9efa = ADDR11H_B;
    knock_sensor_adc_raw_ffff9ef8 = ADDR10H_B;
    adc_an9_raw_ffff9ef6 = ADDR9H_B;
    adc_an8_raw_ffff9ef4 = ADDR8H_B;
LAB_00006be0:
    DAT_ffff9ef2 = ADDR7H_B;
    adc6_raw_apv_position_ffff9ef0 = ADDR6H_B;
    adc_an5_pedal_raw_ffff9eee = ADDR5H_B;
    adc_an4_pedal_raw_ffff9eec = ADDR4H_B;
  }
  else {
    if (uVar1 == 8) goto LAB_00006be0;
    if (uVar1 != 4) {
      uVar2 = 1;
      if (uVar1 != 1) {
        DAT_ffff9f29 = 0;
        adc_group0_stuck_flag_ffff9f2a = 0;
        return uVar1;
      }
      goto LAB_00006c0a;
    }
  }
  maf_adc_raw_ffff9eea = ADDR3H_B;
  DAT_ffff9ee8 = ADDR2H_B;
  DAT_ffff9ee6 = ADDR1H_B;
  uVar2 = (uint)DAT_ffff9ee6;
LAB_00006c0a:
  adc_result_array_base_ffff9ee4 = ADDR0H_B;
  adc_group0_stuck_flag_ffff9f2a = 0;
  DAT_ffff9f29 = 0;
  return uVar2;
}


