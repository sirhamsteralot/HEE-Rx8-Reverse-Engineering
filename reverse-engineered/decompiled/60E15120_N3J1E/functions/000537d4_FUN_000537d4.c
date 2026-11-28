/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffff8fc4 readiness_cell_d_bit0 (u8pair): Byte-D bit0 cell: written via 0x3dc70 by 0x537d4 (EVAP/O2 group: 0 if 0xffffd1c5 == 1, else 1 if 0xffffd194 == 1 || 0xffffcaca == 1); read by 0x552ac (pool @0x55396).
 */
/* ROM address: 0x000537d4; body bytes: 56; decompiled */

uint FUN_000537d4(void)

{
  uint uVar1;
  
  if (DAT_ffffd1c5 == '\x01') {
    uVar1 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&readiness_cell_d_bit0_ffff8fc4,0);
    return uVar1;
  }
  if ((DAT_ffffd194 != '\x01') && (DAT_ffffcaca != 1)) {
    return (uint)DAT_ffffcaca;
  }
  uVar1 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&readiness_cell_d_bit0_ffff8fc4,1);
  return uVar1;
}


