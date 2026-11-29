/* [ADDITIONAL SOURCE REVIEW]
 * pid01_byte3_readiness_incomplete [high]: PID 01 byte D: loops over 5 checksummed cells, pools 0x55396/0x55398/0x5539a/0x5539c/0x5539e = 0xffff8fc4 / 0xffff8fd0 / 0xffff8fc0 / 0xffff8fc8 / 0xffff8fde, each read via 0x3db54 (pool @0x553ac) with r5 = 0; when the read returns 0 the bit 0x01 / 0x04 / 0x08 / 0x20 / 0x40 is accumulated into r14 (0x552c4 mov #1,r14; 0x552d4 add 0x4; 0x552e4 add 0x8; 0x552f4 add 0x20; ...); result ANDed with byte @0xffffd289 (pool @0x55394). Bit set = monitor not complete.
 */
/* ROM address: 0x000552ac; body bytes: 106; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00053400 (106 bytes). Names prefixed ref_
   are inherited hypotheses. */

byte pid01_byte3_readiness_incomplete(void)

{
  char cVar1;
  byte bVar2;
  
  cVar1 = ref_readValue_8bit_ADDRESS_VAL(&readiness_cell_d_bit0_ffff8fc4,0);
  bVar2 = cVar1 == '\0';
  cVar1 = ref_readValue_8bit_ADDRESS_VAL(&readiness_cell_d_bit2_ffff8fd0,0);
  if (cVar1 == '\0') {
    bVar2 = bVar2 + 4;
  }
  cVar1 = ref_readValue_8bit_ADDRESS_VAL(&readiness_cell_d_bit3_ffff8fc0,0);
  if (cVar1 == '\0') {
    bVar2 = bVar2 + 8;
  }
  cVar1 = ref_readValue_8bit_ADDRESS_VAL(&readiness_cell_d_bit5_ffff8fc8,0);
  if (cVar1 == '\0') {
    bVar2 = bVar2 + 0x20;
  }
  cVar1 = ref_readValue_8bit_ADDRESS_VAL(&readiness_cell_d_bit6_ffff8fde,0);
  if (cVar1 == '\0') {
    bVar2 = bVar2 + 0x40;
  }
  return bVar2 & readiness_mask_byte_ffffd289;
}


