/* [ADDITIONAL SOURCE REVIEW]
 * evap_p0446_vent_check [medium]: Second P0446 check: 0xffffcf86 == 1 && cfe4 - cfe8 < 0.002 -> 0xffffd115 = 1; called from 0x3957c.
 */
/* ROM address: 0x0005243a; body bytes: 60; decompiled */

char candidate_evap_p0446_vent_check(void)

{
  char cVar1;
  
  cVar1 = DAT_ffffcf86;
  if ((DAT_ffffcf86 == '\x01') && (DAT_ffffcfe4 - DAT_ffffcfe8 < 0.002)) {
    cVar1 = ref_getFaultStatus__(0x30);
    if (cVar1 == '\0') {
      evap_p0446_pending_ffffd115 = 1;
    }
  }
  return cVar1;
}


