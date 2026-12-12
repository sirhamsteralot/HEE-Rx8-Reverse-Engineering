/* [ADDITIONAL SOURCE REVIEW]
 * spark_cut_enable_calc [high]: Computes spark_cut_active a689 = (0xffffad18 != 0 && a684 != 0 && a68a == 1); a684 is a countdown set to 0xfa (ROM word 0x72308) while vehicle speed 0xffffbbb4 > 0. Called from 0x1447a at 0x14484 (pool 0x145b8 region).
 * RAM 0xffffa68a spark_cut_latch (uint8): Computed by 0x12938 from the a444/a445 release edge at rpm >= 2000 with rpm drop <= 40 (consts ROM 0x72310/0x72314).
 */
/* ROM address: 0x000128ac; body bytes: 88; decompiled */

void spark_cut_enable_calc(void)

{
  if (vehicle_speed_ffffbbb4 <= 0.0) {
    if (DAT_ffffa684 != 0) {
      DAT_ffffa684 = DAT_ffffa684 + -1;
    }
  }
  else {
    DAT_ffffa684 = 0xfa;
  }
  if ((inferred_ram_ad18_ffffad18_ffffad18 == '\0') || (DAT_ffffa684 == 0)) {
    spark_cut_active_ffffa689 = 0;
  }
  else if (spark_cut_latch_ffffa68a == '\x01') {
    spark_cut_active_ffffa689 = 1;
  }
  return;
}


