/* [ADDITIONAL SOURCE REVIEW]
 * task8_sub_batch [high]: task[8] sub-batch called from 0x648e: 0x19950, 0x38e12 evap_pressure_frontend_batch, 0x1447a, alternator_control_main_batch, 0x2374e, ref_CANHandler, immo_eeprom_key_read_kick, 0x5e5f4, candidate_immo_diag_bit_check, 0x38082.
 */
/* ROM address: 0x000114d0; body bytes: 62; decompiled */

void task8_sub_batch(void)

{
  FUN_00019950();
  evap_pressure_frontend_batch();
  FUN_0001447a();
  alternator_control_main_batch();
  FUN_0002374e();
  ref_CANHandler();
  immo_eeprom_key_read_kick();
  FUN_0005e5f4();
  candidate_immo_diag_bit_check();
  FUN_00038082();
  return;
}


