/* [ADDITIONAL SOURCE REVIEW]
 * ftp_pressure_latch_min [medium]: Same gate: 0xffffcfe4 = latched sample of 0xffffcfe0, 0xffffcfe8 = running minimum; called from 0x38e12.
 */
/* ROM address: 0x0004f59a; body bytes: 122; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0004d15a (122 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_ftp_pressure_latch_min(void)

{
  if ((DAT_ffffcfbe == 1) && (DAT_ffffcff9 == '\n')) {
    if ((DAT_ffffcff8 == '\0') && ((DAT_ffffcfa6 < DAT_ffffcfaa && (DAT_ffffcfaa <= DAT_ffffcfa8))))
    {
      DAT_ffffcfe4 = DAT_ffffcfe0 * 1.0;
    }
    else if ((DAT_ffffcfa8 <= DAT_ffffcfaa) && (DAT_ffffcff8 != '\0')) {
      DAT_ffffcfe8 = rx8_min_float(DAT_ffffcfe8,DAT_ffffcfe0);
    }
  }
  return;
}


