/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_debounce_tick [high]: 22-byte body: if 0xffffc58f != 0 decrement it (pool for 0xffffc58f at 0x3b57a region; cmp/pl + add -1). Called first in the 0x3957c monitor section.
 * RAM 0xffffc58f fuel_level_debounce_counter (uint8): Single countdown ticked by 0x3b564 (decrement when non-zero) each 0x3957c pass; pool at 0x3b57a region.
 */
/* ROM address: 0x0003b564; body bytes: 22; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003b998 (22 bytes). Names prefixed ref_
   are inherited hypotheses. */

void fuel_level_debounce_tick(void)

{
  if (fuel_level_debounce_counter_ffffc58f != '\0') {
    fuel_level_debounce_counter_ffffc58f = fuel_level_debounce_counter_ffffc58f + -1;
  }
  return;
}


