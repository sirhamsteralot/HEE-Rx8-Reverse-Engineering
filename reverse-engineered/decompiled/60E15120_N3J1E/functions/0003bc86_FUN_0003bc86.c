/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_fault_aggregate [high]: Aggregates the monitor flags (called from 0x3957c): if 0xffffd1c5 == 1 (pool 0x3bcc8) -> 0xffffc5b5 = 0, 0xffffc5b6 = 0; else if none of 0xffffc5b1 (pool 0x3bcca)/0xffffc5bd (pool 0x3bcda)/0xffffc5b3 (pool 0x3bcda region) is set: return 0xffffc5b2, else 0xffffc5be, else 0xffffc5b4, else c5b5 = 0, c5b6 = 1; else 0xffffc5b5 = 1, 0xffffc5b6 = 0. Pools 0x3bcd6/0x3bcd8 for c5b5/c5b6.
 * RAM 0xffffc5b5 fuel_level_fault_aggregate_a (uint8): Aggregate output of 0x3bc86 (set when any monitor fault flag is active); pool 0x3bcd6.
 * RAM 0xffffc5b6 fuel_level_fault_aggregate_b (uint8): Aggregate output of 0x3bc86 (set when no fault is active and the in-band flag returned); pool 0x3bcd8.
 */
/* ROM address: 0x0003bc86; body bytes: 106; decompiled */

char fuel_level_fault_aggregate(void)

{
  if (DAT_ffffd1c5 == '\x01') {
    fuel_level_fault_aggregate_a_ffffc5b5 = 0;
  }
  else {
    if (((fuel_level_circuit_fault_active_ffffc5b1 != '\x01') && (fuel_level_circuit_fault_active_b_ffffc5bd != '\x01')) && (fuel_level_p0461_fault_ffffc5b3 != '\x01')) {
      if (fuel_level_circuit_in_band_ffffc5b2 != '\x01') {
        return fuel_level_circuit_in_band_ffffc5b2;
      }
      if (fuel_level_circuit_in_band_b_ffffc5be != '\x01') {
        return fuel_level_circuit_in_band_b_ffffc5be;
      }
      if (fuel_level_p0461_ok_ffffc5b4 != '\x01') {
        return fuel_level_p0461_ok_ffffc5b4;
      }
      fuel_level_fault_aggregate_a_ffffc5b5 = 0;
      fuel_level_fault_aggregate_b_ffffc5b6 = 1;
      return '\x01';
    }
    fuel_level_fault_aggregate_a_ffffc5b5 = 1;
  }
  fuel_level_fault_aggregate_b_ffffc5b6 = 0;
  return '\x01';
}


