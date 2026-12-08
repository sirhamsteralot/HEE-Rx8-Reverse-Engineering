/* [ADDITIONAL SOURCE REVIEW]
 * fuel_cut_status_flags [medium]: Computes the diagnostic cut-status flags b0c8-b0cf from a444/a445, a4a4/a4a5, a964, c99c, cc71, ca45, cdbe-cdc1 (+bc83/cc70): b0cc = any of a444/a445, b0cd = both, b0ce/b0cf = any/both of a4a4/a4a5; then rebuilds the shared bitmask via jmp 0xe2d4 at 0x1e058 (r4=1). Called from 0x2114a; readers include 0x12dec, misfire monitor 0x26d70, catalyst monitor 0x43b2c and the CAN/UDS path.
 */
/* ROM address: 0x0001de6c; body bytes: 464; decompiled */

void candidate_fuel_cut_status_flags(void)

{
  if (((((fuel_cut_allowed_ffffa964 == '\x01') || (DAT_ffffc99c == '\x01')) || (DAT_ffffcc71 == '\x01')) ||
      ((DAT_ffffca45 == '\x01' || (DAT_ffffcdbe == '\x01')))) ||
     ((DAT_ffffcdbf == '\x01' || ((DAT_ffffcdc0 == '\x01' || (DAT_ffffcdc1 == '\x01')))))) {
    DAT_ffffb0c8 = '\x01';
  }
  else {
    if (((fuel_cut_flag_a_ffffa444 == '\x01') ||
        ((rev_limit_state_a_ffffa4a4 == '\x01' || ((DAT_ffffbc83 != 0 && (DAT_ffffbc83 < 5)))))) ||
       ((DAT_ffffcc70 != 0 && (DAT_ffffcc70 < 5)))) {
      DAT_ffffb0c8 = '\x01';
    }
    else {
      DAT_ffffb0c8 = '\0';
    }
    if ((((fuel_cut_flag_b_ffffa445 != '\x01') && (rev_limit_state_b_ffffa4a5 != '\x01')) &&
        ((DAT_ffffbc83 < 3 || (4 < DAT_ffffbc83)))) && ((DAT_ffffcc70 < 3 || (4 < DAT_ffffcc70)))) {
      DAT_ffffb0c9 = '\0';
      goto LAB_0001dfa6;
    }
  }
  DAT_ffffb0c9 = '\x01';
LAB_0001dfa6:
  if ((DAT_ffffb0c8 == '\x01') || (DAT_ffffb0c9 == '\x01')) {
    DAT_ffffb0ca = 1;
  }
  else {
    DAT_ffffb0ca = 0;
  }
  if ((DAT_ffffb0c8 == '\x01') && (DAT_ffffb0c9 == '\x01')) {
    DAT_ffffb0cb = 1;
  }
  else {
    DAT_ffffb0cb = 0;
  }
  if ((fuel_cut_flag_a_ffffa444 == '\x01') || (fuel_cut_flag_b_ffffa445 == '\x01')) {
    DAT_ffffb0cc = 1;
  }
  else {
    DAT_ffffb0cc = 0;
  }
  if ((fuel_cut_flag_a_ffffa444 == '\x01') && (fuel_cut_flag_b_ffffa445 == '\x01')) {
    DAT_ffffb0cd = 1;
  }
  else {
    DAT_ffffb0cd = 0;
  }
  if ((rev_limit_state_a_ffffa4a4 == '\x01') || (rev_limit_state_b_ffffa4a5 == '\x01')) {
    DAT_ffffb0ce = 1;
  }
  else {
    DAT_ffffb0ce = 0;
  }
  if ((rev_limit_state_a_ffffa4a4 == '\x01') && (rev_limit_state_b_ffffa4a5 == '\x01')) {
    DAT_ffffb0cf = 1;
  }
  else {
    DAT_ffffb0cf = 0;
  }
  fuel_cut_bitmask_build(1);
  return;
}


