/* [ADDITIONAL SOURCE REVIEW]
 * adc_group_stuck_check [high]: Returns 1 when any of the per-bank stuck bytes 0xffff9f2a / 0xffff9f2d / 0xffff9f30 is 1, else 0 (byte reads at +1 / +4 / +7 from the 0xffff9f29 base, long pool 0x6a30). Sole caller 0xa3ac (long pool 0xa4d4), which turns it into internal record code 0xDC through the 0xa438 ring. Every store to the three flags in the ROM writes 0 (0x6884 at 0x68d8-0x68de, 0x6b94, 0x6c4c, 0x6cdc), so the flag never rises in this build and the 0xDC record is unreachable. Emulator: (1,0,0) / (0,1,0) / (0,0,1) -> r0 = 1; all zero -> 0.
 * RAM 0xffff9f2a adc_group0_stuck_flag (uint8): Bank-0 group-stuck flag tested by 0x6a28; cleared by 0x6884 and by every bank-0 harvest (0x6b94), and written 1 nowhere in the ROM.
 * RAM 0xffff9f2d adc_group1_stuck_flag (uint8): Bank-1 group-stuck flag tested by 0x6a28, cleared by the bank-1 harvest 0x6c4c; written 1 nowhere in the ROM.
 * RAM 0xffff9f30 adc_group2_stuck_flag (uint8): Bank-2 group-stuck flag tested by 0x6a28, cleared by the bank-2 harvest 0x6cdc; written 1 nowhere in the ROM.
 */
/* ROM address: 0x00006a28; body bytes: 36; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006a28 (36 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined4 adc_group_stuck_check(void)

{
  if (((adc_group0_stuck_flag_ffff9f2a != '\x01') && (adc_group1_stuck_flag_ffff9f2d != '\x01')) && (adc_group2_stuck_flag_ffff9f30 != '\x01')) {
    return 0;
  }
  return 1;
}


