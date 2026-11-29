/* [ADDITIONAL SOURCE REVIEW]
 * purge_circuit_dtc_set [high]: P0443 (purge valve circuit, id 0x2f -> slot 0x2e): reads flags 0xffffc581/0xffffc582, queries ref_getFaultStatus__ 0x66a00 with mov #0x2f,r4 in the delay slots 0x3b160/0x3b198 and calls dtc_set_fault_x0 0x5fd38 with mov #0x2f,r4 in the delay slots 0x3b1c4/0x3b1d8 (r5 = 1|2); called from 0x38e12.
 */
/* ROM address: 0x0003b1b2; body bytes: 44; decompiled */

uint purge_circuit_dtc_set(void)

{
  uint uVar1;
  
  if (DAT_ffffc581 == '\x01') {
    uVar1 = dtc_set_fault_x0(0x2f,1);
    return uVar1;
  }
  if (DAT_ffffc582 == 1) {
    uVar1 = dtc_set_fault_x0(0x2f,2);
    return uVar1;
  }
  return (uint)DAT_ffffc582;
}


