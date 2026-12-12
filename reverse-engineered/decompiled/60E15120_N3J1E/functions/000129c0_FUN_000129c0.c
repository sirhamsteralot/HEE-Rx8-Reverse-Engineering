/* [CROSS-ECU / RX8DEFS REVIEW]
 * Descriptor 0x0006a038: Table 2D - 105 (RX8Defs data pointer, axes and dimensions match).
 */
/* [ADDITIONAL SOURCE REVIEW]
 * per_rotor_timing_cut [high]: 472 B. Forces the per-rotor timing terms 0xffffa67c/a680 to 0 when b53a==1 || a69c!=0 || a689==1 || rpm <= a7ac+10, and directly when a444==1 && a445==1; tail clamps max(x,0) via 0x23e4 (0x12be8-0x12bfa). Called from 0x1447a at 0x14496; a67c/a680 are scaled into a66c/a670 by timing_trim_scale_calc 0x12e60 and subtracted at 0x125bc/0x125f6.
 * RAM 0xffffa67c rotor_a_timing_term (float): Per-rotor timing accumulator forced to 0 by 0x129c0 on spark cut (a689==1 or a444&&a445); scaled into a66c by timing_trim_scale_calc 0x12e60, subtracted at 0x125bc.
 * RAM 0xffffa680 rotor_b_timing_term (float): Second per-rotor timing accumulator, same handling as a67c; scaled into a670, subtracted at 0x125f6.
 * RAM 0xffffa689 spark_cut_active (uint8): Computed by 0x128ac = (ad18 != 0 && a684 != 0 && a68a == 1); gates the a67c/a680 zeroing in 0x129c0.
 */
/* ROM address: 0x000129c0; body bytes: 472; decompiled */

void per_rotor_timing_cut(void)

{
  char cVar1;
  char cVar2;
  char cVar3;
  float *pfVar4;
  undefined *puVar5;
  undefined4 uVar6;
  float arg1;
  float arg0;
  float arg0_00;
  
  cVar3 = at_drive_range_engaged_ffffb53c;
  uVar6 = DAT_ffffa678;
  cVar2 = fuel_cut_flag_b_ffffa445;
  cVar1 = fuel_cut_flag_a_ffffa444;
  if ((DAT_ffffa69e == '\0') && (at_drive_range_engaged_ffffb53c == '\x01')) {
    DAT_ffffa69c = 0xfa;
  }
  else if (DAT_ffffa69c != 0) {
    DAT_ffffa69c = DAT_ffffa69c + -1;
  }
  arg1 = 0.0;
  if ((((DAT_ffffb53a == '\x01') || (DAT_ffffa69c != 0)) || (spark_cut_active_ffffa689 == '\x01')) ||
     (engine_speed_rpm_ffffb548 <= inferred_ram_a7ac_ffffa7ac_ffffa7ac + 10.0)) {
    arg0 = 0.0;
    arg0_00 = 0.0;
  }
  else if ((fuel_cut_flag_a_ffffa444 == '\x01') && (fuel_cut_flag_b_ffffa445 == '\x01')) {
    arg0 = 0.0;
    arg0_00 = 0.0;
  }
  else if ((((DAT_ffffa6a1 == '\x01') && (fuel_cut_flag_a_ffffa444 == '\0')) ||
           ((DAT_ffffa6a2 == '\x01' && (fuel_cut_flag_b_ffffa445 == '\0')))) && (cranking_active_ffffaa62_ffffaa62 == '\x01')) {
    uVar6 = inferred_coolant_temperature_ffffa98c;
    if (ac_clutch_relay_drive_ffffbd68 == '\0') {
      arg0 = (float)lookup_2d_descriptor_scaled(inferred_coolant_temperature_ffffa98c,&DAT_00069fac);
      puVar5 = &DAT_00069fc0;
    }
    else {
      arg0 = (float)lookup_2d_descriptor_scaled(inferred_coolant_temperature_ffffa98c,&DAT_00069fd4);
      puVar5 = &DAT_00069fe8;
    }
    arg0_00 = (float)lookup_2d_descriptor_scaled(uVar6,puVar5);
  }
  else if ((DAT_ffffa687 == '\0') || (cranking_active_ffffaa62_ffffaa62 != '\0')) {
    if (DAT_ffffa686 == '\0') {
      if (cranking_active_ffffaa62_ffffaa62 == '\x01') {
        if (ac_clutch_relay_drive_ffffbd68 == '\0') {
          pfVar4 = (float *)&DAT_00072328;
        }
        else {
          pfVar4 = (float *)&DAT_00072330;
        }
        arg0 = rotor_a_timing_term_ffffa67c - 0.16;
        arg0_00 = rotor_b_timing_term_ffffa680 - *pfVar4;
      }
      else {
        DAT_ffffa690 = (float)lookup_2d_descriptor_scaled(DAT_ffffa678,&DAT_0006a024);
        DAT_ffffa694 = (float)lookup_2d_descriptor_scaled(uVar6,&tbl_table_2d_105_0006a038);
        arg0 = rotor_a_timing_term_ffffa67c - DAT_ffffa690;
        arg0_00 = rotor_b_timing_term_ffffa680 - DAT_ffffa694;
      }
    }
    else {
      arg0 = 0.0;
      arg0_00 = 0.0;
    }
  }
  else {
    arg0 = (float)lookup_2d_descriptor_scaled(DAT_ffffa678,&DAT_00069ffc);
    arg0_00 = (float)lookup_2d_descriptor_scaled(uVar6,&DAT_0006a010);
  }
  rotor_a_timing_term_ffffa67c = rx8_max_float(arg0,arg1);
  rotor_b_timing_term_ffffa680 = rx8_max_float(arg0_00,arg1);
  DAT_ffffa69e = cVar3;
  DAT_ffffa6a1 = cVar1;
  DAT_ffffa6a2 = cVar2;
  return;
}


