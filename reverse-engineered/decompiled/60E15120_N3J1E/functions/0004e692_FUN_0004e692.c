/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_window_flags [high]: EVAP enable window on the E2RAM fuel level cell 0xffff867c (read via 0x3dc22, pool 0x4e718, default 0): 0xffffcf94 = 1 when level >= 15.0 (f32 ROM[0x7d6bc], pool 0x4e71c; fcmp/gt at 0x4e6a6), cleared below 15.0 - 0.3921 (f32 ROM[0x7d6c8], pool 0x4e720; fcmp/gt at 0x4e6b6); 0xffffcf95 = 1 when level >= 85.0 (ROM[0x7d6c0], pool 0x4e724), cleared below 85.0 - 0.3921 (ROM[0x7d6cc], pool 0x4e728). Stores at 0x4e6ae/0x4e6bc/0x4e6cc/0x4e6da. Called from 0x3957c.
 * RAM 0xffffcf94 fuel_level_ge15_flag (uint8): EVAP enable lower window flag: 1 when the E2RAM fuel level >= 15.0 % (f32 ROM[0x7d6bc], fcmp/gt at 0x4e6a6), cleared below 15.0 - 0.3921 = 14.608 (f32 ROM[0x7d6c8], fcmp/gt at 0x4e6b6); stores at 0x4e6ae/0x4e6bc; cell pool 0x4e6ee = 0xcf94.
 * RAM 0xffffcf95 fuel_level_ge85_flag (uint8): EVAP enable upper window flag: 1 when level >= 85.0 % (f32 ROM[0x7d6c0], fcmp/gt at 0x4e6c4), cleared below 84.608 (f32 ROM[0x7d6cc], fcmp/gt at 0x4e6d4); cell pool 0x4e6f0 = 0xcf95.
 */
/* ROM address: 0x0004e692; body bytes: 80; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0004c166 (80 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined4 fuel_level_window_flags(void)

{
  undefined4 uVar1;
  float extraout_fr0;
  
  uVar1 = ref_readValue_float_DEFAULTVAL_ADDRESS(0,&fuel_level_e2ram_cell_ffff867c);
  if (extraout_fr0 < 15.0) {
    if (extraout_fr0 < 14.6079) {
      fuel_level_ge15_flag_ffffcf94 = 0;
    }
  }
  else {
    fuel_level_ge15_flag_ffffcf94 = 1;
  }
  if (extraout_fr0 < 85.0) {
    if (extraout_fr0 < 84.6079) {
      fuel_level_ge85_flag_ffffcf95 = 0;
    }
  }
  else {
    fuel_level_ge85_flag_ffffcf95 = 1;
  }
  return uVar1;
}


