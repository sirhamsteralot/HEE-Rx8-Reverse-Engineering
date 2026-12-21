/* ROM address: 0x00019ae8; body bytes: 174; decompiled */

void FUN_00019ae8(void)

{
  undefined4 uVar1;
  
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  FUN_0004b4cc();
  candidate_expander_ch1_bit6_switch_read();
  candidate_expander_ch1_bit0_switch_read();
  FUN_00024b8c();
  ref_calculateEngineLoadMax();
  ref_calcSpeedBasedIATCompensation_0004910e();
  FUN_0001ae5c();
  FUN_0001ae74();
  candidate_expander_ch1_bit5_debounce_update();
  oil_pressure_light_debounce_update();
  oil_pressure_gauge_debounce_update();
  FUN_0003daf4();
  FUN_0004adfa();
  FUN_0004ae24();
  FUN_0004ae64();
  FUN_0004aea4();
  FUN_0004aec6();
  FUN_0004b808();
  FUN_0004b84a();
  FUN_0004b8a8();
  FUN_0004b982();
  FUN_0004b9a8();
  FUN_0004ba64();
  FUN_0004ba86();
  FUN_0004bab4();
  ref_calcDiagFuelInjectorTrim();
  ref_setSR(uVar1);
  return;
}


