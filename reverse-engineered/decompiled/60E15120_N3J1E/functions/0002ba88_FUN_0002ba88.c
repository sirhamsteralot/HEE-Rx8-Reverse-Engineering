/* [ADDITIONAL SOURCE REVIEW]
 * expander_ch1_bit5_debounce_update [medium]: Calls 0x70ac(1) directly (pool 0x2baf0), tst 0x20 at 0x2ba9e (ch1 bit5). Counters 0xffffbc06/0xffffbc08 vs threshold ROM 0x775b4 = 0x0010 (16) -> flag 0xffffbc04 (active high). Emulator-verified polarity; vehicle-side meaning of bit5 unidentified (board routing D2).
 * RAM 0xffffbc06 candidate_expander_ch1_bit5_counter_a (uint16): Counter for 0xffffbc04 (pool 0x2baf6 region in 0x2ba88).
 * RAM 0xffffbc08 candidate_expander_ch1_bit5_counter_b (uint16): Counter for 0xffffbc04 (pool 0x2bafa region in 0x2ba88).
 */
/* ROM address: 0x0002ba88; body bytes: 94; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002c1dc (94 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_expander_ch1_bit5_debounce_update(void)

{
  uint uVar1;
  
  uVar1 = sci0_gpio_expander_read(1);
  if ((uVar1 & 0x20) == 0) {
    if (0xf < candidate_expander_ch1_bit5_counter_b_ffffbc08) {
      candidate_expander_ch1_bit5_debounced_ffffbc04 = 0;
    }
    candidate_expander_ch1_bit5_counter_b_ffffbc08 = saturating_add16((int)(short)candidate_expander_ch1_bit5_counter_b_ffffbc08,1);
    candidate_expander_ch1_bit5_counter_a_ffffbc06 = 0;
  }
  else {
    if (0xf < candidate_expander_ch1_bit5_counter_a_ffffbc06) {
      candidate_expander_ch1_bit5_debounced_ffffbc04 = 1;
    }
    candidate_expander_ch1_bit5_counter_a_ffffbc06 = saturating_add16((int)(short)candidate_expander_ch1_bit5_counter_a_ffffbc06,1);
    candidate_expander_ch1_bit5_counter_b_ffffbc08 = 0;
  }
  return;
}


