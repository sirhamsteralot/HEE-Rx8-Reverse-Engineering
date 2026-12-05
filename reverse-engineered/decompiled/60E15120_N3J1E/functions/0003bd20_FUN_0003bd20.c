/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_pacing_flags [high]: Folds the pacing counters (called from 0x3957c): if 0xffffd1c5 == 1 (pool 0x3bdf2) -> 0xffffc5b7 = 0, 0xffffc5b8 = 0; else 0xffffc5b8 = (0xffffc5a5 == 0) (pool 0x3bdf4); if c5b8 -> 0xffffc5b7 = 0, elif 0xffffc5a4 == 0 (pool 0x3bdf6) -> 0xffffc5b7 = 1. Pools 0x3bdee/0x3bdf0 for c5b7/c5b8.
 * RAM 0xffffc5b7 fuel_level_pacing_flag_a (uint8): Set by 0x3bd20 when pace counter 0xffffc5a4 reaches 0 (and c5a5 != 0); pool 0x3bdee.
 * RAM 0xffffc5b8 fuel_level_pacing_flag_b (uint8): Set by 0x3bd20 when pace counter 0xffffc5a5 reaches 0; pool 0x3bdf0.
 */
/* ROM address: 0x0003bd20; body bytes: 64; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003c154 (64 bytes). Names prefixed ref_
   are inherited hypotheses. */

char fuel_level_pacing_flags(void)

{
  char cVar1;
  
  if (DAT_ffffd1c5 == '\x01') {
    fuel_level_pacing_flag_a_ffffc5b7 = 0;
    fuel_level_pacing_flag_b_ffffc5b8 = '\0';
    cVar1 = '\x01';
  }
  else {
    if (fuel_level_pace_counter_b_ffffc5a5 == '\0') {
      fuel_level_pacing_flag_b_ffffc5b8 = '\x01';
    }
    cVar1 = fuel_level_pacing_flag_b_ffffc5b8;
    if (fuel_level_pacing_flag_b_ffffc5b8 == '\x01') {
      fuel_level_pacing_flag_a_ffffc5b7 = 0;
    }
    else if (fuel_level_pace_counter_a_ffffc5a4 == '\0') {
      fuel_level_pacing_flag_a_ffffc5b7 = 1;
    }
  }
  return cVar1;
}


