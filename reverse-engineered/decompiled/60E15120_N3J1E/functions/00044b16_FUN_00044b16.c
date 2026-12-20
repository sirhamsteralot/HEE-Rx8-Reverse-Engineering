/* [ADDITIONAL SOURCE REVIEW]
 * misfire_400_threshold [medium]: At DAT_ffffba9c == 400: DAT_ffffcba2 = DAT_ffffcb84 (min over the window of 3D tbl 0x6b9e0 via 0x4499c) when fuel DAT_ffffcf90 >= 0.0, else 100 (u16 @ ROM 0x7c5bc via pool 0x44b9c) -- the low-fuel branch is dead in this ROM because the low-fuel cal is 0.0 (float @ ROM 0x7c5c0, fcmp/gt at 0x44b2e). Pools: 0x44b94=0xffffcba2, 0x44b92=0xcb84, 0x44b9c=0x7c5bc. Called from 0x287aa.
 */
/* ROM address: 0x00044b16; body bytes: 48; decompiled */

void candidate_misfire_400_threshold(void)

{
  if (misfire_window_400_ffffba9c == 400) {
    if (fuel_level_percent_filtered_ffffcf90 < 0.0) {
      DAT_ffffcba2 = 100;
    }
    else {
      DAT_ffffcba2 = DAT_ffffcb84;
    }
  }
  return;
}


