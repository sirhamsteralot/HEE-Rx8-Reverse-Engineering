/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_minmax_track [high]: Tracks min 0xffffc59c / max 0xffffc5a0 of 0xffffcf8c (pools 0x3b95a/0x3b950/0x3b952/0x3b95c/0x3b95e): slew-limited by 0.0625 (f32 ROM[0x7aba0], pool 0x3ba8c) via 0x23f4 rx8_min_float (pool 0x3ba90) with 2-pass debounce counters 0xffffc5a6/c5a7 (init ROM[0x7ab81] = 0x02, pool 0x3b974); resets both to cf8c when 0xffffd1c5 or 0xffffd1ad == 1 (pools 0x3b948/0x3b94a). Called from 0x39ca8.
 * RAM 0xffffc59c fuel_level_tracked_min (float32): Running min of 0xffffcf8c, slew-limited to 0.0625/pass (f32 ROM[0x7aba0], pool 0x3ba8c) with 2-pass debounce 0xffffc5a6; init 0x3b614 pool 0x3b6fa.
 * RAM 0xffffc5a0 fuel_level_tracked_max (float32): Running max of 0xffffcf8c, slew-limited to 0.0625/pass with 2-pass debounce 0xffffc5a7; init 0x3b614 pool 0x3b6fc; span vs c59c compared against 200.0 in 0x3b854 (f32 ROM[0x7ab9c]).
 * RAM 0xffffc5a6 fuel_level_min_slew_counter (uint8): 2-pass debounce counter for the min slew in 0x3b906; init 0x02 (ROM[0x7ab81], pool 0x3b71c), pool 0x3b95c.
 * RAM 0xffffc5a7 fuel_level_max_slew_counter (uint8): 2-pass debounce counter for the max slew in 0x3b906; init 0x02, pool 0x3b95e.
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x0003b906; body bytes: 176; decompiled */

uint fuel_level_minmax_track(void)

{
  uint uVar1;
  uint extraout_r0;
  uint extraout_r0_00;
  float snapshot_DAT_ffffcf8c;
  
  uVar1 = 1;
  if ((DAT_ffffd1c5 == '\x01') || (uVar1 = (uint)DAT_ffffd1ad, uVar1 == 1)) {
    fuel_level_tracked_min_ffffc59c = fuel_level_percent_raw_ffffcf8c;
    fuel_level_tracked_max_ffffc5a0 = fuel_level_percent_raw_ffffcf8c;
    fuel_level_min_slew_counter_ffffc5a6 = '\x02';
    fuel_level_max_slew_counter_ffffc5a7 = '\x02';
  }
  else {
    snapshot_DAT_ffffcf8c = fuel_level_percent_raw_ffffcf8c;
    if (fuel_level_tracked_min_ffffc59c <= fuel_level_percent_raw_ffffcf8c) {
      if (fuel_level_min_slew_counter_ffffc5a6 == '\0') {
        fuel_level_min_slew_counter_ffffc5a6 = '\x02';
        fuel_level_tracked_min_ffffc59c = rx8_min_float(fuel_level_tracked_min_ffffc59c + 0.0625,fuel_level_percent_raw_ffffcf8c);
        uVar1 = extraout_r0;
      }
      else {
        fuel_level_min_slew_counter_ffffc5a6 = fuel_level_min_slew_counter_ffffc5a6 + -1;
      }
    }
    else {
      fuel_level_min_slew_counter_ffffc5a6 = '\x02';
      fuel_level_tracked_min_ffffc59c = fuel_level_percent_raw_ffffcf8c;
    }
    if (snapshot_DAT_ffffcf8c <= fuel_level_tracked_max_ffffc5a0) {
      if (fuel_level_max_slew_counter_ffffc5a7 == '\0') {
        fuel_level_max_slew_counter_ffffc5a7 = '\x02';
        fuel_level_tracked_max_ffffc5a0 = rx8_max_float(fuel_level_tracked_max_ffffc5a0 - 0.0625,snapshot_DAT_ffffcf8c);
        uVar1 = extraout_r0_00;
      }
      else {
        fuel_level_max_slew_counter_ffffc5a7 = fuel_level_max_slew_counter_ffffc5a7 + -1;
      }
    }
    else {
      fuel_level_max_slew_counter_ffffc5a7 = '\x02';
      fuel_level_tracked_max_ffffc5a0 = snapshot_DAT_ffffcf8c;
    }
  }
  return uVar1;
}


