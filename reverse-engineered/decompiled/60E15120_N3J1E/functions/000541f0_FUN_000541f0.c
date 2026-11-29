/* [ADDITIONAL SOURCE REVIEW]
 * evap_dtc_dispatch [high]: EVAP DTC dispatcher: reads pending/confirmed flag pairs 0xffffd0f4/0xffffd0f5 (P0441), 0xffffd045/0xffffd046 (P0442), 0xffffd115/0xffffd116 (P0446), 0xffffd042/0xffffd043 (P0455), 0xffffd0a9/0xffffd0aa (P0456) and calls dtc_set_fault_x0 0x5fd38 (mode 1 pending / 2 confirmed); called from 0x3957c.
 * RAM 0xffffd0a9 evap_p0456_pending (u8): P0456 pending flag (id 0x32): set by 0x5104a via shadow 0xffff86c0; read by dispatcher 0x541f0 -> dtc_set_fault_x0(0x32, 1).
 * RAM 0xffffd0aa evap_p0456_confirmed (u8): P0456 confirmed flag: set by 0x5104a via shadow 0xffff86c2; read by 0x541f0 -> dtc_set_fault_x0(0x32, 2).
 * RAM 0xffffd042 evap_p0455_pending (u8): P0455 pending flag (id 0x31): set by 0x50250 via shadow 0xffff86a0; read by 0x541f0 -> dtc_set_fault_x0(0x31, 1).
 * RAM 0xffffd043 evap_p0455_confirmed (u8): P0455 confirmed flag: set by 0x50250 via shadow 0xffff86a2; read by 0x541f0 -> dtc_set_fault_x0(0x31, 2).
 * RAM 0xffffd045 evap_p0442_pending (u8): P0442 pending flag (id 0x2e): set by 0x504e0 via shadow 0xffff86a4; read by 0x541f0 -> dtc_set_fault_x0(0x2e, 1).
 * RAM 0xffffd046 evap_p0442_confirmed (u8): P0442 confirmed flag: set by 0x504e0 via shadow 0xffff86a6; published to 0xffff8fd2 by 0x53b34; read by 0x541f0 -> dtc_set_fault_x0(0x2e, 2).
 * RAM 0xffffd115 evap_p0446_pending (u8): P0446 pending flag (id 0x30): set by 0x522bc/0x5243a via shadow 0xffff86d2; read by 0x541f0 -> dtc_set_fault_x0(0x30, 1).
 * RAM 0xffffd116 evap_p0446_confirmed (u8): P0446 confirmed flag: set via shadow 0xffff86d4; read by 0x541f0 -> dtc_set_fault_x0(0x30, 2).
 * RAM 0xffffd0f4 evap_p0441_pending (u8): P0441 pending flag (id 0x2d): set by 0x518c4; read by 0x541f0 -> dtc_set_fault_x0(0x2d, 1).
 * RAM 0xffffd0f5 evap_p0441_confirmed (u8): P0441 confirmed flag: set by 0x517ce; published to 0xffff8fd4 by 0x53b34; read by 0x541f0 -> dtc_set_fault_x0(0x2d, 2).
 */
/* ROM address: 0x000541f0; body bytes: 452; decompiled */

uint evap_dtc_dispatch(void)

{
  uint uVar1;
  
  if (evap_p0441_pending_ffffd0f4 == '\x01') {
    dtc_set_fault_x0(0x2d,1);
  }
  else if (evap_p0441_confirmed_ffffd0f5 == '\x01') {
    dtc_set_fault_x0(0x2d,2);
  }
  if (evap_p0442_pending_ffffd045 == '\x01') {
    dtc_set_fault_x0(0x2e,1);
  }
  else if (evap_p0442_confirmed_ffffd046 == '\x01') {
    dtc_set_fault_x0(0x2e,2);
  }
  if (evap_p0446_pending_ffffd115 == '\x01') {
    dtc_set_fault_x0(0x30,1);
  }
  else if (evap_p0446_confirmed_ffffd116 == '\x01') {
    dtc_set_fault_x0(0x30,2);
  }
  if (evap_p0455_pending_ffffd042 == '\x01') {
    dtc_set_fault_x0(0x31,1);
  }
  else if (evap_p0455_confirmed_ffffd043 == '\x01') {
    dtc_set_fault_x0(0x31,2);
  }
  if (evap_p0456_pending_ffffd0a9 == '\x01') {
    dtc_set_fault_x0(0x32,1);
  }
  else if (evap_p0456_confirmed_ffffd0aa == '\x01') {
    dtc_set_fault_x0(0x32,2);
  }
  if (DAT_ffffd117 == '\x01') {
    dtc_set_fault_x0(0x77,1);
  }
  else if (DAT_ffffd118 == '\x01') {
    dtc_set_fault_x0(0x77,2);
  }
  if (DAT_ffffd119 == '\x01') {
    dtc_set_fault_x0(0x7a,1);
  }
  else if (DAT_ffffd11a == '\x01') {
    dtc_set_fault_x0(0x7a,2);
  }
  if (DAT_ffffd112 == '\x01') {
    dtc_set_fault_x0(0x78,1);
  }
  else if (DAT_ffffd114 == '\x01') {
    dtc_set_fault_x0(0x78,2);
  }
  if (DAT_ffffd113 == '\x01') {
    dtc_set_fault_x0(0x79,1);
  }
  else if (DAT_ffffd114 == '\x01') {
    dtc_set_fault_x0(0x79,2);
  }
  if (DAT_ffffd10f == '\x01') {
    dtc_set_fault_x0(0x75,1);
  }
  else if (DAT_ffffd111 == 1) {
    dtc_set_fault_x0(0x75,2);
  }
  if (DAT_ffffd110 == '\x01') {
    uVar1 = dtc_set_fault_x0(0x76,1);
  }
  else {
    uVar1 = (uint)DAT_ffffd111;
    if (uVar1 == 1) {
      uVar1 = dtc_set_fault_x0(0x76,2);
    }
  }
  return uVar1;
}


