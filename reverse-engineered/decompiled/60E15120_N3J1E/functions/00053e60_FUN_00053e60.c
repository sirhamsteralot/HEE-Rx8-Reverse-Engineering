/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffff8fde readiness_cell_d_bit6 (u8pair): Byte-D bit6 cell: written via 0x3dc70 by 0x53e60/0x53e98/0x53ea0 (flag 0xffffd1a8); read by 0x552ac (pool @0x5539e).
 */
/* ROM address: 0x00053e60; body bytes: 56; decompiled */

uint FUN_00053e60(void)

{
  uint uVar1;
  
  if (DAT_ffffd1c5 == '\x01') {
    uVar1 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&readiness_cell_d_bit6_ffff8fde,0);
    return uVar1;
  }
  if ((DAT_ffffd1a8 != '\x01') && (DAT_ffffd1a9 != 1)) {
    return (uint)DAT_ffffd1a9;
  }
  uVar1 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&readiness_cell_d_bit6_ffff8fde,1);
  return uVar1;
}


