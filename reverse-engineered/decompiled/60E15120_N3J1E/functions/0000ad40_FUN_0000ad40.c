/* [CROSS-ECU / RX8DEFS REVIEW]
 * Descriptor 0x000697ec: Lambda Sensor Scaling (RX8Defs data pointer, axes and dimensions match).
 */
/* [ADDITIONAL SOURCE REVIEW]
 * an12_lambda_raw_process [medium]: Reads AN12 cell 0xffff9efc (pool 0xae88), clamps vs 0xffffa1f8 +/- 0x41 -> 0xffffa1e0 (pool 0xae7c) = raw x (-0.625) x 5/65536 + 1.75, filters (k=0.3439) -> 0xffffa1d0, scales via tbl_ 0x697ec -> 0xffffa1cc (pool 0xae80 = 0xffffa207 region); called from 0xacfc via pool 0x6520 at 0x6406; gated by the AN11/AN23 correlation ratio >= 15233.0. PID 0x1153 / 0x0034. Resolves the unconsumed-AN12 gap; front wideband O2, terminals 2B/2C (candidate, D2).
 * RAM 0xffff9efc adc_an12_raw (uint16): AN12 result cell (ADDR12H_B 0xfffff820); consumed by 0xad40 an12_lambda_raw_process. Previously listed as unconsumed - corrected.
 * RAM 0xffffa1e0 an12_lambda_raw_clamped (float): Clamped/scaled AN12 raw -> 0xffffa1e0 (pool 0xae7c) in 0xad40; intermediate 0xffffa1d0 (filtered), final 0xffffa1cc (tbl_ 0x697ec).
 */
/* ROM address: 0x0000ad40; body bytes: 316; decompiled_with_warnings */

/* WARNING: Removing unreachable block (ram,0x0000ae28) */
/* Unique exact-byte match to related 60E0FC00 function at 0000ad40 (316 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_an12_lambda_raw_process(void)

{
  float fVar1;
  float arg3;
  ushort local_20;
  
  arg3 = 0.0;
  if (3 < DAT_ffffa207) {
    local_20 = adc_an12_raw_ffff9efc;
    if (DAT_ffffa1f8 + 0x41 < (uint)adc_an12_raw_ffff9efc) {
      local_20 = DAT_ffffa1f8 + 0x41;
    }
    if ((int)(uint)local_20 < (int)(DAT_ffffa1f8 - 0x41)) {
      local_20 = DAT_ffffa1f8 - 0x41;
    }
    DAT_ffffa1f8 = local_20;
    an12_lambda_raw_clamped_ffffa1e0 = (float)local_20 * -0.625 * 7.6293945e-05 + 1.75;
    if (((DAT_ffffa208 < 0x14) && (DAT_ffffa203 == '\x01')) && (15233.0 <= adc_pair_ratio_raw_ffffa1d8)) {
      DAT_ffffa208 = DAT_ffffa208 + 1;
      DAT_ffffa1f4 = DAT_ffffa1f4 + an12_lambda_raw_clamped_ffffa1e0;
      fVar1 = rx8_clamp_float(DAT_ffffa1f4 / ((float)DAT_ffffa208 + 1.0),0.0,0.0);
      ref_updateMemoryAtAddress_float_VAL_ADDR(fVar1,&DAT_ffff8030);
    }
  }
  fVar1 = (float)ref_readValue_float_DEFAULTVAL_ADDRESS(arg3,&DAT_ffff8030);
  DAT_ffffa1d0 = rx8_first_order_filter(an12_lambda_raw_clamped_ffffa1e0 - fVar1,DAT_ffffa1d0,0.3439,arg3);
  DAT_ffffa1cc = lookup_2d_descriptor_scaled(DAT_ffffa1d0,&tbl_lambda_sensor_scaling_000697ec);
  return;
}


