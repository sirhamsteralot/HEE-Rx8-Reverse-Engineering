/* [ADDITIONAL SOURCE REVIEW]
 * reset_cause_dispatch [medium]: Dispatches on reset cause: r14 = pool 0x400=0xdfb4, reads u16 @0xffffdfb4 (ring index), byte @0xffffdfa8 (pool 0x3fc=0xdfa8, reset_cause), computes record offset r4<<3 + long pool 0x414, jsr word pool 0x402=0x210 or long pool 0x418; increments u16 @0xffffdfb4 saturating at 0x64 (0x39a-0x3a8). Called from 0x5b0 (pool 0x6ba=0x364) and 0x6c8 cold_entry_ring_dispatch_loop (pool 0x7a4=0x364).
 * RAM 0xffffdfa8 reset_cause (uint8): Reset-cause selector: written by the param!=0 branch of 0x4e0 (pool 0x590=0xdfa8) and by 0x5b0; selects the 0x210 vs 0x450 dispatch in 0x364/0x338.
 */
/* ROM address: 0x00000364; body bytes: 76; decompiled */

void candidate_reset_cause_dispatch(void)

{
  int iVar1;
  
  if (reset_cause_ffffdfa8 == '\0') {
    iVar1 = FUN_00000210();
  }
  else {
    iVar1 = FUN_00000450(&DAT_ffffd4e0 + (uint)DAT_ffffdfb4 * 8);
  }
  if ((iVar1 == 1) && (DAT_ffffdfb4 = DAT_ffffdfb4 + 1, 99 < DAT_ffffdfb4)) {
    DAT_ffffdfb4 = 0;
  }
  return;
}


