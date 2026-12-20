/* [ADDITIONAL SOURCE REVIEW]
 * misfire_sustained_window [high]: Noise counter (countMisfireNoise): counts a tick as noise when the fdt value sits in the band cb64 <= DAT_ffffba50 <= DAT_ffffba80 (fcmp/gt at 0x44468/0x44472; cb64 = noise level from tbl 0x6b9ac via 0x4441e) while DAT_ffffb69c==1, in gear (DAT_ffffb53a==0), and (rpm >= 4000.0 (float @ ROM 0x7bf58 via pool 0x44514) or vehicle_speed 0xffffbbb4 < 0.0 (ROM 0x7bf5c via pool 0x44518) or (DAT_ffffb694==0 and DAT_ffffcb68==0)); bumps DAT_ffffcb60 (cat) / DAT_ffffcb62 (emis) saturating at 1000 (pool 0x44500=0x03e8, helper 0x2460); on event ticks sets the noise hold DAT_ffffcb68 = 40 (u16 @ ROM 0x7bf54 via pool 0x44554), else decrements while > 0 (cmp/pl strict >0 at 0x4452e); DAT_ffffd1c5==1 resets all three. Pools verified: 0x444ec=0xcb60, 0x444ee=0xcb62, 0x44504=0xffffcb68, 0x444e8=0xd1c5, 0x444f4=0xba50, 0x444f6=0xb694, 0x44510=0xffffcb64, 0x444f8=0xba80, 0x444fa=0xb69c, 0x444fc=0xb53a, 0x44514=0x7bf58, 0x44518=0x7bf5c, 0x444fe=0xbbb4, 0x44554=0x7bf54, 0x4451c=0x2460. Called from 0x287aa.
 * RAM 0xffffcb60 misfire_sustained_counter_a (uint16): Noise count cat, bumped by 0x44436 (saturate 1000) on ticks where the fdt value ba50 lies in the noise band cb64 <= ba50 <= ba80 with the enable/gear/rpm-vss conditions; consumed by 0x273d4, 0x44b46 (scaled >= cb60) and reset at the 400-tick window end.
 * RAM 0xffffcb62 misfire_sustained_counter_b (uint16): Noise count emis (0x44436, saturate 1000); compared in the 2000-tick evaluation 0x445ba (scaled >= cb62) and reset at the 2000-tick window end.
 * RAM 0xffffcb68 misfire_sustained_decay (uint8): Noise hold: set to 40 (u16 @ ROM 0x7bf54 via pool 0x44554) by 0x44436 when any event fired this tick (b694), decrements while > 0 otherwise (cmp/pl strict >0 at 0x4452e); part of the noise-count gate.
 */
/* ROM address: 0x00044436; body bytes: 226; decompiled */

undefined4 * misfire_sustained_window(void)

{
  char cVar1;
  undefined4 *puVar2;
  
  cVar1 = misfire_any_event_tick_ffffb694;
  puVar2 = (undefined4 *)(uint)DAT_ffffd1c5;
  if (puVar2 == (undefined4 *)((int)&vector_Poweron_Reset + 1)) {
    misfire_sustained_counter_a_ffffcb60 = 0;
    misfire_sustained_counter_b_ffffcb62 = 0;
    misfire_sustained_decay_ffffcb68 = 0;
  }
  else {
    if ((((DAT_ffffcb64 <= misfire_deviation_now_ffffba50) && (misfire_deviation_now_ffffba50 <= misfire_threshold_b_ffffba80)) &&
        (puVar2 = (undefined4 *)(uint)misfire_supply_enable_ffffb69c,
        puVar2 == (undefined4 *)((int)&vector_Poweron_Reset + 1))) &&
       ((puVar2 = (undefined4 *)(int)DAT_ffffb53a, puVar2 == (undefined4 *)0x0 &&
        (((4000.0 <= engine_speed_rpm_ffffb548 || (puVar2 = &DAT_0007bf5c, vehicle_speed_ffffbbb4 < 0.0)) ||
         ((misfire_any_event_tick_ffffb694 == '\0' && (misfire_sustained_decay_ffffcb68 == 0)))))))) {
      if (misfire_sustained_counter_a_ffffcb60 < 1000) {
        puVar2 = (undefined4 *)rx8_add_u16_saturate((int)(short)misfire_sustained_counter_a_ffffcb60,1);
        misfire_sustained_counter_a_ffffcb60 = (ushort)puVar2;
      }
      else {
        misfire_sustained_counter_a_ffffcb60 = 1000;
      }
      if (misfire_sustained_counter_b_ffffcb62 < 1000) {
        puVar2 = (undefined4 *)rx8_add_u16_saturate((int)(short)misfire_sustained_counter_b_ffffcb62,1);
        misfire_sustained_counter_b_ffffcb62 = (ushort)puVar2;
      }
      else {
        misfire_sustained_counter_b_ffffcb62 = 1000;
      }
    }
    if (cVar1 == '\0') {
      if (misfire_sustained_decay_ffffcb68 != 0) {
        misfire_sustained_decay_ffffcb68 = misfire_sustained_decay_ffffcb68 + -1;
      }
    }
    else {
      misfire_sustained_decay_ffffcb68 = 0x28;
    }
  }
  return puVar2;
}


