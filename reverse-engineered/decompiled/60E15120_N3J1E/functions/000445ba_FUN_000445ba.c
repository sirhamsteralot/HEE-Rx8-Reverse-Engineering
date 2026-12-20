/* [ADDITIONAL SOURCE REVIEW]
 * misfire_dtc_evaluate [high]: Misfire DTC evaluation on the 2000-tick window (DAT_ffffba9e == 2000, mov.w 0x445f4=0x07d0): clears cb6d/cb6e/cb6c/cb6f/cb70 when d1c5==1; else fail iff b692 >= cb72 AND scaled >= cb62 (cmp/ge at 0x4464a/0x44658), scaled = b692 * 0.25 * lookup_raw_u16(rpm, tbl 0x6b9c0 [23 cells, 400..9200 rpm, all cells 4]) -- the 0.25 float @ ROM 0x446a0 (mova at 0x4462a), effective ratio 1.0. Pass -> cb6d=1, cb6e=0; fail -> cb6e=1, cb6d=0 plus detail bits cb6c from share = b692*0.9 (float @ ROM 0x447a4) vs counters b68c/b68e (cb6f/cb70); the report call bsr 0x44724 (asm 0x446ea) is unconditional (no high-rpm skip); resets cb6c, b68c, b68e, cb7a, cb7e, cb62, baa0, cb6f, cb70. Pools verified: 0x4466a=0xcb6d, 0x4466e=0xcb6c, 0x44670=0xcb6f, 0x44672=0xcb70, 0x44666=0xd1c5, 0x4466c=0xcb6e, 0x44674=0xba9e, 0x44676=0x07d0, 0x4467a=0xb692, 0x44690=0x24c0, 0x4467c=0xb548, 0x44694=0x6b9c0, 0x44698=0x20c4, 0x4469c=0xffffcb74, 0x446a4=0x2490, 0x446a0=0.25f, 0x44680=0xffffcb72, 0x4467e=0xcb62, 0x4478e=0xcb6e, 0x44790=0xb68c, 0x447a4=0.9f. Called from 0x287aa.
 * RAM 0xffffcb6c misfire_dtc_rotor_bits (uint8): Emis detail bits assembled in 0x445ba from cb70<<1 | cb6f (>90% share rule: share = b692*0.9, float @ ROM 0x447a4); passed to 0x44724 as the dtc_set_fault detail argument and accumulated response-side into the mask struct 0xffff8fa0 (bit0 -> P0301, bit1 -> P0302, multi-bit -> P0300).
 * RAM 0xffffcb6d misfire_dtc_pending (uint8): Set by 0x445ba on window PASS (b692 < cb72 or scaled < cb62); 0x44724 then reports slot 1 with status 4 (or 2 on drive cycle). Not a pending flag.
 * RAM 0xffffcb6e misfire_dtc_confirmed (uint8): Set by 0x445ba on window FAIL (b692 >= cb72 and scaled >= cb62); 0x44724 then reports slot 1 with status 1 and the detail bits cb6c. Not a confirmed flag.
 */
/* ROM address: 0x000445ba; body bytes: 296; decompiled */

undefined4 misfire_dtc_evaluate(void)

{
  undefined4 uVar1;
  ushort uVar2;
  ushort uVar3;
  float fVar4;
  float fVar5;
  undefined4 uVar6;
  
  uVar3 = misfire_event_count_2000_ffffb692;
  if (DAT_ffffd1c5 == '\x01') {
    misfire_dtc_pending_ffffcb6d = 0;
    misfire_dtc_confirmed_ffffcb6e = 0;
    misfire_dtc_rotor_bits_ffffcb6c = 0;
    DAT_ffffcb6f = 0;
    DAT_ffffcb70 = '\0';
    uVar1 = 1;
  }
  else {
    uVar1 = 2000;
    if (misfire_window_2000_ffffba9e == 2000) {
      uVar1 = 0x3f800000;
      uVar6 = 0;
      fVar4 = (float)rx8_decode_u16_affine(0x3f800000,0,(int)(short)misfire_event_count_2000_ffffb692)
      ;
      DAT_ffffcb74 = rx8_lookup_2d_raw_u16(engine_speed_rpm_ffffb548,&DAT_0006b9c0);
      fVar5 = (float)rx8_decode_u16_affine(0x3e800000,uVar6,(int)DAT_ffffcb74);
      uVar2 = rx8_encode_u16_affine_saturate(fVar4 * fVar5,uVar1,uVar6);
      if ((uVar3 < misfire_threshold_2000_ffffcb72) || (uVar2 < misfire_sustained_counter_b_ffffcb62)) {
        misfire_dtc_pending_ffffcb6d = 1;
        misfire_dtc_confirmed_ffffcb6e = 0;
      }
      else {
        misfire_dtc_pending_ffffcb6d = 0;
        misfire_dtc_confirmed_ffffcb6e = 1;
        uVar3 = rx8_encode_u16_affine_saturate(fVar4 * 0.9,uVar1,uVar6);
        if (uVar3 < misfire_counter_bank1_b_ffffb68c) {
          DAT_ffffcb6f = 1;
        }
        if (uVar3 < misfire_counter_bank0_b_ffffb68e) {
          DAT_ffffcb70 = '\x01';
        }
        misfire_dtc_rotor_bits_ffffcb6c = DAT_ffffcb70 << 1 | DAT_ffffcb6f;
      }
      uVar1 = misfire_dtc_set();
      misfire_dtc_rotor_bits_ffffcb6c = 0;
      misfire_counter_bank1_b_ffffb68c = 0;
      misfire_counter_bank0_b_ffffb68e = 0;
      misfire_rpm_counter_b_ffffcb7a = 0;
      misfire_load_counter_b_ffffcb7e = 0;
      misfire_sustained_counter_b_ffffcb62 = 0;
      DAT_ffffbaa0 = 0;
      DAT_ffffcb6f = 0;
      DAT_ffffcb70 = '\0';
    }
  }
  return uVar1;
}


