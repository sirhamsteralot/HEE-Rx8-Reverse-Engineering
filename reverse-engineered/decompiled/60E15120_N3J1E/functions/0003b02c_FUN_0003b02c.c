/* [ADDITIONAL SOURCE REVIEW]
 * purge_feedback_debounce [medium]: Derives 0xffffc584-0xffffc589 from debounce counters 0xffffc57c-0xffffc580 (> 0xfa = 250); counters incremented in 0x3aeae/0x3af10 when commanded purge duty 0xffffb2f0 (bands 92.0/8.0, pools 0x3af80/0x3af84) disagrees with the output feedback read from PADR 0xfffff726 bit 0x800 (PA11/TIO4D) at 0x3ae52/0x3ae72 -> 0xffffd18c/d18d -> 0xffffc583; called from 0x38e12 chain.
 */
/* ROM address: 0x0003b02c; body bytes: 208; decompiled */

undefined1 * candidate_purge_feedback_debounce(void)

{
  undefined1 *puVar1;
  
  DAT_ffffc584 = 0xfa < DAT_ffffc57c;
  DAT_ffffc585 = 0xfa < DAT_ffffc57d;
  DAT_ffffc586 = 0xfa < DAT_ffffc57e;
  if (((0xfa < DAT_ffffc57d) || (DAT_ffffc584)) || (DAT_ffffd1c5 == '\x01')) {
    DAT_ffffc588 = 0;
  }
  else if ((0xfa < DAT_ffffc57f) || (DAT_ffffc587 == 1)) {
    DAT_ffffc588 = 1;
  }
  if (((0xfa < DAT_ffffc57e) || (DAT_ffffc584)) || (DAT_ffffd1c5 == '\x01')) {
    puVar1 = (undefined1 *)((int)&vector_Poweron_Reset + 1);
    DAT_ffffc589 = 0;
  }
  else {
    puVar1 = &DAT_0007abe1;
    if ((0xfa < DAT_ffffc580) ||
       (puVar1 = (undefined1 *)(uint)DAT_ffffc587,
       puVar1 == (undefined1 *)((int)&vector_Poweron_Reset + 1))) {
      DAT_ffffc589 = 1;
    }
  }
  return puVar1;
}


