/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_p0461_plausibility_check [high]: P0461 range/performance check: when 0xffff86ec (pool 0x3bcca, read via 0x3dc22 pool 0x3bcdc, default 0) >= 100000.0 (f32 ROM[0x7ab8c] via pool 0x3bce0, fcmp/gt at 0x3bbf8) and 0xffffc5b1 == 0 (pool 0x3bccc) and no stored fault id 0x33 (mov #0x33,r4 delay slot 0x3bc0c, jsr 0x66a00 pool 0x3bce4): compare 0xffff86fc (pool 0x3bcce, default 0) - 0xffff86f4 (pool 0x3bcd0, default 100.0 via mova pool 0x3bce8 = 0x42c80000) against -100.0 (f32 ROM[0x7ab90], pool 0x3bcec): if -100 <= diff -> 0xffffc5b4 = 1, c5b3 = 0 (when no fault), else 0xffffc5b3 = 1, c5b4 = 0; then if 0xffffc5ac == 1 (pool 0x3bcd2): reset 0xffff86ec = 0, 0xffff86f4 = 0xffff86fc = 0xffffcf90 (pool 0x3bcd4) via 0x3dcd0 (pool 0x3bcf0). Called from 0x3957c.
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x0003bbc4; body bytes: 194; decompiled */

uint fuel_level_p0461_plausibility_check(void)

{
  uint uVar1;
  char cVar2;
  float extraout_fr0;
  float fVar3;
  float fVar4;
  undefined4 snapshot_DAT_ffffcf90;
  undefined4 uVar6;
  
  if (DAT_ffffd1c5 == '\x01') {
    fuel_level_p0461_fault_ffffc5b3 = 0;
    fuel_level_p0461_ok_ffffc5b4 = 0;
    uVar1 = 1;
  }
  else {
    uVar6 = 0;
    uVar1 = ref_readValue_float_DEFAULTVAL_ADDRESS(0,&fuel_consumed_accumulator_ffff86ec);
    if (100000.0 <= extraout_fr0) {
      if ((fuel_level_circuit_fault_active_ffffc5b1 == '\0') && (cVar2 = ref_getFaultStatus__(0x33), cVar2 == '\0')) {
        fVar3 = (float)ref_readValue_float_DEFAULTVAL_ADDRESS(uVar6,&fuel_level_window_max_e2ram_ffff86fc);
        fVar4 = (float)ref_readValue_float_DEFAULTVAL_ADDRESS(0x42c80000,&fuel_level_window_min_e2ram_ffff86f4);
        if (-100.0 <= fVar3 - fVar4) {
          cVar2 = ref_getFaultStatus__(0x33);
          if (cVar2 == '\0') {
            fuel_level_p0461_ok_ffffc5b4 = 1;
            fuel_level_p0461_fault_ffffc5b3 = 0;
          }
        }
        else {
          fuel_level_p0461_fault_ffffc5b3 = 1;
          fuel_level_p0461_ok_ffffc5b4 = 0;
        }
      }
      uVar1 = (uint)fuel_level_in_range_ffffc5ac;
      if (uVar1 == 1) {
        snapshot_DAT_ffffcf90 = fuel_level_percent_filtered_ffffcf90;
        ref_updateMemoryAtAddress_float_VAL_ADDR(uVar6,&fuel_consumed_accumulator_ffff86ec);
        ref_updateMemoryAtAddress_float_VAL_ADDR(snapshot_DAT_ffffcf90,&fuel_level_window_min_e2ram_ffff86f4);
        uVar1 = ref_updateMemoryAtAddress_float_VAL_ADDR(snapshot_DAT_ffffcf90,&fuel_level_window_max_e2ram_ffff86fc);
      }
    }
  }
  return uVar1;
}


