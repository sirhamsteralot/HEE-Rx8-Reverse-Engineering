/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_sender_a_fault_check [high]: Sender-A (CAN 0x430 byte 1, 0xffffc001) circuit monitor: when 0xffffc000 == 0xff (pools 0x3ba76 = 0xc000, 0x3ba72 = 0x00ff, cmp/eq at 0x3ba16): 0xffffc5ad = c001 < 0x80 (ROM[0x7ab7d] via pool 0x3ba9c, cmp/ge at 0x3ba24), 0xffffc5ae = c001 > 0x80 (ROM[0x7ab7c] via pool 0x3ba98, cmp/gt at 0x3ba36). When 0xffffd1c5 == 1 (pool 0x3ba84): re-arm 0xffffc5a8/c5a9 = 0x27 = 39 (ROM[0x7ab7e] via pool 0x3baa0) and clear flags. Else if battery 0xffffb590 (pool 0x3ba74) outside [11.0, 16.0] (f32 ROM[0x7ab94]/[0x7ab98], pools 0x3bbb0/0x3bbb4) or 0xffffd1ad == 1 (pool 0x3bba6): re-arm counters. Else if c000 == 0xff: low branch (c5ad): if c5a8 == 0 and no stored fault id 0x34 (jsr 0x66a00 pool 0x3bbb8) -> 0xffffc5af = 1, else c5a8--; high branch (c5ae): id 0x36 (pool 0x3bbbc) -> 0xffffc5b0 = 1 else c5a9--. Else (c000 valid): re-arm, and if c001 is exactly 0x80-bounded band with no faults 0x34/0x36 -> 0xffffc5b2 = 1, c5af = c5b0 = 0, c5b1 = 0; finally if c5af || c5b0 -> 0xffffc5b1 = 1, c5b2 = 0. Called from 0x3957c.
 * RAM 0xffffc001 candidate_fuel_sender_a_raw (uint8): CAN 0x430 byte 1 (via shadow 0xffffc004, mov.w pool 0x32dcc = 0xc001): used as low/high reference when the level byte is 0xff -- c001 < 0x80 (ROM[0x7ab7d], cmp/ge at 0x3ba24) -> low (P0462, id 0x34), c001 > 0x80 (ROM[0x7ab7c], cmp/gt at 0x3ba36) -> high (P0463, id 0x36) in 0x3b9ea; also feeds 0x5a2f4 (pool 0x5a33c = 0xc001). Sender-rheostat meaning is unproven from firmware alone (candidate_).
 * RAM 0xffffc5a8 fuel_level_sender_a_debounce_lo (uint8): Sender-A low debounce counter, primed 0x27 = 39 (ROM[0x7ab7e], pools 0x3b71c/0x3baa0); counted down in 0x3b9ea while c000 == 0xff and battery 0xffffb590 in [11.0, 16.0] (f32 ROM[0x7ab94]/[0x7ab98]); pool 0x3ba80.
 * RAM 0xffffc5a9 fuel_level_sender_a_debounce_hi (uint8): Sender-A high debounce counter, primed 0x27 (ROM[0x7ab7e]); counted down in the c5ae branch of 0x3b9ea; pool 0x3ba7e.
 * RAM 0xffffc5ad fuel_level_sender_a_low (uint8): c001 < 0x80 flag computed in 0x3b9ea when c000 == 0xff (ROM[0x7ab7d], cmp/ge at 0x3ba24); pool 0x3ba7c.
 * RAM 0xffffc5ae fuel_level_sender_a_high (uint8): c001 > 0x80 flag computed in 0x3b9ea (ROM[0x7ab7c], cmp/gt at 0x3ba36); pool 0x3ba7a.
 * RAM 0xffffc5b1 fuel_level_circuit_fault_active (uint8): Aggregate set by 0x3b9ea when c5af || c5b0 (sender-A fault pending); also set by 0x3bd60 path (c5bb || c5bc); pool 0x3c01a region / 0x3ba68.
 * RAM 0xffffc5b2 fuel_level_circuit_in_band (uint8): Set by 0x3b9ea when c000 is valid and c001 sits in the 0x80 band with no stored faults 0x34/0x36; cleared on fault; pool 0x3ba6c.
 */
