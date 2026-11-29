/* [ADDITIONAL SOURCE REVIEW]
 * pid01_byte2_readiness_mask [high]: PID 01 byte C thunk: mov.w @(0x55394,pc),r2 -> r2 = 0xffffd289; rts; mov.b @r2,r0 (delay slot 0x552aa). Returns RAM 0xffffd289.
 */
/* ROM address: 0x000552a6; body bytes: 6; decompiled */

int pid01_byte2_readiness_mask(void)

{
  return (int)readiness_mask_byte_ffffd289;
}


