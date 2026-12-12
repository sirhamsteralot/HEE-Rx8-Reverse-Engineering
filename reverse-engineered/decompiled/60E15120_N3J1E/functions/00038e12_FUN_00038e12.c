/* [ADDITIONAL SOURCE REVIEW]
 * evap_pressure_frontend_batch [high]: 210-byte SR-masked batch in task[8] (0x648e -> 0x114d0 -> jsr 0x38e12): hosts the tank-pressure front-end 0x4e802, 0x4f444, 0x4f510, 0x4f59a, 0x4f640, 0x52890, 0x4f730, 0x4f79e, 0x4e7aa, 0x4e828, 0x4ede2, ... and the purge-circuit monitor 0x3b1b2; also sensor-fault checks 0x4591a/tp_correlation_fault_check/0x45d90/0x45e96/0x45b3c/0x45c42.
 */
/* ROM address: 0x00038e12; body bytes: 210; decompiled */

void evap_pressure_frontend_batch(void)

{
  undefined4 uVar1;
  
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  candidate_expander_ch2_bit2_switch_read();
  FUN_0004591a();
  tp_correlation_fault_check();
  FUN_00045d90();
  FUN_00045e96();
  FUN_00045b3c();
  FUN_00045c42();
  ref_setSR(uVar1);
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  ftp_adc_to_volts();
  candidate_ftp_battery_comp_integrator();
  candidate_ftp_pressure_filter();
  candidate_ftp_pressure_latch_min();
  FUN_0004f640();
  FUN_00052890();
  FUN_0004f730();
  FUN_0004f79e();
  FUN_0004e7aa();
  FUN_0004e828();
  FUN_0004ede2();
  FUN_0004ee4a();
  relay_flag_pair_pd7_pe0_calc();
  relay_output_pair_pd7_pe0();
  FUN_0003ae70();
  FUN_0003aeae();
  FUN_0003af10();
  candidate_purge_feedback_debounce();
  FUN_0003b110();
  purge_circuit_dtc_set();
  FUN_000415e4();
  FUN_0004162e();
  FUN_00045030();
  ref_setSR(uVar1);
  return;
}


