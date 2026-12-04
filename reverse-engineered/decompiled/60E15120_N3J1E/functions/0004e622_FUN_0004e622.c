/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_filter_and_store [high]: Filter + E2RAM store: r13 = 0x11edc() (ref_getKnownBooleanValue__, pool 0x4e704, jsr at 0x4e62a); if 0xffffd1ad == 1 (pool 0x4e6ea, cmp/eq at 0x4e63a) snap cf90 = cf8c (fmov.s @r2,fr4 / @r14 paths 0x4e63e-0x4e642), else jsr 0x23b0 (pool 0x4e710) with fr4 = 0xffffcf8c (pool 0x4e6e2), fr5 = 0xffffcf90 (pool 0x4e6e4 -> r14), gain fr6 = 1 - coef where coef = f32 ROM[0x7d4f8] = 0.99219 (pool 0x4e708), snap fr7 = 1e-5 (mova pool 0x4e70c = 0x3727c5ac); result -> 0xffffcf90. Then if (0xffffcfb5 & 0x80) == 0 (pool 0x4e6ec, tst 0x80 at 0x4e65c) && r13 == 1 && 0xffffcf96 == 1 (pool 0x4e714): jsr 0x3dcd0 (ref_updateMemoryAtAddress_float_VAL_ADDR, pool 0x4e6f8) with r4 = 0x867c (pool 0x4e6e6 -> cell 0xffff867c) storing cf90; finally 0xffffcf96 = r13 (mov.b r13,@r2 at 0x4e688). Called from 0x3957c.
 * RAM 0xffff867c fuel_level_e2ram_cell (float32): E2RAM checksummed float cell holding the filtered fuel level %: written by 0x4e622 via 0x3dcd0 (r4 = 0x867c pool 0x4e6e6, jsr pool 0x4e6f8) when (0xffffcfb5 & 0x80) == 0 && known-bool == 1 && 0xffffcf96 == 1; read by 0x4e692 (pool 0x4e6e6), 0x3b6a0 (pool 0x3b712), 0x3bbc4, 0x52f44, 0x4fe9c and the EVAP leak-test threshold tables (0x6b404-0x6b4bc, 0x6b4b0...).
 * RAM 0xffffcf90 fuel_level_percent_filtered (float32): Filtered fuel level %: 0x4e622 sets cf90 = cf8c when 0xffffd1ad == 1, else first-order filter via 0x23b0 (gain = 1 - 0.99219 ROM[0x7d4f8], snap 1e-5 pool 0x4e70c); 0x4e5f0 snaps at init (pools 0x4e6e2/0x4e6e4). Consumers: window flags 0x4e692, P0461 check 0x3bbc4, min/max E2RAM cells 0x3b6a0, misfire windows 0x26d70/0x4458a/0x44b16, EVAP leak tables via 0xffff867c.
 * RAM 0xffffcf96 fuel_level_known_latch (uint8): Latch of the ref_getKnownBooleanValue__ 0x11edc result: stored each 0x4e622 pass (mov.b r13,@r2 at 0x4e688, pool 0x4e714 = 0xffffcf96); together with (0xffffcfb5 & 0x80) == 0 (tst 0x80 at 0x4e65c) it gates the E2RAM store of the filtered level.
 */
/* ROM address: 0x0004e622; body bytes: 112; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0004c0f6 (112 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint fuel_level_filter_and_store(void)

{
  byte bVar2;
  uint uVar1;
  
  bVar2 = ref_getKnownBooleanValue__();
  if (DAT_ffffd1ad == '\x01') {
    fuel_level_percent_filtered_ffffcf90 = fuel_level_percent_raw_ffffcf8c;
  }
  else {
    fuel_level_percent_filtered_ffffcf90 = rx8_first_order_filter(fuel_level_percent_raw_ffffcf8c,fuel_level_percent_filtered_ffffcf90,0.0078099966,1e-05);
  }
  uVar1 = (uint)DAT_ffffcfb5;
  if ((((uVar1 & 0x80) == 0) && (uVar1 = (uint)bVar2, uVar1 == 1)) &&
     (uVar1 = (uint)fuel_level_known_latch_ffffcf96, uVar1 == 1)) {
    uVar1 = ref_updateMemoryAtAddress_float_VAL_ADDR(fuel_level_percent_filtered_ffffcf90,&fuel_level_e2ram_cell_ffff867c);
  }
  fuel_level_known_latch_ffffcf96 = bVar2;
  return uVar1;
}


