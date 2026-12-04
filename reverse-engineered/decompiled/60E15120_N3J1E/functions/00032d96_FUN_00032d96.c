/* [ADDITIONAL SOURCE REVIEW]
 * can430_rx_freshness_reload [high]: Loads freshness counter 0xffffbfff (mov.w pool 0x32dd0 = 0xbfff) with the calibration byte ROM[0x6c183] = 0x10 (mov.l pool 0x32e04 = 0x0006c183; mov.b @r3,r2 at 0x32d9a; mov.b r2,@r1 at 0x32d9e). Tail-called from 0x32d24 (bra at 0x32d44) on every received 0x430 frame.
 * RAM 0xffffbfff can430_rx_freshness_counter (uint8): Freshness countdown for CAN 0x430: reloaded with cal byte ROM[0x6c183] = 0x10 by 0x32d96 on each frame (and by 0x32da0 when 0xffffa400 > 0), decremented by 0x32da0 (pool 0x32dd0 = 0xbfff); 0xdf6a flags a comm timeout (0xffffa403) when it reaches 0 while the engine runs and no fault id 0x81 is stored.
 */
/* ROM address: 0x00032d96; body bytes: 10; decompiled */

void can430_rx_freshness_reload(void)

{
  can430_rx_freshness_counter_ffffbfff = 0x10;
  return;
}


