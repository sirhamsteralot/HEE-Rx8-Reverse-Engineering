/* [ADDITIONAL SOURCE REVIEW]
 * fuel_level_bytes_activate [high]: Copies shadow 0xffffc003/0xffffc004/0xffffc005 (pools 0x32de8/0x32dec/0x32df0) to the active fuel-level bytes 0xffffc000/0xffffc001/0xffffc002 (mov.w pools 0x32dca/0x32dcc/0x32dce = 0xc000/0xc001/0xc002, stores at 0x32d82/0x32d8a/0x32d94). Called from 0x32d24 (bsr at 0x32d40).
 * RAM 0xffffc003 can430_rx_shadow_byte0 (uint8): Shadow of CAN 0x430 buffer byte 0 (0xffffbff8): written by 0x32d4e (pool 0x32de8), copied to the active 0xffffc000 by 0x32d7c.
 * RAM 0xffffc004 can430_rx_shadow_byte1 (uint8): Shadow of CAN 0x430 buffer byte 1 (0xffffbff9): written by 0x32d4e (pool 0x32dec), copied to 0xffffc001 by 0x32d7c.
 * RAM 0xffffc005 can430_rx_shadow_byte2 (uint8): Shadow of CAN 0x430 buffer byte 2 (0xffffbffa): written by 0x32d4e (pool 0x32df0), copied to 0xffffc002 by 0x32d7c.
 */
/* ROM address: 0x00032d7c; body bytes: 26; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00033098 (26 bytes). Names prefixed ref_
   are inherited hypotheses. */

void fuel_level_bytes_activate(void)

{
  fuel_level_raw_u8_ffffc000 = can430_rx_shadow_byte0_ffffc003;
  candidate_fuel_sender_a_raw_ffffc001 = can430_rx_shadow_byte1_ffffc004;
  candidate_fuel_sender_b_raw_ffffc002 = can430_rx_shadow_byte2_ffffc005;
  return;
}


