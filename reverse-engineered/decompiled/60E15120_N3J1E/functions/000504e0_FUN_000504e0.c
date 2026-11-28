/* [ADDITIONAL SOURCE REVIEW]
 * evap_p0442_evaluate [high]: P0442 (small leak, id 0x2e -> slot 0x2d): shadow 0xffff86a4/0xffff86a6 -> pending 0xffffd045 / confirmed 0xffffd046; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slots 0x50536/0x5057a/0x50974; called from 0x3957c.
 */
/* ROM address: 0x000504e0; body bytes: 194; decompiled */

uint evap_p0442_evaluate(void)

{
  char cVar1;
  uint uVar2;
  
  if ((DAT_ffffd039 == '\x01') || (DAT_ffffcf78 == '\x01')) {
    uVar2 = 1;
  }
  else {
    uVar2 = 0;
  }
  if (DAT_ffffd03e == '\x01') {
    evap_p0442_pending_ffffd045 = 0;
  }
  else if (((uVar2 == 1) &&
           (cVar1 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff86a4,0), cVar1 == '\x01')) &&
          (cVar1 = ref_getFaultStatus__(0x2e), cVar1 == '\0')) {
    evap_p0442_pending_ffffd045 = 1;
    ref_updateMemoryAtAddress_8bit_ADDR_VAL(&DAT_ffff86a4,0);
  }
  if (DAT_ffffd03d == '\x01') {
    evap_p0442_confirmed_ffffd046 = 0;
    uVar2 = 1;
  }
  else if (uVar2 == 1) {
    uVar2 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff86a6,0);
    uVar2 = uVar2 & 0xff;
    if (uVar2 == 1) {
      uVar2 = ref_getFaultStatus__(0x2e);
      uVar2 = uVar2 & 0xff;
      if (uVar2 == 0) {
        evap_p0442_confirmed_ffffd046 = 1;
        uVar2 = ref_updateMemoryAtAddress_8bit_ADDR_VAL(&DAT_ffff86a6,0);
        return uVar2;
      }
    }
  }
  return uVar2;
}


