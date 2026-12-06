/* [ADDITIONAL SOURCE REVIEW]
 * adc_bank1_scan_start [high]: Bank-1 scan start, group code from 0xffff9f2e: ADCSR1 0xfffff838 = 0x33 / 0x23 / 0x13 / 0x50-variant set selected by 0xffff9f25 - normal 0x33 / 0x23 / 0x13 (immediates 0xe133 / 0xe223 / 0xe113), and with 0xffff9f25 == 1 the same ranges plus 0x40 (0x73 / 0x63 / 0x53 / 0x50, immediates 0xe173 / 0xe263 / 0xe153 / 0xe250), i.e. conversion-end interrupt enabled; ADCSR1 address pool 0x6e74 = 0xf838, code base long pool 0x6e7c = 0xffff9f2c, same ADCR1 bracket as bank0. Called from 0x6a4c under SR mask 0x90 (jsr 0x3920 ... ref_setSR 0x3934). Emulator read-back: 0x33/0x23/0x13/0x10 and 0x73/0x63/0x53/0x50.
 * RAM 0xffff9f25 adc_bank1_isr_mode (uint8): Cleared at the top of every pass by 0x6a4c and set once per fourth 12-channel pass; when 1, 0x6de2 adds 0x40 to ADCSR1 (conversion-end interrupt enabled) so the bank-1 end-of-conversion body 0x6b60 runs the AN23/AN11 pair sampler 0xb0a6.
 * RAM 0xffff9f2e adc_bank1_group_code (uint8): Bank-1 group code written by 0x6a4c (0xC / 8 / 4 / 0) and consumed by the harvest 0x6c4c and the scan start 0x6de2.
 */
/* ROM address: 0x00006de2; body bytes: 208; decompiled */

byte adc_bank1_scan_start(void)

{
  byte bVar1;
  undefined1 uVar2;
  
  if (adc_bank1_isr_mode_ffff9f25 != '\x01') {
    if (adc_bank1_group_code_ffff9f2e == 0xc) {
      bVar1 = ADCR1_B;
      ADCR1_B = bVar1 & 0xdf;
      uVar2 = 0x33;
    }
    else {
      if (adc_bank1_group_code_ffff9f2e == 8) {
        bVar1 = ADCR1_B;
        ADCR1_B = bVar1 & 0xdf;
        ADCSR1_B = 0x23;
        goto LAB_00006eb8;
      }
      if (adc_bank1_group_code_ffff9f2e != 4) {
        if (adc_bank1_group_code_ffff9f2e != 1) {
          return adc_bank1_group_code_ffff9f2e;
        }
        bVar1 = ADCR1_B;
        ADCR1_B = bVar1 & 0xdf;
        ADCSR1_B = 0x10;
        goto LAB_00006eb8;
      }
      bVar1 = ADCR1_B;
      ADCR1_B = bVar1 & 0xdf;
      uVar2 = 0x13;
    }
    ADCSR1_B = uVar2;
LAB_00006eb8:
    bVar1 = ADCR1_B;
    bVar1 = bVar1 & 0x2f | 0x20;
    ADCR1_B = bVar1;
    return bVar1;
  }
  if (adc_bank1_group_code_ffff9f2e == 0xc) {
    bVar1 = ADCR1_B;
    ADCR1_B = bVar1 & 0xdf;
    uVar2 = 0x73;
  }
  else {
    if (adc_bank1_group_code_ffff9f2e == 8) {
      bVar1 = ADCR1_B;
      ADCR1_B = bVar1 & 0xdf;
      ADCSR1_B = 99;
      goto LAB_00006e48;
    }
    if (adc_bank1_group_code_ffff9f2e != 4) {
      if (adc_bank1_group_code_ffff9f2e != 1) {
        return adc_bank1_group_code_ffff9f2e;
      }
      bVar1 = ADCR1_B;
      ADCR1_B = bVar1 & 0xdf;
      ADCSR1_B = 0x50;
      goto LAB_00006e48;
    }
    bVar1 = ADCR1_B;
    ADCR1_B = bVar1 & 0xdf;
    uVar2 = 0x53;
  }
  ADCSR1_B = uVar2;
LAB_00006e48:
  bVar1 = ADCR1_B;
  bVar1 = bVar1 & 0x2f | 0x20;
  ADCR1_B = bVar1;
  return bVar1;
}


