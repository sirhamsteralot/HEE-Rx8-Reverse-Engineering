/* [ADDITIONAL SOURCE REVIEW]
 * can430_rx_freshness_countdown [high]: Per CAN-RX pass (called from 0x2a30e <- task[11] 0x117ac): if 0xffffa400 > 0 (mov.w pool 0x32dd2 = 0xa400, cmp/pl at 0x32da8) reload 0xffffbfff (pool 0x32dd0) with ROM[0x6c183] = 0x10 (pool 0x32e04); else decrement 0xffffbfff while non-zero (tst at 0x32dba, bt/s 0x32dc6).
 */
/* ROM address: 0x00032da0; body bytes: 42; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000330bc (42 bytes). Names prefixed ref_
   are inherited hypotheses. */

void can430_rx_freshness_countdown(void)

{
  if (DAT_ffffa400 == '\0') {
    if (can430_rx_freshness_counter_ffffbfff != '\0') {
      can430_rx_freshness_counter_ffffbfff = can430_rx_freshness_counter_ffffbfff + -1;
    }
  }
  else {
    can430_rx_freshness_counter_ffffbfff = '\x10';
  }
  return;
}


