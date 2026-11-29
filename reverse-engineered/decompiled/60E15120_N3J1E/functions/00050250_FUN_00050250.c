/* [ADDITIONAL SOURCE REVIEW]
 * evap_p0455_evaluate [high]: P0455 (large leak, id 0x31 -> slot 0x30): shadow bytes 0xffff86a0/0xffff86a2 -> pending 0xffffd042 / confirmed 0xffffd043; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slots 0x502bc/0x502e8/0x50a84; called from 0x3957c.
 */
/* ROM address: 0x00050250; body bytes: 146; decompiled */

uint evap_p0455_evaluate(void)

{
  uint uVar1;
  char cVar2;
  
  if (DAT_ffffd03d == '\x01') {
    evap_p0455_pending_ffffd042 = 0;
    evap_p0455_confirmed_ffffd043 = 0;
    uVar1 = 1;
  }
  else if ((DAT_ffffd039 == '\x01') || (uVar1 = (uint)DAT_ffffcf78, uVar1 == 1)) {
    cVar2 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff86a0,0);
    if ((cVar2 == '\x01') && (cVar2 = ref_getFaultStatus__(0x31), cVar2 == '\0')) {
      evap_p0455_pending_ffffd042 = 1;
      ref_updateMemoryAtAddress_8bit_ADDR_VAL(&DAT_ffff86a0,0);
    }
    uVar1 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff86a2,0);
    uVar1 = uVar1 & 0xff;
    if (uVar1 == 1) {
      uVar1 = ref_getFaultStatus__(0x31);
      uVar1 = uVar1 & 0xff;
      if (uVar1 == 0) {
        evap_p0455_confirmed_ffffd043 = 1;
        uVar1 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&DAT_ffff86a2,0);
        return uVar1;
      }
    }
  }
  return uVar1;
}


