/* [ADDITIONAL SOURCE REVIEW]
 * RAM 0xffffbd72 ac_wot_cut_active (uint8): WOT cut flag, set by 0x2eb1c: 1 only on a rising edge of the throttle input 0xffffad44 through 60.06 (ROM 0x774d4) while the previous sample 0xffffbd78 is below it and counter 0xffffbd6c > 0x9c (ROM 0x774ac); released to 0 when the counter is above 0x9c without the edge, when the input is <= 45.045 (ROM 0x774d8), or when it is above 45.045 with counter > 0x5e (ROM 0x774ae) and the A/C switch 0xffffbdb8 == 1. Read at 0x2e91c (pool 0x2e994): forces ac_clutch_relay_drive 0xffffbd68 = 0 in 0x2e89c and blocks ac_clutch_on 0xffffbd69 in 0x2e9a4.
 * RAM 0xffffbd73 ac_load_cut_active (uint8): Load cut flag, set by 0x2ebda from the part-throttle/rpm-drop flags 0xffffbd74/0xffffbd75 (pools pool words 0x2ec94/0x2ec96/0x2ec98/0x2ec9a/0x2ec9c/0x2ec9e/0x2eca0/0x2eca2/0x2eca4/0x2eca6/0x2eca8 for the inputs). Read at 0x2e928 (pool 0x2e998): forces ac_clutch_relay_drive 0xffffbd68 = 0 in 0x2e89c and blocks ac_clutch_on 0xffffbd69 in 0x2e9a4.
 * RAM 0xffffbd84 ac_clutch_on_delay (uint16): Saturating counter (rx8_add_u16_saturate 0x2460, pool 0x2e99c; incremented at 0x2e954/0x2e958, pool 0x2e988). ac_clutch_relay_drive 0xffffbd68 is set to 1 in 0x2e89c only when bd84 >= ROM u16 0x774a8 = 0xe (cmp/hs at 0x2e94a, pool 0x2e9a0); cleared to 0 when ac_clutch_on == 0.
 * RAM 0xffffbd86 ac_clutch_off_delay (uint16): Saturating counter (pool 0x2e98c, helper 0x2460). In 0x2e89c the drive is forced off when bd86 >= ROM u16 0x774aa = 0x5 (cmp/hs at 0x2e900, pool 0x2e990) while ac_clutch_on 0xffffbd69 == 0; bd86 resets to 0 on the on path.
 * RAM 0xffffbd94 ac_rpm_above_min (uint8): = 1 when engine_speed_rpm 0xffffb548 (pool 0x2e968) >= 600.0 (ROM 0x774c0, fcmp/gt at 0x2e8c2), hysteresis inner 400.0 = 600 + (-200.0, 0xc3480000 at pool 0x2e974) at 0x2e8cc; stored via pool 0x2e980. Off-condition in 0x2e89c: bd94 == 0 forces ac_clutch_relay_drive off.
 * RAM 0xffffbd95 ac_rpm_above_max (uint8): = 1 when engine_speed_rpm 0xffffb548 >= 7800.0 (ROM 0x774c4, fcmp/gt at 0x2e8d8), hysteresis inner 7300.0 = 7800 - 500.0 (ROM 0x774c8) at 0x2e8e2; stored via pool 0x2e984. bd95 == 1 forces ac_clutch_relay_drive off in 0x2e89c.
 */
/* ROM address: 0x0002e89c; body bytes: 204; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002ed54 (204 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ref_calculateACClutchOn__(void)

{
  if (engine_speed_rpm_ffffb548 < 600.0) {
    if (engine_speed_rpm_ffffb548 < 400.0) {
      ac_rpm_above_min_ffffbd94 = '\0';
    }
  }
  else {
    ac_rpm_above_min_ffffbd94 = '\x01';
  }
  if (engine_speed_rpm_ffffb548 < 7800.0) {
    if (engine_speed_rpm_ffffb548 < 7300.0) {
      ac_rpm_above_max_ffffbd95 = '\0';
    }
  }
  else {
    ac_rpm_above_max_ffffbd95 = '\x01';
  }
  if (ac_clutch_on_ffffbd69 == '\0') {
    if ((((4 < ac_clutch_off_delay_ffffbd86) || (ac_rpm_above_min_ffffbd94 == '\0')) || (ac_rpm_above_max_ffffbd95 == '\x01')) ||
       ((ac_wot_cut_active_ffffbd72 == '\x01' || (ac_load_cut_active_ffffbd73 == '\x01')))) {
      ac_clutch_relay_drive_ffffbd68 = 0;
    }
    ac_clutch_on_delay_ffffbd84 = 0;
    ac_clutch_off_delay_ffffbd86 = rx8_add_u16_saturate((int)(short)ac_clutch_off_delay_ffffbd86,1);
  }
  else {
    if (0xd < ac_clutch_on_delay_ffffbd84) {
      ac_clutch_relay_drive_ffffbd68 = 1;
    }
    ac_clutch_on_delay_ffffbd84 = rx8_add_u16_saturate((int)(short)ac_clutch_on_delay_ffffbd84,1);
    ac_clutch_off_delay_ffffbd86 = 0;
  }
  return;
}


