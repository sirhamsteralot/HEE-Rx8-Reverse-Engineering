/* [ADDITIONAL SOURCE REVIEW]
 * rev_limit_state_update [high]: Entry 0xeefa; the inherited ref_ label calculateRevLimiterFuelCut sits at 0xeefe (2nd prologue instruction) - both addresses tied. rpm hysteresis: a4ab = rpm >= 5500.0 (clear < 5300.0; floats ROM 0x6c744/0x6c748), a4ac = rpm >= 9000.0 (clear < 8800.0; ROM 0x6c74c/0x6c750); pools 0xef56/0xef58/0xef5a = b548/a4ab/a4ac. Writes rev_limit_state_a/b/c 0xffffa4a4/a4a5/a4a8 (pools 0xef44/0xef46/0xef62; a4a8 saturate+1, compare thresholds 275/450 at ROM 0x6c736/0x6c738) gated on a4a6/a4aa/b53a. Called from fueling_main_task 0x20e40 at 0x20e78 via pool 0x21020 = 0x0000eefa (ROM w32-verified).
 * RAM 0xffffa4ab rpm_above_5500_flag (uint8): Pool 0xef58; set when rpm >= 5500.0 (float ROM 0x6c744), cleared below 5300.0 (0x6c748 = 200.0) - soft rev-limit hysteresis.
 * RAM 0xffffa4ac rpm_above_9000_flag (uint8): Pool 0xef5a; set when rpm >= 9000.0 (float ROM 0x6c74c), cleared below 8800.0 (0x6c750 = 200.0) - hard rev-limit hysteresis.
 */
/* ROM address: 0x0000eefa; body bytes: 372; decompiled */

undefined1 * rev_limit_state_update(void)

{
  undefined1 *puVar1;
  
  if (engine_speed_rpm_ffffb548 < 5500.0) {
    if (engine_speed_rpm_ffffb548 < 5300.0) {
      rpm_above_5500_flag_ffffa4ab = 0;
    }
  }
  else {
    rpm_above_5500_flag_ffffa4ab = 1;
  }
  if (engine_speed_rpm_ffffb548 < 9000.0) {
    if (engine_speed_rpm_ffffb548 < 8800.0) {
      rpm_above_9000_flag_ffffa4ac = 0;
    }
  }
  else {
    rpm_above_9000_flag_ffffa4ac = 1;
  }
  if ((((coolant_below_18c_flag_ffffa4a6 == '\x01') || (rev_limit_countdown_active_ffffa4aa == 1)) &&
      (puVar1 = (undefined1 *)((int)&vector_Poweron_Reset + 1), rpm_above_5500_flag_ffffa4ab == 0)) ||
     (((coolant_below_18c_flag_ffffa4a6 == '\0' && (puVar1 = &rev_limit_countdown_active_ffffa4aa, rev_limit_countdown_active_ffffa4aa == 0)) && (rpm_above_9000_flag_ffffa4ac == 0))
     )) {
    rev_limit_state_b_ffffa4a5 = 0;
    rev_limit_state_a_ffffa4a4 = 0;
    rev_limit_state_c_ffffa4a8 = 0;
  }
  else {
    if ((((coolant_below_18c_flag_ffffa4a6 == '\x01') || (rev_limit_countdown_active_ffffa4aa == 1)) && (rpm_above_5500_flag_ffffa4ab == 1)) ||
       (((coolant_below_18c_flag_ffffa4a6 == '\0' && (rev_limit_countdown_active_ffffa4aa == 0)) && (rpm_above_9000_flag_ffffa4ac == 1)))) {
      rev_limit_state_a_ffffa4a4 = 1;
      rev_limit_state_c_ffffa4a8 = rx8_add_u16_saturate((int)rev_limit_state_c_ffffa4a8,1);
    }
    if (DAT_ffffb53a == '\0') {
      if ((((coolant_below_18c_flag_ffffa4a6 == '\x01') && (rpm_above_5500_flag_ffffa4ab == 1)) &&
          (puVar1 = (undefined1 *)(int)rev_limit_state_c_ffffa4a8, (undefined1 *)0x113 < puVar1)) ||
         (((puVar1 = (undefined1 *)(uint)rev_limit_countdown_active_ffffa4aa,
           puVar1 == (undefined1 *)((int)&vector_Poweron_Reset + 1) &&
           (puVar1 = (undefined1 *)(uint)rpm_above_5500_flag_ffffa4ab,
           puVar1 == (undefined1 *)((int)&vector_Poweron_Reset + 1))) ||
          ((coolant_below_18c_flag_ffffa4a6 == '\0' &&
           (((rev_limit_countdown_active_ffffa4aa == 0 &&
             (puVar1 = (undefined1 *)(uint)rpm_above_9000_flag_ffffa4ac,
             puVar1 == (undefined1 *)((int)&vector_Poweron_Reset + 1))) &&
            (puVar1 = (undefined1 *)(int)rev_limit_state_c_ffffa4a8, (undefined1 *)0x1c2 < puVar1)))))))) {
        rev_limit_state_b_ffffa4a5 = 1;
      }
    }
    else {
      puVar1 = (undefined1 *)(uint)rev_limit_state_a_ffffa4a4;
      if (puVar1 == (undefined1 *)((int)&vector_Poweron_Reset + 1)) {
        rev_limit_state_b_ffffa4a5 = 1;
      }
    }
  }
  return puVar1;
}


