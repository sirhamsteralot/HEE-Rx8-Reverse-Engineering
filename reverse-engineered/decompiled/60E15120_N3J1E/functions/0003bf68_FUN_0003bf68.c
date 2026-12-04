/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_circuit_set_fault [high]: Sets the sender-circuit DTCs via 0x5fd38 (pool 0x3c024): 0xffffc5af -> id 0x34 x1 (mov #0x34 delay slot 0x3bf7e), 0xffffc5b2 -> id 0x34 x2 (pool 0x3c01a); 0xffffc5b0 -> id 0x36 x1 (mov #0x36 at 0x3bfa6); 0xffffc5bb -> id 0x35 x1 (mov #0x35 at 0x3bfce), 0xffffc5be -> id 0x35 x2 (pool 0x3c020); 0xffffc5bc -> id 0x37 x1. ids 0x34/0x35 -> slot 0x33 -> P0462 (low), 0x36/0x37 -> slot 0x34 -> P0463 (high). Called from 0x3957c.
 * RAM 0xffffc5af fuel_level_sender_a_low_fault (uint8): Set by 0x3b9ea after the low debounce when no fault id 0x34 is stored; drives dtc_set_fault id 0x34 (P0462) in 0x3bf68 (mov #0x34 at 0x3bf7e); pool 0x3c018.
 * RAM 0xffffc5b0 fuel_level_sender_a_high_fault (uint8): Set by 0x3b9ea after the high debounce when no fault id 0x36 is stored; drives dtc_set_fault id 0x36 (P0463) in 0x3bf68 (mov #0x36 at 0x3bfa6); pool 0x3c01c.
 * RAM 0xffffc5bb fuel_level_sender_b_low_fault (uint8): Set by 0x3bd60 after the low debounce (fault id 0x35 -> P0462); drives dtc_set_fault id 0x35 in 0x3bf68 (mov #0x35 at 0x3bfce); pool 0x3c01e.
 * RAM 0xffffc5bc fuel_level_sender_b_high_fault (uint8): Set by 0x3bd60 after the high debounce (fault id 0x37 -> P0463); drives dtc_set_fault id 0x37 in 0x3bf68; pool 0x3c022.
 */
/* ROM address: 0x0003bf68; body bytes: 172; decompiled */

uint fuel_level_circuit_set_fault(void)

{
  uint uVar1;
  
  if (fuel_level_sender_a_low_fault_ffffc5af == '\x01') {
    dtc_set_fault_x0(0x34,1);
  }
  else if (fuel_level_circuit_in_band_ffffc5b2 == '\x01') {
    dtc_set_fault_x0(0x34,2);
  }
  if (fuel_level_sender_a_high_fault_ffffc5b0 == '\x01') {
    dtc_set_fault_x0(0x36,1);
  }
  else if (fuel_level_circuit_in_band_ffffc5b2 == '\x01') {
    dtc_set_fault_x0(0x36,2);
  }
  if (fuel_level_sender_b_low_fault_ffffc5bb == '\x01') {
    dtc_set_fault_x0(0x35,1);
  }
  else if (fuel_level_circuit_in_band_b_ffffc5be == 1) {
    dtc_set_fault_x0(0x35,2);
  }
  if (fuel_level_sender_b_high_fault_ffffc5bc == '\x01') {
    uVar1 = dtc_set_fault_x0(0x37,1);
  }
  else {
    uVar1 = (uint)fuel_level_circuit_in_band_b_ffffc5be;
    if (uVar1 == 1) {
      uVar1 = dtc_set_fault_x0(0x37,2);
    }
  }
  return uVar1;
}


