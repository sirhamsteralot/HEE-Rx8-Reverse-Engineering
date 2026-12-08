/* [ADDITIONAL SOURCE REVIEW]
 * fuel_cut_bitmask_get [high]: 6-byte accessor: mov.w @(0x10000,pc),r3 (pool 0x10000 = 0xa430, ROM-verified); rts; mov.w @r3,r0 (delay slot) - returns 0xffffa430. Sole reader of the bitmask besides the store in 0xe2d4; callers 0xf658 (0xf4d8) and 0xf976 (0xf960).
 * RAM 0xffffa430 fuel_cut_bank_bitmask (uint16): Stored by mov.w at 0xe438 (pool 0xe43e = 0xa430, ROM-verified). bit0 = bank-A cut, bit1 = bank-B cut. Bank A = OR(a444, a4a4, a964, c99c, cc71, bc86, cc72, ca45, cdbe, cdbf, cdc0, cdc1) OR c1d0==0 (immo unauthorized); bank B = same with a445/a4a5/bc87/cc73 (pools 0xe3ee-0xe43c, ROM-verified). Polarity emulator-verified: bit set = cut (reviews/limiter/dyn_e2d4.txt).
 */
/* ROM address: 0x0000ff04; body bytes: 6; decompiled */

int fuel_cut_bitmask_get(void)

{
  return (int)fuel_cut_bank_bitmask_ffffa430;
}


