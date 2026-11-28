/* [ADDITIONAL SOURCE REVIEW]
 * evap_p0441_confirmed [medium]: P0441 confirm: 0xffffd0f2 == 1 && 0xffffcfaa > 0x3e && 0xffffcfe0 <= 0xffffd0dc and no stored fault -> 0xffffd0f5 = 1 (confirmed), 0xffffd0fb = 1; called from 0x3957c.
 */
/* ROM address: 0x000517ce; body bytes: 96; decompiled */

undefined1 * candidate_evap_p0441_confirmed(void)

{
  undefined1 *puVar1;
  uint uVar2;
  
  DAT_ffffd0fb = 0;
  if (DAT_ffffd1c5 == '\x01') {
    puVar1 = &evap_p0441_confirmed_ffffd0f5;
    evap_p0441_confirmed_ffffd0f5 = 0;
  }
  else {
    puVar1 = (undefined1 *)(uint)DAT_ffffd0f2;
    if (((puVar1 == (undefined1 *)0x1) &&
        (puVar1 = (undefined1 *)(int)DAT_ffffcfaa, (undefined1 *)0x3e < puVar1)) &&
       (DAT_ffffcfe0 <= DAT_ffffd0dc)) {
      uVar2 = ref_getFaultStatus__(0x2d);
      puVar1 = (undefined1 *)(uVar2 & 0xff);
      if (puVar1 == (undefined1 *)0x0) {
        evap_p0441_confirmed_ffffd0f5 = 1;
        DAT_ffffd0fb = 1;
      }
    }
  }
  return puVar1;
}


