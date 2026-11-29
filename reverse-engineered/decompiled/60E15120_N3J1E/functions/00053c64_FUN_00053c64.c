/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffff8fd8 mil_status_cell (u8pair): MIL checksummed cell {v,~v}: read by 0x55278 (pool @0x5538e) for PID 01 byte A bit 0x80 and by 0x5a188 (0x5a1ae) for the distance-while-MIL-on accumulator; written via 0x3dc70 by 0x53c64 = 0 when byte@0xffff8780 == 0 or 0xffffd1c5 == 1, else 1.
 */
/* ROM address: 0x00053c64; body bytes: 36; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00051d78 (36 bytes). Names prefixed ref_
   are inherited hypotheses. */

void FUN_00053c64(void)

{
  undefined4 uVar1;
  
  if ((DAT_ffff8780._0_1_ == '\0') || (DAT_ffffd1c5 == '\x01')) {
    uVar1 = 0;
  }
  else {
    uVar1 = 1;
  }
  ref_updateMemoryAtAddress_8bit_ADDR_VAL(&mil_status_cell_ffff8fd8,uVar1);
  return;
}


