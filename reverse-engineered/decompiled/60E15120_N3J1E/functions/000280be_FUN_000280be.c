/* [ADDITIONAL SOURCE REVIEW]
 * misfire_high_rpm_flag [high]: DAT_ffffba70 = (5000.0 <= engine_speed_rpm_ffffb548) (5000.0 float @ ROM 0x75754 via pool 0x28178, hysteresis 0.0 @ ROM 0x7575c via 0x2817c); DAT_ffffba60 = (ba70 != 0); DAT_ffffba5e/ba5f = ISR segment config bytes loaded from ROM 0x7574c-0x7574f = 09 09 0c 0c (lo=(9,0xc) via pools 0x2816c/0x28170, hi=(9,0xc) via 0x28184/0x28188 -- identical, so the high-rpm ISR reconfiguration is a calibration no-op in this ROM; applied to the ISR key bytes 0xffffa3d6/a3d7 by 0x26934 -> 0xcf30). Called from 0x287aa.
 * RAM 0xffffba60 misfire_high_rpm_active (uint8): Set by 0x280be when rpm >= 5000.0 (compare result ba70, 5000.0 float @ ROM 0x75754); in 0x2853c/0x28648 it selects the NO-OFFSET threshold form (the secondary-air offset ba94/ba98 is dropped; the coolant multiplier feeds both forms), and 0x26d70 zeroes the enable-window persistence counter 0xffffb6bc while set.
 */
/* ROM address: 0x000280be; body bytes: 90; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00028a06 (90 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined4 misfire_high_rpm_flag(void)

{
  if (5000.0 <= engine_speed_rpm_ffffb548) {
    if (5000.0 <= engine_speed_rpm_ffffb548) {
      DAT_ffffba70 = '\x01';
    }
  }
  else {
    DAT_ffffba70 = '\0';
  }
  misfire_high_rpm_active_ffffba60 = DAT_ffffba70 != '\0';
  DAT_ffffba5f = 0xc;
  DAT_ffffba5e = 9;
  return 0xc;
}


