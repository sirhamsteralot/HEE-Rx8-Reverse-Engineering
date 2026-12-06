/* [ADDITIONAL SOURCE REVIEW]
 * boot_clean_marker_check [high]: Returns (byte @0xffffdfec == 0x55): mov.w pool 0x6c2=0xdfec, mov.b @r0,r0 at 0x626, cmp/eq 0x55 at 0x62a, r4 = 1/0. Called from 0x5b0 wdt_overflow_reset_check which stores the result to reset_cause 0xffffdfa8 (pool 0x6b6=0xdfa8). 0x55 marks a previous boot that completed the ring dispatch cleanly (sbl_bootloader_labels ring scan requires 0xffffdfec=='U'); 0x450 writes 0xaa when not 0x55.
 * RAM 0xffffdfec boot_clean_marker (uint8): Read by 0x624 boot_clean_marker_check (pool 0x6c2=0xdfec, cmp/eq 0x55) and required == 0x55 by the ring scan 0x364 path (sbl_bootloader_labels.json); 0x450 writes 0xaa to it when it != 0x55 at boot (00000450_FUN_00000450.c). 0x55 = previous boot completed the cold-entry ring dispatch cleanly; stored result goes to reset_cause 0xffffdfa8 by 0x5b0.
 */
/* ROM address: 0x00000624; body bytes: 18; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00000624 (18 bytes). Names prefixed ref_
   are inherited hypotheses. */

bool boot_clean_marker_check(void)

{
  return boot_clean_marker_ffffdfec == 'U';
}


