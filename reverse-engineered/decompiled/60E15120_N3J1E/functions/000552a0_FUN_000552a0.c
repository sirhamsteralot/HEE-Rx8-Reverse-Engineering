/* [ADDITIONAL SOURCE REVIEW]
 * pid01_byte1_readiness_supported [high]: PID 01 byte B thunk: mov.w @(0x55392,pc),r3 -> r3 = 0xffffd288; rts; mov.b @r3,r0 (delay slot 0x552a4). Returns RAM 0xffffd288.
 */
/* ROM address: 0x000552a0; body bytes: 6; decompiled */

int pid01_byte1_readiness_supported(void)

{
  return (int)readiness_supported_byte_ffffd288;
}


