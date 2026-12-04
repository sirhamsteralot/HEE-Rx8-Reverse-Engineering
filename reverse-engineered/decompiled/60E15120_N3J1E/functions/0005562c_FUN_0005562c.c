/* [ADDITIONAL SOURCE REVIEW]
 * diag_read_d287 [high]: Mode 01 PID 0x2F read: rts; mov.b @r3,r0 with r3 = 0xffffd287 (mov.w pool 0x5565e = 0xd287 at 0x5562c, load in delay slot 0x55630) returns the fuel-level byte; trailing clamp compares against 0x0100/0x00ff (pools 0x55660/0x55662, cmp/ge at 0x55640) and jsr 0x61d14 (pool 0x556a4).
 */
/* ROM address: 0x0005562c; body bytes: 6; decompiled */

int diag_read_d287(void)

{
  return (int)inferred_ram_d287_ffffd287_ffffd287;
}


