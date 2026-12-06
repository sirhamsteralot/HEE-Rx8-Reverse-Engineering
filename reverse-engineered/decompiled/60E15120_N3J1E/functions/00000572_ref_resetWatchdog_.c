/* [ADDITIONAL SOURCE REVIEW]
 * wdt_keyed_reset [high]: Was ref_resetWatchdog_: RSTCSR_W 0xffffec12 = 0x5a1f (pools 0x596=0x5a1f, 0x598=0xec12), then word 0x5a00 written to 0xffffec10 (pool 0x59a=0xec10) = TCNT reload to 0 (upper key 0x5A selects TCNT per Sh7055h.pdf 13.2.4), read-back at 0x57e, rts delay slot stores the low word of long pool 0x5ac (0xa53c) as a word write (mov.w r0,@r4) to TCSR (0xA5 key): TCSR 0x3c = OVF clear, WT/IT=0 interval mode, TME=1, CKS=100 (phi/512, 3.3 ms overflow @40 MHz). CORRECTION: the 0x5a00 write is TCNT, not TCSR.
 */
/* ROM address: 0x00000572; body bytes: 20; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00000572 (20 bytes). Names prefixed ref_
   are inherited hypotheses. */

void wdt_keyed_reset(void)

{
  WDT_RSTCSR_W__B = 0x5a1f;
  Ramffffec10 = 0x5a00;
  Ramffffec10 = 0xa53c;
  return;
}


