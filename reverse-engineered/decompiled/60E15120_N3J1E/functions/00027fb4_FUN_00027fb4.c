/* [ADDITIONAL SOURCE REVIEW]
 * misfire_event_arm [high]: DAT_ffffba28 = lookup_2d_scaled(rpm 0xffffb548, tbl 0x6a6b8 [17 cells, 700..8500 rpm]); per rotor bank (DAT_ffffb660&1) sets (&DAT_ffffba24)[parity] = 1 when (DAT_ffffb53a==1 || engine_load 0xffffc0b4 >= DAT_ffffba28) && DAT_ffffb69c==1 && DAT_ffffb6c6==1 && DAT_ffffba40 > DAT_ffffba78, cleared otherwise. Arm asm: cmp/eq 0x1 on b53a at 0x27fda, bt/s 0x27fea skips the load compare (fcmp/gt at 0x27fe4, T = ba28 > load) when neutral; b69c/b6c6 compared at 0x27ff0/0x27ffc; final fcmp/gt at 0x2800a requires ba40 > ba78. Pools verified: 0x28058=0xb660, 0x2805c=0xb53a, 0x2805e=0xc0b4, 0x28060=0xb69c, 0x28062=0xb6c6, 0x28064=0xba78, 0x28066=0xba40, 0x2806c=0x6a6b8, 0x28070=0x2068, 0x28074=0xffffba28, 0x28078=0xffffba24. Called from 0x287aa. Corrects the earlier evidence string: the neutral flag and the load floor are OR-ed, not AND-ed.
 * RAM 0xffffba24 misfire_event_flag_a (uint8[2]): Per-rotor (sector parity) misfire event flags: set by 0x27fb4 when (b53a==1 || load >= ba28) && b69c==1 && b6c6==1 && ba40 > ba78; checked/cleared by 0x447e2; counted by 0x26a42 into 0xffffb688-0xffffb68e; DTC-evaluated by 0x44b46/0x445ba -> P0300/P0301/P0302.
 * RAM 0xffffba28 misfire_load_floor (float): DAT_ffffba28 = lookup_2d(rpm, tbl 0x6a6b8 [17 cells, 700..8500 rpm]) -- all 17 cells are 0 in this ROM (cells @ 0x75738), so the arm load floor is 0.0 and the load condition is vacuous outside neutral. Load floor for the primary event arm 0x27fb4 (bypassed in neutral b53a==1). Pool 0x28074=0xffffba28.
 */
/* ROM address: 0x00027fb4; body bytes: 110; decompiled */

char misfire_event_arm(void)

{
  ushort uVar1;
  char cVar2;
  
  uVar1 = sector_parity_bank_ffffb660 & 1;
  misfire_load_floor_ffffba28 = (float)lookup_2d_descriptor_scaled(engine_speed_rpm_ffffb548,&DAT_0006a6b8);
  if ((((DAT_ffffb53a != '\x01') && (cVar2 = DAT_ffffb53a, engine_load_ffffc0b4 < misfire_load_floor_ffffba28)) ||
      (cVar2 = misfire_supply_enable_ffffb69c, misfire_supply_enable_ffffb69c != '\x01')) ||
     ((cVar2 = misfire_cell_learned_ffffb6c6, misfire_cell_learned_ffffb6c6 != '\x01' || (misfire_excess_deviation_ffffba40 <= misfire_threshold_a_ffffba78)))) {
    (&misfire_event_flag_a_ffffba24)[uVar1] = 0;
  }
  else {
    cVar2 = '\x01';
    (&misfire_event_flag_a_ffffba24)[uVar1] = 1;
  }
  return cVar2;
}


