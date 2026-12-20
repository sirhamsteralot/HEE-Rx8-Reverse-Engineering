/* [ADDITIONAL SOURCE REVIEW]
 * misfire_threshold_check_rpm [high]: Speed-method confirmation of the PREVIOUS firing flag DAT_ffffba24[1-(b660&1)] (mov.b @(0x1,r5) at 0x44828): clears it when DAT_ffffba48 > DAT_ffffcb8c*DAT_ffffba44 (fcmp/gt 0x44840) or DAT_ffffba40 > DAT_ffffcb90*DAT_ffffba44 (0x4484a) -- before/after-neighbor isolation around the flagged firing; on survival keeps the flag and bumps counters DAT_ffffcb78/0xffffcb7a (0x2460) when DAT_ffffd1c5==0 (d1c5==1 zeroes them at entry, 0x447f4-0x447fc). cb8c/cb90 = speed ratios from tbl 0x6b9f4/0x6ba00 via 0x44a78 -- all cells 0.0 in this ROM (cells @ 0x7c46c/0x7c4cc), so the speed method cannot confirm here. Pools verified: 0x4487e=0xcb78, 0x44880=0xcb7a, 0x44886=0xba44, 0x44888=0xcb8c, 0x4488a=0xcb90, 0x44894=0xffffba24, 0x4488c=0xb660, 0x4488e=0xba48, 0x44890=0xba40, 0x44898=0x2460. Called from 0x287aa.
 * RAM 0xffffcb78 misfire_rpm_counter_a (uint16): Speed-method confirmation counter cat, bumped by 0x447e2 while the previous firing flag survives the neighbor isolation (speed ratios cb8c/cb90 are all 0.0, so this counter effectively never bumps); snapshotted to cb80 by 0x4493a and into b690 by 0x26aa0.
 * RAM 0xffffcb7a misfire_rpm_counter_b (uint16): Speed-method confirmation counter emis (0x447e2); snapshotted into b692 by 0x26aa0 at ba9e==2000.
 */
/* ROM address: 0x000447e2; body bytes: 152; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00043ffe (152 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint misfire_threshold_check_rpm(void)

{
  uint uVar1;
  undefined2 *puVar2;
  uint in_r7;
  
  if (DAT_ffffd1c5 == '\x01') {
    misfire_rpm_counter_a_ffffcb78 = 0;
    misfire_rpm_counter_b_ffffcb7a = 0;
  }
  puVar2 = &sector_parity_bank_ffffb660;
  if ((sector_parity_bank_ffffb660 & 1) == 0) {
    puVar2 = (undefined2 *)(int)DAT_ffffba25;
    in_r7 = 1;
  }
  else if ((sector_parity_bank_ffffb660 & 1) == 1) {
    puVar2 = (undefined2 *)(int)misfire_event_flag_a_ffffba24;
    in_r7 = 0;
  }
  uVar1 = (uint)puVar2 & 0xff;
  if (uVar1 == 1) {
    if ((misfire_threshold_rpm_a_ffffcb8c * misfire_excess_deviation_delayed_ffffba44 < DAT_ffffba48) || (misfire_threshold_rpm_b_ffffcb90 * misfire_excess_deviation_delayed_ffffba44 < misfire_excess_deviation_ffffba40)
       ) {
      uVar1 = in_r7 & 0xffff;
      (&misfire_event_flag_a_ffffba24)[uVar1] = 0;
    }
    else if (DAT_ffffd1c5 == '\0') {
      misfire_rpm_counter_a_ffffcb78 = rx8_add_u16_saturate((int)misfire_rpm_counter_a_ffffcb78,1);
      uVar1 = rx8_add_u16_saturate((int)misfire_rpm_counter_b_ffffcb7a,1);
      misfire_rpm_counter_b_ffffcb7a = (short)uVar1;
    }
  }
  return uVar1;
}


