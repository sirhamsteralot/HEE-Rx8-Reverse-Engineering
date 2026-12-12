/* [ADDITIONAL SOURCE REVIEW]
 * adc_scan_sweep_all_channels [high]: was ref_sensorADCRead. Starts ADCSR0/1/2 scans, ADST via ADCR 0x20, busy-waits ADCSR bit7 (ADF), then copies ADDR0H..ADDR31H into 0xffff9ee4..0xffff9f22 (maf ADDR3H -> 0xffff9eea, apv ADDR6H -> 0xffff9ef0, knock ADDR10H -> 0xffff9ef8). Emulator: harness.call(0x6884) landed scripted channels in those RAM cells.
 * RAM 0xffff9ee4 adc_result_array_base (uint16): Base of the 32-channel result array (ANn -> 0xffff9ee4 + 2n, cells 0xffff9ee4..0xffff9f22), latched by the sweep 0x6884 (dest base pool 0x6a1c) and the harvests 0x6b94/0x6c4c/0x6cdc; also used as base+offset by consumers (pools 0x6a1c, 0x6c48, 0x6d74, 0x9604, 0xb4b8, 0x1b11c, 0x35968).
 */
/* ROM address: 0x00006884; body bytes: 350; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006884 (350 bytes). Names prefixed ref_
   are inherited hypotheses.
   
   [WIRING REVIEW 2026-09-08]
   Firmware fact: ADC sample at 0xfffff80c (reference register label ADDR6H_B; inspect mov.w width)
   is copied to RAM 0xffff9ef0. Candidate APV feedback chain, via 0x43a86. Harness APV signal is PCM
   3B (13Electrical.pdf p16); MCU-to-connector link is not electrically verified. */

void adc_scan_sweep_all_channels(void)

{
  byte bVar1;
  
  bVar1 = ADCR0_B;
  ADCR0_B = bVar1 & 0xdf;
  ADCSR0_B = 0x33;
  bVar1 = ADCR0_B;
  ADCR0_B = bVar1 & 0x2f | 0x20;
  bVar1 = ADCR1_B;
  ADCR1_B = bVar1 & 0xdf;
  ADCSR1_B = 0x33;
  bVar1 = ADCR1_B;
  ADCR1_B = bVar1 & 0x2f | 0x20;
  bVar1 = ADCR2_B;
  ADCR2_B = bVar1 & 0xdf;
  ADCSR2_B = 0x2b;
  bVar1 = ADCR2_B;
  ADCR2_B = bVar1 & 0x2f | 0x20;
  adc_external_trigger_armed_ffff9f27 = 0;
  adc_bank_bump_level_ffff9f28 = 0xff;
  adc_group0_stuck_flag_ffff9f2a = 0;
  adc_group1_stuck_flag_ffff9f2d = 0;
  adc_group2_stuck_flag_ffff9f30 = 0;
  do {
    bVar1 = ADCSR0_B;
  } while ((bVar1 & 0x80) == 0);
  do {
    bVar1 = ADCSR1_B;
  } while ((bVar1 & 0x80) == 0);
  do {
    bVar1 = ADCSR2_B;
  } while ((bVar1 & 0x80) == 0);
  adc_result_array_base_ffff9ee4 = ADDR0H_B;
  DAT_ffff9ee6 = ADDR1H_B;
  DAT_ffff9ee8 = ADDR2H_B;
  maf_adc_raw_ffff9eea = ADDR3H_B;
  adc_an4_pedal_raw_ffff9eec = ADDR4H_B;
  adc_an5_pedal_raw_ffff9eee = ADDR5H_B;
  adc6_raw_apv_position_ffff9ef0 = ADDR6H_B;
  DAT_ffff9ef2 = ADDR7H_B;
  adc_an8_raw_ffff9ef4 = ADDR8H_B;
  adc_an9_raw_ffff9ef6 = ADDR9H_B;
  knock_sensor_adc_raw_ffff9ef8 = ADDR10H_B;
  DAT_ffff9efa = ADDR11H_B;
  adc_an12_raw_ffff9efc = ADDR12H_B;
  DAT_ffff9efe = ADDR13H_B;
  adc_an14_battery_raw_ffff9f00 = ADDR14H_B;
  DAT_ffff9f02 = ADDR15H_B;
  DAT_ffff9f04 = ADDR16H_B;
  DAT_ffff9f06 = ADDR17H_B;
  adc_an18_plate_tp1_raw_ffff9f08 = ADDR18H_B;
  adc_an19_plate_tp2_raw_ffff9f0a = ADDR19H_B;
  DAT_ffff9f0c = ADDR20H_B;
  adc_an21_knock_reference_raw_ffff9f0e = ADDR21H_B;
  DAT_ffff9f10 = ADDR22H_B;
  DAT_ffff9f12 = ADDR23H_B;
  DAT_ffff9f14 = ADDR24H_B;
  adc_an25_raw_ffff9f16 = ADDR25H_B;
  adc_an26_raw_ffff9f18 = ADDR26H_B;
  adc_an27_raw_ffff9f1a = ADDR27H_B;
  adc_an28_ect_raw_ffff9f1c = ADDR28H_B;
  adc_an29_iat_raw_ffff9f1e = ADDR29H_B;
  DAT_ffff9f20 = ADDR30H_B;
  DAT_ffff9f22 = ADDR31H_B;
  return;
}


