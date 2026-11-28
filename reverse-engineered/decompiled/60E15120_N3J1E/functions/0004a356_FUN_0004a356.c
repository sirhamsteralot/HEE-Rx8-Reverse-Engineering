/* [ADDITIONAL SOURCE REVIEW]
 * post_cat_trim_filter [medium]: While enabled: 0xffffcd78 = first_order_filter(0xffffb074 inferred_trim_b074, 0xffffcd78, k = 0.03) (jsr 0x23b0); counts enabled time 0xffffcd88; called from 0x390fc section 1.
 */
/* ROM address: 0x0004a356; body bytes: 84; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00049312 (84 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint candidate_post_cat_trim_filter(void)

{
  uint uVar1;
  
  DAT_ffffcdb2 = DAT_ffffcd8a;
  uVar1 = (uint)DAT_ffffcd9c;
  if (uVar1 == 1) {
    post_cat_trim_filtered_ffffcd78 = rx8_first_order_filter(inferred_trim_b074_ffffb074_ffffb074,post_cat_trim_filtered_ffffcd78,0.03,1e-05);
    DAT_ffffcd88 = rx8_add_u16_saturate((int)DAT_ffffcd88,1);
    uVar1 = rx8_add_u16_saturate((int)DAT_ffffcd8a,1);
    DAT_ffffcd8a = (short)uVar1;
  }
  else {
    DAT_ffffcd8a = 0;
  }
  return uVar1;
}


