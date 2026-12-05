/* [ADDITIONAL SOURCE REVIEW]
 * ac_wot_cut_calc [high]: Wide-open-throttle A/C cut flag 0xffffbd72 (pool 0x2eb78): set to 1 only on a rising edge through 60.06 - inferred_throttle_position 0xffffad44 (pool 0x2eb60) >= 60.06 (ROM 0x774d4, pool 0x2eb90) while the previous sample 0xffffbd78 (pool 0x2eb94) is below 60.06 - with counter 0xffffbd6c (pool 0x2eb88) > 0x9c (ROM 0x774ac, pool 0x2eb8c); the set also clears that counter. Otherwise bd72 is cleared when the counter is > 0x9c without the edge, when TP <= 45.045 (ROM 0x774d8, pool 0x2ecac), or when TP > 45.045 with counter > 0x5e (ROM 0x774ae, pool 0x2ecb0) and A/C switch 0xffffbdb8 == 1 (pool 0x2ec94), and keeps its previous value in the remaining cases (branch block 0x2eb36/0x2eb98); counter saturating (helper 0x2478 pool 0x2eb84), bd78 latches TP (pool 0x2ecb8).
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x0002eb1c; body bytes: 126; decompiled */

void ac_wot_cut_calc(void)

{
  float snapshot_inferred_throttle_position_ffffad44;
  
  if (((DAT_ffffbd6c < 0x9d) || (60.06 <= DAT_ffffbd78)) || (inferred_throttle_position_ffffad44 < 60.06)) {
    if (((0x9c < DAT_ffffbd6c) || (inferred_throttle_position_ffffad44 <= 45.045)) ||
       ((0x5e < DAT_ffffbd6c && (inferred_ram_bdb8_ffffbdb8_ffffbdb8 == '\x01')))) {
      ac_wot_cut_active_ffffbd72 = 0;
    }
  }
  else {
    ac_wot_cut_active_ffffbd72 = 1;
    DAT_ffffbd6c = 0;
  }
  snapshot_inferred_throttle_position_ffffad44 = inferred_throttle_position_ffffad44;
  DAT_ffffbd6c = rx8_add_u16_saturate((int)(short)DAT_ffffbd6c,1);
  DAT_ffffbd78 = snapshot_inferred_throttle_position_ffffad44;
  return;
}


