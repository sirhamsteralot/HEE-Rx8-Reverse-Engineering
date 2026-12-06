/* [ADDITIONAL SOURCE REVIEW]
 * interrupt_priorities_app_default [high]: Writes IPRA..IPRL = 0, 0x9000, 0xb, 0x9099, 0x990, 0x9090, 0x9099, 0x9999, 0x99b0, 0x999, 0x9999, 0x9909 and ICR_W=0xff (same block as the tail of ref_setRegisters 0x4d2e); IPRL=0x9909 leaves WDT ITI priority bits[7:4] = 0 -> masked (Sh7055h.pdf table 7.3: WDT ITI in IPRL 7-4). Caller 0x4c80.
 */
/* ROM address: 0x00004dee; body bytes: 24; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00004dee (24 bytes). Names prefixed ref_
   are inherited hypotheses. */

void interrupt_priorities_app_default(void)

{
  UBC_UBARH_W = 0x7fffffff;
  UBC_UBAMRH_W = 0x7fffffff;
  UBC_UBBR_W = 0xe8;
  UBC_UBCR_W = 0;
  return;
}


