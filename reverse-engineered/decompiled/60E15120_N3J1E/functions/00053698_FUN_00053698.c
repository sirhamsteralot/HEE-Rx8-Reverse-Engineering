/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffff8fc0 readiness_cell_d_bit3 (u8pair): Byte-D bit3 cell: written via 0x3dc70 by 0x53698/0x536d0/0x536d8 (0 if 0xffffd1c5, else 1 if 0xffffd190 || 0xffffc543); read by 0x552ac (pool @0x5539a).
 */
/* ROM address: 0x00053698; body bytes: 56; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00051f74 (56 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint FUN_00053698(void)

{
  uint uVar1;
  
  if (DAT_ffffd1c5 == '\x01') {
    uVar1 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&readiness_cell_d_bit3_ffff8fc0,0);
    return uVar1;
  }
  if ((DAT_ffffd190 != '\x01') && (DAT_ffffc543 != 1)) {
    return (uint)DAT_ffffc543;
  }
  uVar1 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&readiness_cell_d_bit3_ffff8fc0,1);
  return uVar1;
}


