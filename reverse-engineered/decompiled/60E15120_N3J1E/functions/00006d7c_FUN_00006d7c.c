/* [ADDITIONAL SOURCE REVIEW]
 * adc_bank0_scan_start [high]: Bank-0 scan start of the staged scan, group code from 0xffff9f2b: clears ADST (ADCR0 0xfffff819 &= 0xdf), writes ADCSR0 0xfffff818 = 0x33 (code 0xC, 12 channels) / 0x23 (8) / 0x13 (4) / 0x10 (1) - immediates 0xe233 / 0xe323 / 0xe213 / 0xe310, ADCSR0 address word pool 0x6e72 = 0xf818 - then sets ADST again through (ADCR0 & 0x2f) | 0x20. Called from 0x6a4c (bsr at 0x6b1a). Emulator read-back: 0x33 / 0x23 / 0x13 / 0x10.
 * RAM 0xffff9f2b adc_bank0_group_code (uint8): Bank-0 group code written by 0x6a4c (0xC / 8 / 4 / 0) and consumed by the harvest 0x6b94 and the scan start 0x6d7c; 0x6884 clears it.
 */
/* ROM address: 0x00006d7c; body bytes: 102; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006d7c (102 bytes). Names prefixed ref_
   are inherited hypotheses. */

byte adc_bank0_scan_start(void)

{
  byte bVar1;
  undefined1 uVar2;
  
  if (adc_bank0_group_code_ffff9f2b == 0xc) {
    bVar1 = ADCR0_B;
    ADCR0_B = bVar1 & 0xdf;
    uVar2 = 0x33;
  }
  else {
    if (adc_bank0_group_code_ffff9f2b == 8) {
      bVar1 = ADCR0_B;
      ADCR0_B = bVar1 & 0xdf;
      ADCSR0_B = 0x23;
      goto LAB_00006dd6;
    }
    if (adc_bank0_group_code_ffff9f2b != 4) {
      if (adc_bank0_group_code_ffff9f2b != 1) {
        return adc_bank0_group_code_ffff9f2b;
      }
      bVar1 = ADCR0_B;
      ADCR0_B = bVar1 & 0xdf;
      ADCSR0_B = 0x10;
      goto LAB_00006dd6;
    }
    bVar1 = ADCR0_B;
    ADCR0_B = bVar1 & 0xdf;
    uVar2 = 0x13;
  }
  ADCSR0_B = uVar2;
LAB_00006dd6:
  bVar1 = ADCR0_B;
  bVar1 = bVar1 & 0x2f | 0x20;
  ADCR0_B = bVar1;
  return bVar1;
}


