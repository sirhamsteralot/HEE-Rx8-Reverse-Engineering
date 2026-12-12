/* [ADDITIONAL SOURCE REVIEW]
 * pcm_board_temp_adc_to_volts [high]: Inherited ref_ label ref_pcmBoardTempADCtoVolts. 24-byte body (ROM-verified): pool 0x3ebd8 = f32 0x38a00000 (5/65536) -> fr4; pool 0x3ebdc = 0xffff9f16 (AN25 cell); jsr rx8_decode_u16_affine 0x24c0 (pool 0x3ebe0) with mov.w @r4,r4 in the delay slot -> fr0 = raw x 5/65536; pool 0x3ebd4 = w16 0xc6ac sign-extends to 0xffffc6ac; fmov.s fr0,@r2 in the rts delay slot. Sole writer of 0xffffc6ac. Emulator bit-exact: 0x0000->0.0, 0x8000->2.5, 0xffff->4.99992371. Callers 0x19720 (FUN_00019640, pool 0x198c8) and 0x19d7c (FUN_00019d24, pool 0x19e94, under dtc_fault_service_batch 0x118d0 <- task[13] 0x65b2).
 * RAM 0xffff9f16 adc_an25_raw (uint16): AN25 result cell (ADDR25H_B 0xfffff842); consumed by 0x3ebbc pcm_board_temp_adc_to_volts -> f32 0xffffc6ac; UDS PID 0x1782 round-trips this raw code.
 */
/* ROM address: 0x0003ebbc; body bytes: 24; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003f158 (24 bytes). Names prefixed ref_
   are inherited hypotheses. */

void pcm_board_temp_adc_to_volts(void)

{
  inferred_ram_c6ac_ffffc6ac_ffffc6ac = rx8_decode_u16_affine(0x38a00000,0,(int)adc_an25_raw_ffff9f16);
  return;
}


