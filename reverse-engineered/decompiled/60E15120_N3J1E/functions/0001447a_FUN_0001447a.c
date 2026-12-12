/* ROM address: 0x0001447a; body bytes: 42; decompiled */

void FUN_0001447a(void)

{
  undefined4 uVar1;
  
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  spark_cut_enable_calc();
  FUN_00012c22();
  FUN_00012cd6();
  per_rotor_timing_cut();
  ref_setSR(uVar1);
  return;
}


