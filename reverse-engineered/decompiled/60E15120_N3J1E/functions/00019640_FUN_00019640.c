/* ROM address: 0x00019640; body bytes: 284; decompiled */

void FUN_00019640(void)

{
  key_input_pf15_sample();
  FUN_0000e0e4();
  FUN_00025600();
  candidate_an8_volts_scaling();
  FUN_000268f8();
  FUN_00026908();
  FUN_00032094();
  FUN_00033a58();
  FUN_00033a62();
  FUN_0000e1b0();
  FUN_00018f44();
  FUN_00019ef8();
  an26_volts_to_ad10();
  FUN_0001ad54();
  FUN_0001ad8c();
  FUN_0001a1b8();
  FUN_0001afb0();
  key_on_latch_from_pfdr_bit0();
  key_on_flag_update();
  jump_to_FUN_00049112();
  FUN_0001a686();
  ref_fuelingRealtedInitalVals__();
  FUN_0001ae5c();
  FUN_0001ae40();
  candidate_start_flags_prime();
  FUN_00024b64();
  FUN_00024b8c();
  FUN_0002bb74();
  FUN_00024fcc();
  FUN_00043a7c();
  cruise_switch_volts_read();
  FUN_000320bc();
  FUN_0002ced8();
  get_ac_switch_status();
  FUN_000312f8();
  FUN_00031318();
  knock_condition_snapshots_init();
  pcm_board_temp_adc_to_volts();
  FUN_0003ebe4();
  FUN_00049490();
  FUN_0004ae24();
  FUN_0004aea4();
  FUN_0004adf0();
  FUN_0004b7a6();
  FUN_0004b5b6();
  FUN_0004bab4();
  ref_calcDiagFuelInjectorTrim();
  return;
}


