/* [ADDITIONAL SOURCE REVIEW]
 * can430_comm_timeout_check [medium]: While engine_running 0xffffaa68 == 1 (pool 0xe016, cmp/eq at 0xdf72) and engine_stopped_latch 0xffffb578 != 1 (pool 0xe018): if freshness counter 0xffffbfff == 0 (pool 0xe022, tst at 0xdf8a) and no stored fault id 0x81 (mov.w pool 0xe024 = 0x0081; jsr ref_getFaultStatus__ 0x66a00 pool 0xe034) then 0xffffa403 = 1 (pool 0xe026), else 0xffffa403 = 0. id 0x81 -> slot 0x77 -> code 0xc155 (u16 @0x7df42+0x81*2, code @0x7e560+0x77*2). 0xffffa403 also read by 0x547ee. Called from 0x2a30e.
 * RAM 0xffffa403 can430_comm_timeout_flag (uint8): Set to 1 by 0xdf6a while the engine runs, the CAN 0x430 freshness counter 0xffffbfff == 0, and no fault id 0x81 (slot 0x77, code 0xc155) is stored; cleared otherwise (pools 0xe022/0xe024/0xe026); also read by 0x547ee.
 */
/* ROM address: 0x0000df6a; body bytes: 72; decompiled */

char candidate_can430_comm_timeout_check(void)

{
  char cVar1;
  
  cVar1 = engine_running_flag_ffffaa68;
  if ((engine_running_flag_ffffaa68 == '\x01') && (cVar1 = '\x01', engine_stopped_latch_ffffb578 != '\x01')) {
    if ((can430_rx_freshness_counter_ffffbfff == '\0') && (cVar1 = ref_getFaultStatus__(0x81), cVar1 == '\0')) {
      can430_comm_timeout_flag_ffffa403 = 1;
      return '\0';
    }
    cVar1 = '\0';
    can430_comm_timeout_flag_ffffa403 = 0;
  }
  return cVar1;
}


