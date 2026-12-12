/* [ADDITIONAL SOURCE REVIEW]
 * an26_volts_to_ad10 [high]: Reads AN26 cell 0xffff9f18 (pool 0x1ad78), scales raw x 5/65536 (via 0x24c0, f32 0x38a00000) and stores f32 volts to 0xffffad10 (pool 0x1ad70) -- the sole writer of 0xffffad10, the input of the 0.2/4.8 V sanity check (P0107/P0108) whose writer the sensor report could not locate. Readers 0x3c2bc/0x3c3d4/0x556da/0x56fb0; PID 0x16b3 (handler 0x56faa). Called at 0x1968a (FUN_00019640) and 0x19d70 (FUN_00019d24).
 */
/* ROM address: 0x0001ad3c; body bytes: 24; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0001b7ec (24 bytes). Names prefixed ref_
   are inherited hypotheses. */

void an26_volts_to_ad10(void)

{
  inferred_ram_ad10_ffffad10_ffffad10 = rx8_decode_u16_affine(0x38a00000,0,(int)adc_an26_raw_ffff9f18);
  return;
}


