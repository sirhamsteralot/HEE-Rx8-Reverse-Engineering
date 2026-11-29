/* [ADDITIONAL SOURCE REVIEW]
 * purge_enable_calc [medium]: Purge enable 0xffffb2f6 = 1 iff warm-up flag 0xffffb318 (set by 0x21cde from coolant >= 65.0 C @pool 0x21d3c and the engine-on-time timer 0xffffb32c), closed loop 0xffffae1f, not EVAP-test-in-progress (0xffffd040/0xffffd0a8), not (rpm >= 4500 && load < 10), not cranking at speed; ramp counter 0xffffb328; called from ref_evapRelated 0x21b8a.
 */
/* ROM address: 0x00021d8a; body bytes: 270; decompiled */

uint candidate_purge_enable_calc(void)

{
  char cVar1;
  uint uVar2;
  
  cVar1 = closed_loop_active_ffffae1f;
  if (closed_loop_active_ffffae1f == '\0') {
    if (DAT_ffffb32e == '\x01') {
      DAT_ffffb32d = 1;
    }
  }
  else {
    DAT_ffffb32d = 0;
  }
  if ((((evap_test_running_ffffd040 == '\x01') || (DAT_ffffd0a8 == '\x01')) ||
      ((4500.0 <= engine_speed_rpm_ffffb548 && (DAT_ffffbe00 < 10.0)))) ||
     ((4.0 < vehicle_speed_ffffbbb4 && (cranking_active_ffffaa62_ffffaa62 == '\x01')))) {
    DAT_ffffb2f6 = 0;
  }
  else if (((DAT_ffffb318 != '\x01') || (closed_loop_active_ffffae1f != '\x01')) ||
          ((DAT_ffffb0d6 != 0 && (intake_air_temperature_ffffaddc < 60.0)))) {
    DAT_ffffb2f6 = 0;
  }
  else {
    DAT_ffffb2f6 = 1;
  }
  uVar2 = (uint)DAT_ffffb32d;
  if (uVar2 == 1) {
    uVar2 = rx8_add_u16_saturate((int)DAT_ffffb328,1);
    DAT_ffffb328 = (short)uVar2;
  }
  else {
    DAT_ffffb328 = 0;
  }
  DAT_ffffb32e = cVar1;
  return uVar2;
}


