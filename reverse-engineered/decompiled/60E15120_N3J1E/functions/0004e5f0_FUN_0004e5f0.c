/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_percent_snap [high]: 10-byte body: 0xffffcf90 = 0xffffcf8c (mov.w pool 0x4e6e2 = 0xcf8c -> r3, fmov.s @r3,fr3 at 0x4e5f2; mov.w pool 0x4e6e4 = 0xcf90 -> r2; rts; fmov.s fr3,@r2 at 0x4e5f8). Filter bypass used at init. Called from init batch 0x38a18 <- 0x1102a <- ref_mainInit__ 0x61a8.
 */
/* ROM address: 0x0004e5f0; body bytes: 10; decompiled */

void fuel_level_percent_snap(void)

{
  fuel_level_percent_filtered_ffffcf90 = fuel_level_percent_raw_ffffcf8c;
  return;
}


