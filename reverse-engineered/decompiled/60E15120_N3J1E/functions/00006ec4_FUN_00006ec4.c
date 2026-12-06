/* [ADDITIONAL SOURCE REVIEW]
 * adc_bank2_scan_start [high]: Bank-2 scan start, group code from 0xffff9f31: ADCSR2 0xfffff858 = 0x2b (code 8, all eight bank-2 channels) / 0x1b (4) / 0x18 (1) - immediates 0xe22b / 0xe31b / 0xe218, ADCSR2 address pool 0x6f9e = 0xf858, code base long pool 0x6fa8 = 0xffff9f2f, ADCR2 bracketed like the other banks. Tail-reached from 0x6a4c (bra at 0x6b4e). Emulator read-back: 0x2b / 0x1b / 0x18.
 */
/* ROM address: 0x00006ec4; body bytes: 82; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006ec4 (82 bytes). Names prefixed ref_
   are inherited hypotheses. */

byte adc_bank2_scan_start(void)

{
  byte bVar1;
  undefined1 uVar2;
  
  if (adc_bank2_group_code_ffff9f31 == 8) {
    bVar1 = ADCR2_B;
    ADCR2_B = bVar1 & 0xdf;
    uVar2 = 0x2b;
  }
  else {
    if (adc_bank2_group_code_ffff9f31 == 4) {
      bVar1 = ADCR2_B;
      ADCR2_B = bVar1 & 0xdf;
      ADCSR2_B = 0x1b;
      goto LAB_00006f0a;
    }
    if (adc_bank2_group_code_ffff9f31 != 1) {
      return adc_bank2_group_code_ffff9f31;
    }
    bVar1 = ADCR2_B;
    ADCR2_B = bVar1 & 0xdf;
    uVar2 = 0x18;
  }
  ADCSR2_B = uVar2;
LAB_00006f0a:
  bVar1 = ADCR2_B;
  bVar1 = bVar1 & 0x2f | 0x20;
  ADCR2_B = bVar1;
  return bVar1;
}


