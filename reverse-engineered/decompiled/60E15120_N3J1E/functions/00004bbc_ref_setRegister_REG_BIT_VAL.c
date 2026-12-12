/* [ADDITIONAL SOURCE REVIEW]
 * gpio_bit_set_clear_16 [high]: 16-bit RMW helper: r3 = *r4; r6==0 ? r3 &= ~r5 : r3 |= r5; *r4 = r3 (0x4bbc-0x4bd0, ROM-verified). Used by 0x70ac/0x7188 for the PHDR 0xfffff72c channel select (masks 0x4000/0x8000 = PH14/PH15, pools 0x716a/0x7180) and by 0x71ea for the PGDR_W 0xfffff764 bit0 CS/latch strobe (pools 0x725c, r5=1 at 0x71fe/0x723a). Emulator: PHDR after 0x70ac(0/1/2) = 0x0180/0x4180/0x8180.
 */
/* ROM address: 0x00004bbc; body bytes: 24; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00004bbc (16 bytes). Names prefixed ref_
   are inherited hypotheses. */

void gpio_bit_set_clear_16(ushort *param_1,ushort param_2,short param_3)

{
  if (param_3 == 0) {
    *param_1 = *param_1 & ~param_2;
    return;
  }
  *param_1 = *param_1 | param_2;
  return;
}


