/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_range_check [high]: Reads E2RAM cell 0xffff867c via 0x3dc22 (pool 0x3b734, r4 = 0x867c pool 0x3b712), default 0: 0xffffc5bf = 1 when level >= 100.0 (f32 ROM[0x7aba4], pool 0x3b738) else 0 below 100.0 - 0.1 (f32 ROM[0x7abac], pool 0x3b740); 0xffffc5c0 = 1 when level >= 0.0 else 0 below -0.1 (f32 ROM[0x7aba8]/0x7abb0, pools 0x3b744/0x3b748); 0xffffc5ac = c5c0 && !c5bf (in-range). When 0xffffd1c5 == 1 (pool 0x3b82c): reset E2RAM cells 0xffff86ec = 0, 0xffff86f4 = 100.0 (mova pool 0x3b848 = 0x42c80000), 0xffff86fc = 0 via 0x3dcd0 (pool 0x3b84c); else when c5ac: 0xffff86f4 = min(86f4, 0xffffcf90), 0xffff86fc = max(86fc, cf90) (0x3dc22 calls). Called from 0x3957c.
 * RAM 0xffff86f4 fuel_level_window_min_e2ram (float32): E2RAM cell tracking the min of 0xffffcf90 since the last plausibility check (0x3b6a0: cf90 < 86f4 -> store, pool 0x3b82a region); default/reset value 100.0 (mova pool 0x3b848 = 0x42c80000); compared against 0xffff86fc in 0x3bbc4 (pool 0x3bcd0).
 * RAM 0xffff86fc fuel_level_window_max_e2ram (float32): E2RAM cell tracking the max of 0xffffcf90 since the last plausibility check (0x3b6a0: 86fc < cf90 -> store); default/reset 0; compared in 0x3bbc4 (pool 0x3bcce).
 * RAM 0xffffc5ac fuel_level_in_range (uint8): 1 when the E2RAM fuel level cell is in range (0xffffc5c0 && !0xffffc5bf, set in 0x3b6a0; pool 0x3b828): gates the consumed-fuel accumulation 0x3b7e8 and the E2RAM reset in 0x3bbc4.
 * RAM 0xffffc5bf fuel_level_full_flag (uint8): 1 when the E2RAM fuel level >= 100.0 (f32 ROM[0x7aba4]), cleared below 100.0 - 0.1; set in 0x3b6a0 (pool 0x3b740); part of the in-range computation 0xffffc5ac.
 * RAM 0xffffc5c0 fuel_level_not_below_zero_flag (uint8): 1 when the E2RAM fuel level >= 0.0, cleared below -0.1 (f32 ROM[0x7aba8]/[0x7abb0]); set in 0x3b6a0 (pool 0x3b74c); part of the in-range computation 0xffffc5ac.
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x0003b6a0; body bytes: 236; decompiled */

uint fuel_level_range_check(void)

{
  uint uVar1;
  float fVar2;
  float extraout_fr0;
  undefined4 uVar3;
  undefined4 uVar4;
  float snapshot_DAT_ffffcf90;
  
  uVar4 = 0;
  snapshot_DAT_ffffcf90 = fuel_level_percent_filtered_ffffcf90;
  fVar2 = (float)ref_readValue_float_DEFAULTVAL_ADDRESS(0,&fuel_level_e2ram_cell_ffff867c);
  if (fVar2 < 100.0) {
    if (fVar2 < 99.9) {
      fuel_level_full_flag_ffffc5bf = '\0';
    }
  }
  else {
    fuel_level_full_flag_ffffc5bf = '\x01';
  }
  if (fVar2 < 0.0) {
    if (fVar2 < -0.1) {
      fuel_level_not_below_zero_flag_ffffc5c0 = '\0';
    }
  }
  else {
    fuel_level_not_below_zero_flag_ffffc5c0 = '\x01';
  }
  if ((fuel_level_not_below_zero_flag_ffffc5c0 == '\x01') && (fuel_level_full_flag_ffffc5bf == '\0')) {
    fuel_level_in_range_ffffc5ac = 1;
  }
  else {
    fuel_level_in_range_ffffc5ac = 0;
  }
  uVar3 = 0x42c80000;
  if (DAT_ffffd1c5 == '\x01') {
    ref_updateMemoryAtAddress_float_VAL_ADDR(uVar4,&fuel_consumed_accumulator_ffff86ec);
    ref_updateMemoryAtAddress_float_VAL_ADDR(uVar3,&fuel_level_window_min_e2ram_ffff86f4);
    uVar1 = ref_updateMemoryAtAddress_float_VAL_ADDR(uVar4,&fuel_level_window_max_e2ram_ffff86fc);
  }
  else {
    uVar1 = (uint)fuel_level_in_range_ffffc5ac;
    if (uVar1 == 1) {
      fVar2 = (float)ref_readValue_float_DEFAULTVAL_ADDRESS(0x42c80000,&fuel_level_window_min_e2ram_ffff86f4);
      if (snapshot_DAT_ffffcf90 < fVar2) {
        ref_updateMemoryAtAddress_float_VAL_ADDR(snapshot_DAT_ffffcf90,&fuel_level_window_min_e2ram_ffff86f4);
      }
      uVar1 = ref_readValue_float_DEFAULTVAL_ADDRESS(uVar4,&fuel_level_window_max_e2ram_ffff86fc);
      if (extraout_fr0 < snapshot_DAT_ffffcf90) {
        uVar1 = ref_updateMemoryAtAddress_float_VAL_ADDR(snapshot_DAT_ffffcf90,&fuel_level_window_max_e2ram_ffff86fc);
      }
    }
  }
  return uVar1;
}


