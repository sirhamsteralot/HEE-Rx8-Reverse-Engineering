/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_pacing_counters [high]: Pacing counters for the P0461 check: if 0xffffd1c5 (pool 0x3b948), 0xffffd1ad (pool 0x3b94a), 0xffffc5b1 (pool 0x3b94c) or 0xffffc5bd (pool 0x3b94e) == 1 -> 0xffffc5a4 = ROM[0x7ab80] = 0x1b (pool 0x3b964), 0xffffc5a5 = ROM[0x7ab7f] = 0x06 (pool 0x3b960); else compute span = 0xffffc5a0 - 0xffffc59c (pools 0x3b952/0x3b950, fsub at 0x3b89e) against 200.0 (f32 ROM[0x7ab9c], pool 0x3b968, fcmp/gt at 0x3b8a2); 0xffffc5a4 = 0x1b on the common path; 0xffffc5a5 = 0x06 while engine_running_timer 0xffffa424 <= 0x320 (w16 ROM[0x7ab8a], pool 0x3b96c, cmp/hi at 0x3b8b2) and vehicle speed 0xffffbbb4 <= 0 (pool 0x3b958, fcmp/gt at 0x3b8d6), else decremented by 0xff (pool 0x3b956, add at 0x3b8ca). Called from 0x39ca8 <- 0x11b08 <- task[15] 0x65da.
 * RAM 0xffffc5a4 fuel_level_pace_counter_a (uint8): Pacing counter primed 0x1b = 27 (ROM[0x7ab80], pools 0x3b714/0x3b964) by 0x3b614/0x3b854; re-armed whenever d1c5/d1ad/c5b1/c5bd is set; folded into 0xffffc5b7 by 0x3bd20.
 * RAM 0xffffc5a5 fuel_level_pace_counter_b (uint8): Pacing counter primed 0x06 (ROM[0x7ab7f], pools 0x3b718/0x3b960); held at 6 while engine_running_timer 0xffffa424 <= 0x320 (w16 ROM[0x7ab8a]) and vehicle speed 0xffffbbb4 <= 0, else counts down; folded into 0xffffc5b8 by 0x3bd20.
 */
/* ROM address: 0x0003b854; body bytes: 178; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003bc88 (178 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint fuel_level_pacing_counters(void)

{
  uint uVar1;
  
  uVar1 = 1;
  if ((((DAT_ffffd1c5 == '\x01') || (uVar1 = 1, DAT_ffffd1ad == '\x01')) ||
      (uVar1 = 1, fuel_level_circuit_fault_active_ffffc5b1 == '\x01')) || (uVar1 = (uint)fuel_level_circuit_fault_active_b_ffffc5bd, uVar1 == 1)) {
    fuel_level_pace_counter_a_ffffc5a4 = '\x1b';
    fuel_level_pace_counter_b_ffffc5a5 = '\x06';
  }
  else if (200.0 < fuel_level_tracked_max_ffffc5a0 - fuel_level_tracked_min_ffffc59c) {
    if ((0.0 < vehicle_speed_ffffbbb4) || (uVar1 = (uint)(short)engine_running_timer_ffffa424, uVar1 < 0x321)) {
      fuel_level_pace_counter_a_ffffc5a4 = '\x1b';
    }
    else if (fuel_level_pace_counter_a_ffffc5a4 != '\0') {
      fuel_level_pace_counter_a_ffffc5a4 = fuel_level_pace_counter_a_ffffc5a4 + -1;
    }
    fuel_level_pace_counter_b_ffffc5a5 = '\x06';
  }
  else {
    fuel_level_pace_counter_a_ffffc5a4 = '\x1b';
    if (engine_running_timer_ffffa424 < 0x321) {
      uVar1 = 6;
      fuel_level_pace_counter_b_ffffc5a5 = '\x06';
    }
    else {
      uVar1 = 0;
      if (fuel_level_pace_counter_b_ffffc5a5 != '\0') {
        uVar1 = 0xff;
        fuel_level_pace_counter_b_ffffc5a5 = fuel_level_pace_counter_b_ffffc5a5 + -1;
      }
    }
  }
  return uVar1;
}


