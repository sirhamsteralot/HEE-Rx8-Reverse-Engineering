/* [ADDITIONAL SOURCE REVIEW]
 * catalyst_temp_steady_calc [medium]: Reads catalyst temperature model 0xffffc648 into 0xffffcad0 and tracks delta rpm (0xffffcab8) / delta load (0xffffcabc); called from 0x390fc section 3 before 0x43c08.
 */
/* ROM address: 0x00043ba6; body bytes: 10; decompiled */

void candidate_catalyst_temp_steady_calc(void)

{
  DAT_ffffcad0 = DAT_ffffc648;
  return;
}


