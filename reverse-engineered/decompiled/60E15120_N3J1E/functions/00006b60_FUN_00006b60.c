/* [ADDITIONAL SOURCE REVIEW]
 * adc_bank1_eoc_pair_service [high]: Bank-1 end-of-conversion body, reached only from vector 194: IVT slot 0x7ff58 = 0x2f50, trampoline calls 0x3238 (context save) and tail-jumps 0x5cfe, which clears ADF (ADCSR1 0xfffff838, word pool 0x5d50) and jumps through long pool 0x5d68 = 0x6b60. If 0xffff9f27 (external trigger armed) != 0 -> jsr 0xb1da (re-sample of the AN23/AN11 pair into 0xffffa1fc / 0xffffa200, sets 0xffffa202) and then 0xffff9f27 = 0; else if 0xffff9f25 (ISR mode) == 1 -> tail jmp 0xb0a6 (ADDR23 / ADDR11 samples into 0xffffa1fa / 0xffffa1fe); else return.
 * RAM 0xffff9f27 adc_external_trigger_armed (uint8): Set to 1 by 0x6f16 when a hardware-triggered conversion is armed, cleared by 0x6a4c before starting bank 1 and by 0x6b60 after the bank-1 end-of-conversion ran 0xb1da; selects which pair sampler the interrupt body runs.
 */
/* ROM address: 0x00006b60; body bytes: 48; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006b60 (48 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint adc_bank1_eoc_pair_service(void)

{
  uint uVar1;
  
  if (adc_external_trigger_armed_ffff9f27 == '\0') {
    uVar1 = (uint)adc_bank1_isr_mode_ffff9f25;
    if (uVar1 == 1) {
      uVar1 = candidate_an11_an23_pair_read_alt();
      return uVar1;
    }
  }
  else {
    uVar1 = candidate_an11_an23_pair_read();
    adc_external_trigger_armed_ffff9f27 = '\0';
  }
  return uVar1;
}


