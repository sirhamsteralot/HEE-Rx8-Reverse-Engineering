/* [ADDITIONAL SOURCE REVIEW]
 * ftp_adc_to_volts [high]: Fuel tank pressure ADC scale: 0xffffcfa4 = 0xffff9ef6 >> 6 (10-bit, AN9 raw from the 0x6884 sweep ADDR9H -> 0xffff9ee4+18), 0xffffcfa0 = cfa4 * 0.0048828125 (f32 0x3ba00000 @pool 0x4e894 = 5/1024 per count; the >>6 is three shlr2 at 0x4e810-0x4e814); called from 0x38e12.
 * RAM 0xffff9ef6 adc_an9_raw (u16): AN9 raw ADC result: 0x6884 sweep copies ADDR9H -> 0xffff9ee4+18 = 0xffff9ef6; consumed by 0x4e802 as the fuel-tank-pressure input (>>6, *0.0048828125 = 5/1024). Wiring of AN9 is not documented in pcm_connections.tsv - inferred from dataflow.
 * RAM 0xffffcfa0 ftp_tank_pressure_volts (float): Tank-pressure (FTP) volts from AN9 (cell 0xffff9ef6), written by 0x4e802 ftp_adc_to_volts (pool 0x4e890); counts at 0xffffcfa4; read by 0x4f444.
 */
/* ROM address: 0x0004e802; body bytes: 38; decompiled */

void ftp_adc_to_volts(void)

{
  DAT_ffffcfa4 = adc_an9_raw_ffff9ef6 >> 6;
  ftp_tank_pressure_volts_ffffcfa0 = rx8_decode_u16_affine(0x3ba00000,0,DAT_ffffcfa4);
  return;
}


