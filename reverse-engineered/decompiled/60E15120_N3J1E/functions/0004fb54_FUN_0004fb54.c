/* [ADDITIONAL SOURCE REVIEW]
 * evap_test_start [high]: Sets 0xffffd040 = EVAP test running when enable conditions hold (0xffffcfb5 & 0x80 clear, 0xffffd00e == 1, 0xffffd010 == 0, shadow bytes 0xffff86a4/0xffff86a6/0xffff86a0 == 0, 0xffffcfb1 != 0, 0xffffd0a8); on 0->1 edge clears P0455/P0442 latches (0xffffd042/d043/d045/d046) and floats 0xffff8684/0x868c/0x8694; called from 0x3957c.
 * RAM 0xffffd040 evap_test_running (u8): EVAP leak-test-running flag: set by 0x4fb54 when enable conditions hold; on 0->1 edge clears the P0455/P0442 latches and resets floats 0xffff8684/0x868c/0x8694; gates purge enable (0x21d8a).
 */
/* ROM address: 0x0004fb54; body bytes: 304; decompiled */

uint evap_test_start(void)

{
  char cVar1;
  uint uVar2;
  uint uVar3;
  undefined4 uVar4;
  
  uVar2 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff869c,0);
  cVar1 = evap_test_running_ffffd040;
  if ((((((((int)DAT_ffffcfb5 & 0x80U) != 0) && (DAT_ffffd00e == '\x01')) && (DAT_ffffd010 == '\0'))
       && ((DAT_ffffccc6 == '\0' && (DAT_ffffa8ea == '\0')))) && (DAT_ffffbda0 == '\0')) ||
     (uVar3 = (uint)DAT_ffffcf78, uVar3 == 1)) {
    uVar3 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff86a4,0);
    uVar3 = uVar3 & 0xff;
    if (uVar3 == 0) {
      uVar3 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff86a6,0);
      uVar3 = uVar3 & 0xff;
      if (uVar3 == 0) {
        uVar3 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff86a0,0);
        uVar3 = uVar3 & 0xff;
        if ((uVar3 == 0) && (DAT_ffffcfb1 != '\0')) {
          if (((uVar2 & 0xff) == 1) || ((uVar2 & 0xff) == 3)) {
            uVar3 = ref_readValue_8bit_ADDRESS_VAL(&DAT_ffff869e,0);
            uVar3 = uVar3 & 0xff;
            if ((uVar2 & 0xff) == uVar3) goto LAB_0004fc1a;
          }
          else {
LAB_0004fc1a:
            uVar3 = (uint)DAT_ffffd0a8;
            if (uVar3 != 1) goto LAB_0004fc5c;
          }
          evap_test_running_ffffd040 = 1;
          goto LAB_0004fc5e;
        }
      }
    }
  }
LAB_0004fc5c:
  evap_test_running_ffffd040 = 0;
LAB_0004fc5e:
  if ((cVar1 == '\0') && (uVar3 = (uint)evap_test_running_ffffd040, uVar3 == 1)) {
    uVar4 = 0;
    evap_p0455_pending_ffffd042 = 0;
    evap_p0455_confirmed_ffffd043 = 0;
    evap_p0442_pending_ffffd045 = 0;
    evap_p0442_confirmed_ffffd046 = 0;
    ref_updateMemoryAtAddress_float_VAL_ADDR(0,&DAT_ffff8684);
    ref_updateMemoryAtAddress_float_VAL_ADDR(uVar4,&DAT_ffff868c);
    uVar3 = ref_updateMemoryAtAddress_float_VAL_ADDR(uVar4,&DAT_ffff8694);
  }
  return uVar3;
}


