/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffffc5d2 adc_volts_below_window_flag (uint8): Set to 1 when the float argument of 0x3c55e is below 0.2 V (long pool 0x7ab68), else 0 - the low half of the 5 V ratiometric sanity window. Callers 0x3c2ac and 0x3c3c4 debounce it into 0xffffc5d4 and report through ref_getFaultStatus__ 0x66a00 with slot 0xc (P0107).
 * RAM 0xffffc5d3 adc_volts_above_window_flag (uint8): Set to 1 when the float argument of 0x3c55e is above 4.8 V (long pool 0x7ab6c), else 0; debounced by the callers into 0xffffc5d5 and reported through slot 0xd (P0108).
 */
/* ROM address: 0x0003c55e; body bytes: 42; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003c992 (42 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ref_adcVoltageOutOfRangeCheck_(float param_1)

{
  adc_volts_below_window_flag_ffffc5d2 = param_1 < 0.2;
  adc_volts_above_window_flag_ffffc5d3 = 4.8 < param_1;
  return;
}


