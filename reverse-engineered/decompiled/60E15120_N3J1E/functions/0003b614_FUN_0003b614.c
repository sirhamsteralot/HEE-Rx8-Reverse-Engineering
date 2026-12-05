/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_monitor_state_init [high]: Init of the monitor state (called from init batch 0x38a18): 0xffffc5a4 = ROM[0x7ab80] = 0x1b (pool 0x3b714), 0xffffc5a5 = ROM[0x7ab7f] = 0x06 (pool 0x3b718), 0xffffc59c = 0xffffc5a0 = 0xffffcf8c (pools 0x3b6f8/0x3b6fc), 0xffffc5a6 = 0xffffc5a7 = ROM[0x7ab81] = 0x02 (pool 0x3b71c), 0xffffc5a8 = 0xffffc5a9 = ROM[0x7ab7e] = 0x27 (pool 0x3b71c/0x3b720), 0xffffc5aa = 0xffffc5ab = ROM[0x7ab84] = 0x27 (pool 0x3b724).
 */
/* ROM address: 0x0003b614; body bytes: 72; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003ba48 (72 bytes). Names prefixed ref_
   are inherited hypotheses. */

void fuel_level_monitor_state_init(void)

{
  fuel_level_pace_counter_a_ffffc5a4 = 0x1b;
  fuel_level_pace_counter_b_ffffc5a5 = 6;
  fuel_level_tracked_min_ffffc59c = fuel_level_percent_raw_ffffcf8c;
  fuel_level_tracked_max_ffffc5a0 = fuel_level_percent_raw_ffffcf8c;
  fuel_level_min_slew_counter_ffffc5a6 = 2;
  fuel_level_max_slew_counter_ffffc5a7 = 2;
  fuel_level_sender_a_debounce_lo_ffffc5a8 = 0x27;
  fuel_level_sender_a_debounce_hi_ffffc5a9 = 0x27;
  fuel_level_sender_b_debounce_lo_ffffc5aa = 0x27;
  fuel_level_sender_b_debounce_hi_ffffc5ab = 0x27;
  return;
}


