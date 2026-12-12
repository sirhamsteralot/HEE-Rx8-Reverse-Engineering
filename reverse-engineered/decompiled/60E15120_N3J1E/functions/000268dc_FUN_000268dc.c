/* [ADDITIONAL SOURCE REVIEW]
 * an8_volts_scaling [medium]: Reads AN8 cell 0xffff9ef4 (pool 0x26924), scales raw x 20/65536 (f32 pool 0x26928 = 0x39a00000 via rx8_decode_u16_affine 0x24c0) and stores f32 to 0xffffb650 (pool 0x26918) and 0xffffb654 (pool 0x2691a); also touches 0xffffb58c (pool 0x2691c) and calls 0x74d34 (pool 0x26930). Consumers: charging/overvoltage DTC timers 0x257b4/0x2590a/0x25a3c/0x2635c; PID 0x16e9 reads 0xffffb654 (handler 0x56fe6). Emulator sweep verified. Resolves the sensor report's unconsumed-AN8 gap; vehicle-side 'generator output #2' meaning is terminal 2T (candidate, D2).
 * RAM 0xffff9ef4 adc_an8_raw (uint16): AN8 result cell (ADDR8H_B 0xfffff810); consumed by 0x268dc an8_volts_scaling -> 0xffffb650/b654. Previously listed as unconsumed in the sensor report - corrected.
 * RAM 0xffffb650 an8_volts_a (float): f32 volts from AN8 written by 0x268dc (pool 0x26918); second copy at 0xffffb654 (existing inferred_ram_b654).
 */
/* ROM address: 0x000268dc; body bytes: 28; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00027200 (28 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_an8_volts_scaling(void)

{
  an8_volts_a_ffffb650 = rx8_decode_u16_affine(0x39a00000,0,(int)adc_an8_raw_ffff9ef4);
  inferred_ram_b654_ffffb654_ffffb654 = an8_volts_a_ffffb650;
  return;
}


