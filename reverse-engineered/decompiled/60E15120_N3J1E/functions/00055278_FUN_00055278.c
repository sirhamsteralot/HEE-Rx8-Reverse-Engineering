/* [ADDITIONAL SOURCE REVIEW]
 * pid01_byte0_mil_dtc_count [high]: PID 01 byte A: r14 = 0x5fa74() stored-DTC count (jsr pool @0x553a8 = 0x5fa74; clamps to 0x7f, word @0x5faf2); then jsr pool @0x553ac = 0x3db54 with r4 = [0x5538e] = 0xffff8fd8 (MIL cell), r5 = 0 (mov #0x0,r5 at 0x5528a); if result == 1 (cmp/eq at 0x5528e) OR word @0x55390 = 0x0080 into r14 (0x55294-0x55296). Byte A = 0x80 (MIL) | DTC count.
 */
/* ROM address: 0x00055278; body bytes: 40; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000533cc (40 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint pid01_byte0_mil_dtc_count(void)

{
  uint uVar1;
  char cVar2;
  
  uVar1 = ref_faultSomething0x2();
  cVar2 = ref_readValue_8bit_ADDRESS_VAL(&mil_status_cell_ffff8fd8,0);
  if (cVar2 == '\x01') {
    uVar1 = uVar1 | 0x80;
  }
  return uVar1;
}


