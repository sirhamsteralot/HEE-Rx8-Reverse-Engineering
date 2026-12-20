/* [ADDITIONAL SOURCE REVIEW]
 * misfire_dtc_set [high]: Calls dtc_set_fault_xdefault (pool 0x447ac = 0x5fd3c, ROM-verified) with slot 1: status selector 4 (or 2 if drive-cycle detected via 0x65690) on the pass flag DAT_ffffcb6d, else status 1 with the detail bits bVar4 = DAT_ffffcb6c&3 on cb6e -- status selectors, not DTC numbers; P0301/P0302 selection is response-side (mask-bit loops in FUN_000667c8/FUN_000609ae over 0x7e55c..0x7e566, mask struct 0xffff8fa0), NOT via ref_lookupCodeTypeMisfire 0x5f98a (that is an inverse code->index lookup whose sole caller is the service-0x12 echo handler FUN_0005b13a, pool 0x5b190). Pools verified: 0x447ac=0x5fd3c, 0x4479c=0xcb6c, 0x4479a=0xbaa0, 0x4479e=0xbaa1, 0x447a0=0xcb6d, 0x447b0=0x65690, 0x4478e=0xcb6e. DTC slot table 0x7e560 slots 0/1 = 0x0300 (P0300). Called from 0x445ba.
 */
/* ROM address: 0x00044724; body bytes: 106; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00043f40 (106 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint misfire_dtc_set(void)

{
  char cVar2;
  uint uVar1;
  undefined4 uVar3;
  byte bVar4;
  
  DAT_ffffbaa1 = DAT_ffffbaa0;
  if (misfire_dtc_pending_ffffcb6d == '\x01') {
    cVar2 = ref_driveCycleDetectMAYBE_(1);
    if (cVar2 == '\0') {
      uVar3 = 4;
    }
    else {
      uVar3 = 2;
    }
    uVar1 = dtc_set_fault_xdefault(1,uVar3,0);
  }
  else {
    uVar1 = (uint)misfire_dtc_confirmed_ffffcb6e;
    if (uVar1 == 1) {
      bVar4 = (misfire_dtc_rotor_bits_ffffcb6c & 1) != 0;
      if ((misfire_dtc_rotor_bits_ffffcb6c & 2) != 0) {
        bVar4 = bVar4 | 2;
      }
      uVar1 = dtc_set_fault_xdefault(1,1,bVar4);
    }
  }
  return uVar1;
}


