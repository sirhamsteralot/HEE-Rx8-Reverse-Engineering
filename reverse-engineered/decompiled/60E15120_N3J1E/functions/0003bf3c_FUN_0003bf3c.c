/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_p0461_set_fault [high]: Sets P0461 (id 0x33 -> slot 0x32 -> code 0x0461 via 0x7df42/0x7e560): if 0xffffc5b3 == 1 (pool 0x3c014) -> jmp 0x5fd38 (dtc_set_fault trampoline, pool 0x3c024) with r4 = 0x33 (mov #0x33 delay slot 0x3bf4e), r5 = 1; elif 0xffffc5b4 == 1 (pool 0x3c016) -> same with r5 = 2. Called from 0x3957c.
 * RAM 0xffffc5b3 fuel_level_p0461_fault (uint8): Set by the P0461 plausibility check 0x3bbc4 when the window min/max comparison fails; drives dtc_set_fault id 0x33 (P0461) x1 in 0x3bf3c (pool 0x3c014); also read by 0x3bc86.
 * RAM 0xffffc5b4 fuel_level_p0461_ok (uint8): Set by 0x3bbc4 when the plausibility check passes; drives dtc_set_fault id 0x33 x2 in 0x3bf3c (pool 0x3c016).
 */
/* ROM address: 0x0003bf3c; body bytes: 44; decompiled */

uint fuel_level_p0461_set_fault(void)

{
  uint uVar1;
  
  if (fuel_level_p0461_fault_ffffc5b3 == '\x01') {
    uVar1 = dtc_set_fault_x0(0x33,1);
    return uVar1;
  }
  if (fuel_level_p0461_ok_ffffc5b4 == 1) {
    uVar1 = dtc_set_fault_x0(0x33,2);
    return uVar1;
  }
  return (uint)fuel_level_p0461_ok_ffffc5b4;
}


