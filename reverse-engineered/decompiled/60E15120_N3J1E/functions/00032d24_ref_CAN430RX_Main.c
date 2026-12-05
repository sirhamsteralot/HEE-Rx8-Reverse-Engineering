/* [ADDITIONAL SOURCE REVIEW]
 * can430_rx_main [high]: CAN 0x430 RX handler (was inherited ref_CAN430RX_Main): jsr 0x9890 (can_rx_copy_mailbox_to_buffer, pool 0x32ddc) with r4 = pool 0x32dd8 = 0x4e23c, the mailbox descriptor (ROM bytes 00000430 01240700 ffffbff8 01000000: id 0x430, +4=0x01 receive, +5=0x24 mailbox 36 = HCAN1, +6=0x07 DLC 7, +8=0xffffbff8 buffer); on r0==0 (extu.b/tst at 0x32d2e-0x32d30) jsr 0xe048 (pool 0x32de0), bsr 0x32d4e (unpack, at 0x32d3c), bsr 0x32d7c (activate, at 0x32d40), bra 0x32d96 (freshness reload, at 0x32d44). Called from can_rx_main_key_gated 0xdbf6 (pool 0xdca8), itself from ref_CANHandler 0x2a266.
 */
/* ROM address: 0x00032d24; body bytes: 42; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00033040 (42 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint can430_rx_main(void)

{
  uint uVar1;
  
  uVar1 = can_rx_copy_mailbox_to_buffer(&DAT_0004e23c);
  if ((uVar1 & 0xff) == 0) {
    FUN_0000e048();
    can430_rx_unpack();
    fuel_level_bytes_activate();
    uVar1 = can430_rx_freshness_reload();
    return uVar1;
  }
  return uVar1 & 0xff;
}


