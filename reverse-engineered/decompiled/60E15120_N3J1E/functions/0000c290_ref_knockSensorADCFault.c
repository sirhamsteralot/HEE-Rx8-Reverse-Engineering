/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffff9f0e adc_an21_knock_reference_raw (uint16): ADDR21 result word (0xfffff832); the knock front end compares it against the window words 0x6c17c/0x6c17e in 0xc290 to derive the knock sensor fault.
 */
/* ROM address: 0x0000c290; body bytes: 52; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0000c290 (52 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ref_knockSensorADCFault(void)

{
  if (adc_an21_knock_reference_raw_ffff9f0e < 0xc831) {
    if (adc_an21_knock_reference_raw_ffff9f0e < 0x3ef9) {
      knock_sensor_fault_status_ffffa325 = 2;
    }
    else {
      knock_sensor_fault_status_ffffa325 = 0;
    }
  }
  else {
    knock_sensor_fault_status_ffffa325 = 1;
  }
  return;
}


