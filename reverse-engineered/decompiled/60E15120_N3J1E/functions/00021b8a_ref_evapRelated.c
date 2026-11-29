/* ROM address: 0x00021b8a; body bytes: 60; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000224f6 (60 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ref_evapRelated(void)

{
  undefined4 uVar1;
  
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  FUN_0004b374();
  FUN_00021cde();
  candidate_purge_enable_calc();
  FUN_00021efc();
  candidate_fuel_open_loop_condition();
  candidate_purge_flow_target_calc();
  purge_pwm_duty_write();
  ref_setSR(uVar1);
  return;
}


