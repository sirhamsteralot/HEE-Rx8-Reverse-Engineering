/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_sender_b_fault_check [high]: Sender-B (CAN 0x430 byte 2, 0xffffc002, pool 0x3bdfc) circuit monitor, same shape as 0x3b9ea: c000 == 0xff (pools 0x3bdfa/0x3bdfe) -> 0xffffc5b9 = c002 < 0x80 (ROM[0x7ab83] pool 0x3be14), 0xffffc5ba = c002 > 0x80 (ROM[0x7ab82] pool 0x3be10); battery gate 0xffffb590 (pool 0x3bdf8) in [11.0, 16.0] (pools 0x3bf28/0x3bf2c); fault ids 0x35 (pool 0x3bf30) and 0x37 (jsr 0x66a00 pool 0x3bf38) -> flags 0xffffc5bb/c5bc, aggregate 0xffffc5bd/c5be, debounce counters 0xffffc5aa/c5ab primed 0x27 (ROM[0x7ab84] pool 0x3be18). Called from 0x3957c.
 * RAM 0xffffc002 candidate_fuel_sender_b_raw (uint8): CAN 0x430 byte 2 (via shadow 0xffffc005, mov.w pool 0x32dce = 0xc002): same role as c001 in 0x3bd60 with ROM[0x7ab82]/[0x7ab83] thresholds and fault ids 0x35/0x37 (P0462/P0463); also feeds 0x5a2f4 (pool 0x5a33e = 0xc002). candidate_.
 * RAM 0xffffc5aa fuel_level_sender_b_debounce_lo (uint8): Sender-B low debounce counter, primed 0x27 (ROM[0x7ab84], pool 0x3b724); counted down in 0x3bd60; pool 0x3be08.
 * RAM 0xffffc5ab fuel_level_sender_b_debounce_hi (uint8): Sender-B high debounce counter, primed 0x27; counted down in 0x3bd60; pool 0x3be06.
 * RAM 0xffffc5b9 fuel_level_sender_b_low (uint8): c002 < 0x80 flag computed in 0x3bd60 when c000 == 0xff (ROM[0x7ab83], pool 0x3be14); pool 0x3be02.
 * RAM 0xffffc5ba fuel_level_sender_b_high (uint8): c002 > 0x80 flag computed in 0x3bd60 (ROM[0x7ab82], pool 0x3be10); pool 0x3be00.
 * RAM 0xffffc5bd fuel_level_circuit_fault_active_b (uint8): Aggregate set by 0x3bd60 when c5bb || c5bc; read by 0x3b854/0x3bc86; pool 0x3be0c.
 * RAM 0xffffc5be fuel_level_circuit_in_band_b (uint8): Set by 0x3bd60 when c002 is in the 0x80 band with no faults; pool 0x3bdea.
 */
/* ROM address: 0x0003bd60; body bytes: 394; decompiled */

char fuel_level_sender_b_fault_check(void)

{
  char cVar1;
  
  if (fuel_level_raw_u8_ffffc000 == -1) {
    fuel_level_sender_b_low_ffffc5b9 = candidate_fuel_sender_b_raw_ffffc002 < 0x80;
    if (candidate_fuel_sender_b_raw_ffffc002 < 0x81) {
      fuel_level_sender_b_high_ffffc5ba = '\0';
    }
    else {
      fuel_level_sender_b_high_ffffc5ba = '\x01';
    }
  }
  else {
    fuel_level_sender_b_low_ffffc5b9 = false;
    fuel_level_sender_b_high_ffffc5ba = '\0';
  }
  if (DAT_ffffd1c5 == '\x01') {
    fuel_level_sender_b_debounce_lo_ffffc5aa = '\'';
    fuel_level_sender_b_debounce_hi_ffffc5ab = '\'';
    fuel_level_sender_b_low_fault_ffffc5bb = '\0';
    fuel_level_sender_b_high_fault_ffffc5bc = '\0';
    fuel_level_circuit_fault_active_b_ffffc5bd = 0;
    fuel_level_circuit_in_band_b_ffffc5be = 0;
    cVar1 = '\x01';
  }
  else {
    if (((inferred_battery_voltage_ffffb590 < 11.0) || (16.0 < inferred_battery_voltage_ffffb590)) || (DAT_ffffd1ad == '\x01')) {
      fuel_level_sender_b_debounce_lo_ffffc5aa = '\'';
      fuel_level_sender_b_debounce_hi_ffffc5ab = '\'';
    }
    else if (fuel_level_raw_u8_ffffc000 == -1) {
      if ((bool)fuel_level_sender_b_low_ffffc5b9 == true) {
        if (fuel_level_sender_b_debounce_lo_ffffc5aa == '\0') {
          cVar1 = ref_getFaultStatus__(0x35);
          if (cVar1 == '\0') {
            fuel_level_sender_b_low_fault_ffffc5bb = '\x01';
          }
        }
        else {
          fuel_level_sender_b_debounce_lo_ffffc5aa = fuel_level_sender_b_debounce_lo_ffffc5aa + -1;
        }
      }
      if (fuel_level_sender_b_high_ffffc5ba == '\x01') {
        if (fuel_level_sender_b_debounce_hi_ffffc5ab == '\0') {
          cVar1 = ref_getFaultStatus__(0x37);
          if (cVar1 == '\0') {
            fuel_level_sender_b_high_fault_ffffc5bc = '\x01';
          }
        }
        else {
          fuel_level_sender_b_debounce_hi_ffffc5ab = fuel_level_sender_b_debounce_hi_ffffc5ab + -1;
        }
      }
    }
    else {
      fuel_level_sender_b_debounce_lo_ffffc5aa = '\'';
      fuel_level_sender_b_debounce_hi_ffffc5ab = '\'';
      if ((0x7f < candidate_fuel_sender_b_raw_ffffc002) && (candidate_fuel_sender_b_raw_ffffc002 < 0x81)) {
        fuel_level_circuit_in_band_b_ffffc5be = 1;
        fuel_level_sender_b_low_fault_ffffc5bb = '\0';
        fuel_level_sender_b_high_fault_ffffc5bc = '\0';
        fuel_level_circuit_fault_active_b_ffffc5bd = 0;
      }
    }
    if (((fuel_level_sender_b_low_fault_ffffc5bb == '\x01') || (cVar1 = fuel_level_sender_b_high_fault_ffffc5bc, fuel_level_sender_b_high_fault_ffffc5bc == '\x01')) &&
       ((cVar1 = ref_getFaultStatus__(0x35), cVar1 == '\0' &&
        (cVar1 = ref_getFaultStatus__(0x37), cVar1 == '\0')))) {
      fuel_level_circuit_fault_active_b_ffffc5bd = 1;
      fuel_level_circuit_in_band_b_ffffc5be = 0;
    }
  }
  return cVar1;
}


