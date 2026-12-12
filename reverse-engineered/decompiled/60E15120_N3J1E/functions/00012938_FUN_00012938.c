/* [ADDITIONAL SOURCE REVIEW]
 * spark_cut_latch_update [high]: Reads fuel_cut_flag_a/b a444/a445 (pools 0x12a16/0x12a18, ROM-verified) and rpm b548 (pool 0x12a1a); computes spark_cut_latch a68a = 1 iff (b534==1 || ca4c==1) && aa62==1 && a fuel-cut flag released on this call (prev mirrors a69f/a6a0 stored at 0x129b6-0x129be) && rpm >= 2000.0 (ROM 0x72314) && rpm drop since last call <= 40.0 (ROM 0x72310). Called from ignition_timing_main_task 0x142a4 at 0x1430e (pool 0x144e4).
 */
/* ROM address: 0x00012938; body bytes: 136; decompiled */

char spark_cut_latch_update(void)

{
  char cVar1;
  
  if (((((automatic_transmission_ffffb534 != '\x01') && (cVar1 = DAT_ffffca4c, DAT_ffffca4c != '\x01')) ||
       (cVar1 = cranking_active_ffffaa62_ffffaa62, cranking_active_ffffaa62_ffffaa62 != '\x01')) ||
      (((DAT_ffffa69f != '\x01' || (cVar1 = '\0', fuel_cut_flag_a_ffffa444 != '\0')) &&
       ((cVar1 = DAT_ffffa6a0, DAT_ffffa6a0 != '\x01' || (fuel_cut_flag_b_ffffa445 != '\0')))))) ||
     ((DAT_ffffa68c - engine_speed_rpm_ffffb548 < 40.0 || (2000.0 < engine_speed_rpm_ffffb548)))) {
    spark_cut_latch_ffffa68a = 0;
  }
  else {
    spark_cut_latch_ffffa68a = 1;
  }
  DAT_ffffa68c = engine_speed_rpm_ffffb548;
  DAT_ffffa69f = fuel_cut_flag_a_ffffa444;
  DAT_ffffa6a0 = fuel_cut_flag_b_ffffa445;
  return cVar1;
}


