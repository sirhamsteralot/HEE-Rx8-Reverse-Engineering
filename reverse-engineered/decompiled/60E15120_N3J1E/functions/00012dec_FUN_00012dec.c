/* [ADDITIONAL SOURCE REVIEW]
 * fuel_cut_trim_countdown [medium]: Reads the diag cut flags b0cc (any of a444/a445) / b0cd (both) produced by 0x1de6c and runs the a688 countdown feeding the a698 trim-scale lookup of 0x12e60. Called from 0x142a4 at 0x14316 (pool 0x144e8).
 */
/* ROM address: 0x00012dec; body bytes: 116; decompiled_with_warnings */

/* WARNING: Removing unreachable block (ram,0x00012e42) */

undefined1 * candidate_fuel_cut_trim_countdown(void)

{
  undefined1 *puVar1;
  
  if ((DAT_ffffa6a7 == '\x01') && (DAT_ffffb0cc == '\0')) {
    puVar1 = &DAT_00072307;
    DAT_ffffa688 = '\0';
  }
  else {
    puVar1 = (undefined1 *)(uint)DAT_ffffa6a8;
    if ((puVar1 == (undefined1 *)((int)&vector_Poweron_Reset + 1)) && (DAT_ffffb0cd == '\0')) {
      puVar1 = (undefined1 *)((int)&vector_Poweron_Reset + 1);
    }
    if (DAT_ffffa688 != '\0') {
      DAT_ffffa688 = DAT_ffffa688 + -1;
    }
  }
  DAT_ffffa6a7 = DAT_ffffb0cc;
  DAT_ffffa6a8 = DAT_ffffb0cd;
  return puVar1;
}


