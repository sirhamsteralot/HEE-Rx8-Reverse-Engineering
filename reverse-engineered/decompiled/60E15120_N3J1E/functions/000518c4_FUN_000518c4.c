/* [ADDITIONAL SOURCE REVIEW]
 * evap_p0441_pending [high]: P0441 (incorrect purge flow, id 0x2d -> slot 0x2c): when purge phase flag 0xffffd0f2 == 1 && counter 0xffffcfaa == 0x88 && flow deviation |d0ec - d0e8| < 10.0098 and P0441 not stored -> 0xffffd0f4 = 1 (pending), 0xffffd0fa = 1; the id is passed to the DTC-status query ref_getFaultStatus__ 0x66a00 in the jsr delay slots 0x51814/0x51968 (jsr at 0x51812/0x51966); called from 0x3957c.
 */
/* ROM address: 0x000518c4; body bytes: 190; decompiled */

uint evap_p0441_pending(void)

{
  uint uVar1;
  float fVar2;
  float fVar3;
  
  fVar2 = rx8_absolute_difference((inferred_lambda_actual_ffffadec_ffffadec + -1.0) * 100.0,DAT_ffffd0d8);
  fVar3 = rx8_absolute_difference(DAT_ffffd0ec,DAT_ffffd0e8);
  DAT_ffffd0fa = 0;
  if ((DAT_ffffd1c5 == '\x01') || (DAT_ffffd03b == '\x01')) {
    uVar1 = 1;
    evap_p0441_pending_ffffd0f4 = 0;
  }
  else {
    uVar1 = (uint)DAT_ffffd0f2;
    if (((uVar1 == 1) && (uVar1 = 0x88, DAT_ffffcfaa == 0x88)) && (DAT_ffffd0dc < DAT_ffffd0e0)) {
      if (fVar2 < 10.0098) {
        uVar1 = 0xffffffff;
      }
      if (fVar3 < 10.0098) {
        uVar1 = ref_getFaultStatus__(0x2d);
        uVar1 = uVar1 & 0xff;
        if (uVar1 == 0) {
          evap_p0441_pending_ffffd0f4 = 1;
          DAT_ffffd0fa = 1;
        }
      }
    }
  }
  return uVar1;
}


