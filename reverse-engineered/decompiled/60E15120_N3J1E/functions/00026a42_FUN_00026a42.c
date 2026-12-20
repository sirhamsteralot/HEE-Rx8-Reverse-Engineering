/* [ADDITIONAL SOURCE REVIEW]
 * misfire_event_count [high]: Per rotor bank (sector_parity_bank_ffffb660&1): passes DAT_ffffba24/25 and DAT_ffffba26/27 to 0x26b34 with counter addresses 0xffffb688 (cat) + 0xffffb68c (emis) for parity 1, or 0xffffb68a (cat) + 0xffffb68e (emis) for parity 0; clears all counters and DAT_ffffb694 when DAT_ffffd1c5==1. Pools verified: 0x26b08=0xb688, 0x26b0a=0xb68a, 0x26b0c=0xb68c, 0x26b0e=0xb68e, 0x26b10=0xb694, 0x26b28=0xffffba26, 0x26b2c=0xffffba24. Called from 0x287aa.
 * RAM 0xffffb688 misfire_counter_bank1_a (uint16): Per-rotor misfire event counters bumped by 0x26a42/0x26b34 when the event flags are set (saturate 0xff); bank1 pair 0xffffb688/0xffffb68c, bank0 pair 0xffffb68a/0xffffb68e; DAT_ffffb694 = any event this tick; snapshotted into b690/b692 by 0x26aa0 and consumed by the DTC evaluations 0x44b46/0x445ba.
 * RAM 0xffffb68a misfire_counter_bank0_a (uint16): Bank0 counterpart of 0xffffb688 (parity 0 pair 0xffffb68a/0xffffb68e); rotor-bit source for P0301/P0302 in 0x44b46 (cba0) and reset there.
 * RAM 0xffffb68c misfire_counter_bank1_b (uint16): Bank1 second counter; rotor-bit source in 0x445ba (cb6f) and reset there.
 * RAM 0xffffb68e misfire_counter_bank0_b (uint16): Bank0 second counter; rotor-bit source in 0x445ba (cb70) and reset there.
 */
/* ROM address: 0x00026a42; body bytes: 94; decompiled */

undefined4 misfire_event_count(void)

{
  short sVar1;
  short sVar2;
  char cVar3;
  char cVar4;
  undefined4 uVar5;
  
  if (DAT_ffffd1c5 == '\x01') {
    misfire_counter_bank1_a_ffffb688 = 0;
    misfire_counter_bank0_a_ffffb68a = 0;
    misfire_counter_bank1_b_ffffb68c = 0;
    misfire_counter_bank0_b_ffffb68e = 0;
    misfire_any_event_tick_ffffb694 = 0;
    return 1;
  }
  if ((sector_parity_bank_ffffb660 & 1) == 1) {
    sVar1 = -0x4974;
    sVar2 = -0x4978;
    cVar3 = misfire_event_flag_a_ffffba24;
    cVar4 = misfire_event_flag_b_ffffba26;
  }
  else {
    sVar1 = -0x4972;
    sVar2 = -0x4976;
    cVar3 = DAT_ffffba25;
    cVar4 = DAT_ffffba27;
  }
  uVar5 = misfire_counter_bump((int)cVar3,(int)cVar4,(int)sVar2,(int)sVar1);
  return uVar5;
}


