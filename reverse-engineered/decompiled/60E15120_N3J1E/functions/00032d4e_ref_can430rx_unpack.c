/* [ADDITIONAL SOURCE REVIEW]
 * can430_rx_unpack [high]: Copies CAN 0x430 buffer 0xffffbff8..0xffffbffe (pool 0x32de4 = 0xffffbff8, mov.b @(0x1..0x6,r4) at 0x32d58-0x32d74) into shadow cells 0xffffc003..0xffffc009 (pools 0x32de8/0x32dec/0x32df0/0x32df4/0x32df8/0x32dfc/0x32e00). Called from 0x32d24 (bsr at 0x32d3c). Was inherited ref_can430rx_unpack.
 * RAM 0xffffbff8 can430_rx_buffer (uint8): CAN 0x430 mailbox 36 (HCAN1) data buffer, 7 bytes: descriptor 0x4e23c +8 = 0xffffbff8 (ROM bytes at 0x4e244), filled by can_rx_copy_mailbox_to_buffer 0x9890 (called from 0x32d24 with r4 = 0x4e23c, pool 0x32dd8), unpacked by 0x32d4e (pool 0x32de4).
 */
/* ROM address: 0x00032d4e; body bytes: 46; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003306a (46 bytes). Names prefixed ref_
   are inherited hypotheses. */

void can430_rx_unpack(void)

{
  can430_rx_shadow_byte0_ffffc003 = can430_rx_buffer_ffffbff8;
  can430_rx_shadow_byte1_ffffc004 = DAT_ffffbff9;
  can430_rx_shadow_byte2_ffffc005 = DAT_ffffbffa;
  DAT_ffffc006 = DAT_ffffbffb;
  DAT_ffffc007 = DAT_ffffbffc;
  DAT_ffffc008 = DAT_ffffbffd;
  DAT_ffffc009 = DAT_ffffbffe;
  return;
}


