/* ROM address: 0x0003b65c; body bytes: 38; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003ba90 (38 bytes). Names prefixed ref_
   are inherited hypotheses. */

void FUN_0003b65c(void)

{
  undefined4 uVar1;
  
  uVar1 = 0;
  ref_updateMemoryAtAddress_float_VAL_ADDR(0,&fuel_consumed_accumulator_ffff86ec);
  ref_updateMemoryAtAddress_float_VAL_ADDR(0x42c80000,&fuel_level_window_min_e2ram_ffff86f4);
  ref_updateMemoryAtAddress_float_VAL_ADDR(uVar1,&fuel_level_window_max_e2ram_ffff86fc);
  return;
}


