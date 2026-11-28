/* [ADDITIONAL SOURCE REVIEW]
 * checksum_cell_change_dispatch [high]: 8-byte body: mov.w @(0x3df84,pc),r2 -> r2 = 0xffffc63c (word @0x3df84 = 0xc63c sign-extended); mov #0x1,r3; rts; mov.b r3,@r2. Sets 0xffffc63c = 1 and returns 1; called by the atomic cell reader 0x3db54 (jsr pool @0x3dd9c) when byte@cell != ~byte@(cell+1).
 * RAM 0xffffc63c checksum_error_flag (u8): Set to 1 by 0x3de68 (mov.b #1 -> [0x3df84] = 0xffffc63c) whenever a checksummed cell read (0x3db54) finds byte@cell != ~byte@(cell+1).
 */
/* ROM address: 0x0003de68; body bytes: 8; decompiled */

void checksum_cell_change_dispatch(void)

{
  checksum_error_flag_ffffc63c = 1;
  return;
}


