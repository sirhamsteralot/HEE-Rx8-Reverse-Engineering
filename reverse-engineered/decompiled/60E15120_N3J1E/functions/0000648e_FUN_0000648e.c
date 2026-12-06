/* [ADDITIONAL SOURCE REVIEW]
 * task8_entry [high]: task[8] entry (task table 0x4990 rec[8] u32 entry @0x4a18 = 0x648e): vehicle_inputs_sticky_update, 0x759e, 0xb3aa, ref_readECMVoltage__, ref_getRearO2Voltage, 0x114d0, tail jmp ref_taskEndRoutine_.
 */
/* ROM address: 0x0000648e; body bytes: 44; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0000648e (44 bytes). Names prefixed ref_
   are inherited hypotheses. */

void task8_entry(void)

{
  vehicle_inputs_sticky_update();
  FUN_0000759e();
  plate_tp_range_check_and_scaling();
  ref_readECMVoltage__();
  ref_getRearO2Voltage();
  task8_sub_batch();
  ref_taskEndRoutine_();
  return;
}