/* ROM address: 0x0003b9ea; body bytes: 394; decompiled */

char fuel_level_sender_a_fault_check(void)

{
  char cVar1;
  
  if (fuel_level_raw_u8_ffffc000 == -1) {
    fuel_level_sender_a_low_ffffc5ad = candidate_fuel_sender_a_raw_ffffc001 < 0x80;
    if (candidate_fuel_sender_a_raw_ffffc001 < 0x81) {
      fuel_level_sender_a_high_ffffc5ae = '\0';
    }
    else {
      fuel_level_sender_a_high_ffffc5ae = '\x01';
    }
  }
  else {
    fuel_level_sender_a_low_ffffc5ad = false;
    fuel_level_sender_a_high_ffffc5ae = '\0';
  }
  if (DAT_ffffd1c5 == '\x01') {
    fuel_level_sender_a_debounce_lo_ffffc5a8 = '\'';
    fuel_level_sender_a_debounce_hi_ffffc5a9 = '\'';
    fuel_level_sender_a_low_fault_ffffc5af = '\0';
    fuel_level_sender_a_high_fault_ffffc5b0 = '\0';
    fuel_level_circuit_fault_active_ffffc5b1 = 0;
    fuel_level_circuit_in_band_ffffc5b2 = 0;
    cVar1 = '\x01';
  }
  else {
    if (((inferred_battery_voltage_ffffb590 < 11.0) || (16.0 < inferred_battery_voltage_ffffb590)) || (DAT_ffffd1ad == '\x01')) {
      fuel_level_sender_a_debounce_lo_ffffc5a8 = '\'';
      fuel_level_sender_a_debounce_hi_ffffc5a9 = '\'';
    }
    else if (fuel_level_raw_u8_ffffc000 == -1) {
      if ((bool)fuel_level_sender_a_low_ffffc5ad == true) {
        if (fuel_level_sender_a_debounce_lo_ffffc5a8 == '\0') {
          cVar1 = ref_getFaultStatus__(0x34);
          if (cVar1 == '\0') {
            fuel_level_sender_a_low_fault_ffffc5af = '\x01';
          }
        }
        else {
          fuel_level_sender_a_debounce_lo_ffffc5a8 = fuel_level_sender_a_debounce_lo_ffffc5a8 + -1;
        }
      }
      if (fuel_level_sender_a_high_ffffc5ae == '\x01') {
        if (fuel_level_sender_a_debounce_hi_ffffc5a9 == '\0') {
          cVar1 = ref_getFaultStatus__(0x36);
          if (cVar1 == '\0') {
            fuel_level_sender_a_high_fault_ffffc5b0 = '\x01';
          }
        }
        else {
          fuel_level_sender_a_debounce_hi_ffffc5a9 = fuel_level_sender_a_debounce_hi_ffffc5a9 + -1;
        }
      }
    }
    else {
      fuel_level_sender_a_debounce_lo_ffffc5a8 = '\'';
      fuel_level_sender_a_debounce_hi_ffffc5a9 = '\'';
      if (((0x7f < candidate_fuel_sender_a_raw_ffffc001) && (candidate_fuel_sender_a_raw_ffffc001 < 0x81)) &&
         ((cVar1 = ref_getFaultStatus__(0x34), cVar1 == '\0' &&
          (cVar1 = ref_getFaultStatus__(0x36), cVar1 == '\0')))) {
        fuel_level_circuit_in_band_ffffc5b2 = 1;
        fuel_level_sender_a_low_fault_ffffc5af = '\0';
        fuel_level_sender_a_high_fault_ffffc5b0 = '\0';
        fuel_level_circuit_fault_active_ffffc5b1 = 0;
      }
    }
    cVar1 = '\x01';
    if ((fuel_level_sender_a_low_fault_ffffc5af == '\x01') || (cVar1 = fuel_level_sender_a_high_fault_ffffc5b0, fuel_level_sender_a_high_fault_ffffc5b0 == '\x01')) {
      fuel_level_circuit_fault_active_ffffc5b1 = 1;
      fuel_level_circuit_in_band_ffffc5b2 = 0;
    }
  }
  return cVar1;
}


