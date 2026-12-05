/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_raw_to_percent [high]: 0xffffcf8c = rx8_decode_u8_affine 0x2500 (pool 0x4e700, jsr at 0x4e616) with scale fr4 = f32 0x3ec80000 = 0.390625 (mova pool 0x4e6fc, fmov.s @r0,fr4 at 0x4e610), offset fr5 = 0.0 (fldi0 at 0x4e60a), raw r4 = 0xffffc000 (mov.w pool 0x4e6e8 = 0xc000, mov.b @r3,r4 delay slot 0x4e618); result stored to 0xffffcf8c (mov.w pool 0x4e6e2 = 0xcf8c, fmov.s fr0,@r1 delay slot 0x4e620). Called from 0x38a18 (init) and 0x3957c (task[13] periodic).
 * RAM 0xffffc000 fuel_level_raw_u8 (uint8): Active fuel level byte (0-255) from CAN 0x430 byte 0: written by 0x32d7c from shadow 0xffffc003 (mov.w pool 0x32dca = 0xc000); scaled by 0x4e60a (cf8c = c000 * 0.390625, mova pool 0x4e6fc = 0x3ec80000, jsr 0x2500 pool 0x4e700); 0xff = invalid marker tested by 0x3b9ea/0x3bd60 (cmp/eq 0xff, pools 0x3ba72/0x3bdfe) and 0x5a2f4 (pool 0x5a342 = 0x00ff, cmp/eq at 0x5a306).
 * RAM 0xffffcf8c fuel_level_percent_raw (float32): Fuel level in % before filtering: 0x4e60a sets cf8c = rx8_decode_u8_affine(0x3ec80000, 0, 0xffffc000) = raw * 0.390625 (range 0-99.6); consumed by 0x4e5f0/0x4e622 (filter input, pools 0x4e6e2), min/max tracking 0x3b906/0x3b614 (pool 0x3b6f8/0x3b95a).
 */
/* ROM address: 0x0004e60a; body bytes: 24; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0004c0de (24 bytes). Names prefixed ref_
   are inherited hypotheses. */

void fuel_level_raw_to_percent(void)

{
  fuel_level_percent_raw_ffffcf8c = rx8_decode_u8_affine(0x3ec80000,0,(int)fuel_level_raw_u8_ffffc000);
  return;
}


