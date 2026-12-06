/* [ADDITIONAL SOURCE REVIEW]
 * adc_external_trigger_arm [high]: Arms a hardware-triggered conversion on banks 0 and 1; the argument selects the ADCSR0 value (0x0b when r4 == 0, 0x0a when r4 != 0 - tst r4,r4 at 0x6f16 with bf/s to the 0x0a path at 0x6f5a; immediates 0xe30b / 0xe20a) and ADCSR1 follows as 0x4b / 0x4a (0xe34b / 0xe24a). ADCR0 and ADCR1 get bit 7 (external-trigger enable) through (x & 0xaf) | 0x80, and the trigger bytes 0xfffff72e (the only occurrence of that literal in the ROM, pool 0x6fa2) and 0xfffff76e (= 0xfffff72e + 0x40) are ORed with 0x80; the pass then sets 0xffff9f27 = 1 so the bank-1 end-of-conversion body runs 0xb1da. Caller 0xb0a6 (long pool 0xb170). Emulator: arm(0) -> ADCSR0 0x0b, ADCSR1 0x4b, ADCR0/ADCR1 0x80, both trigger bytes 0x80, 0xffff9f27 = 1; arm(1) -> 0x0a / 0x4a.
 */
/* ROM address: 0x00006f16; body bytes: 136; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006f16 (136 bytes). Names prefixed ref_
   are inherited hypotheses. */

void adc_external_trigger_arm(int param_1)

{
  byte bVar1;
  
  if (param_1 == 0) {
    bVar1 = ADCR0_B;
    ADCR0_B = bVar1 & 0xdf;
    ADCSR0_B = 0xb;
    bVar1 = ADTRG0_B;
    ADTRG0_B = bVar1 & 0x7f | 0x80;
    bVar1 = ADCR0_B;
    ADCR0_B = bVar1 & 0xaf | 0x80;
    bVar1 = ADCR1_B;
    ADCR1_B = bVar1 & 0xdf;
    ADCSR1_B = 0x4b;
  }
  else {
    bVar1 = ADCR0_B;
    ADCR0_B = bVar1 & 0xdf;
    ADCSR0_B = 10;
    bVar1 = ADTRG0_B;
    ADTRG0_B = bVar1 & 0x7f | 0x80;
    bVar1 = ADCR0_B;
    ADCR0_B = bVar1 & 0xaf | 0x80;
    bVar1 = ADCR1_B;
    ADCR1_B = bVar1 & 0xdf;
    ADCSR1_B = 0x4a;
  }
  bVar1 = ADTRGR1_B;
  ADTRGR1_B = bVar1 & 0x7f | 0x80;
  bVar1 = ADCR1_B;
  ADCR1_B = bVar1 & 0xaf | 0x80;
  adc_external_trigger_armed_ffff9f27 = 1;
  return;
}


