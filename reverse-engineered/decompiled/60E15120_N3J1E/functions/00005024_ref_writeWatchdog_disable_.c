/* [ADDITIONAL SOURCE REVIEW]
 * wdt_disable [high]: Was ref_writeWatchdog_disable_: RSTCSR_W 0xffffec12 = 0x5a1f (pools 0x514e=0x5a1f, 0x5150=0xec12), rts delay slot writes long pool 0x51ac = 0x0000a518 to 0xffffec10 (pool 0x5152=0xec10): TCSR 0x18 = TME=0, timer stopped (Sh7055h.pdf 13.2.2 bit 5). Caller 0x4c80 shutdown_peripheral_quiesce (callgraph 0x4c80->0x5024); 0x5032 is a 4-byte bra back to 0x5024.
 */
/* ROM address: 0x00005024; body bytes: 14; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00005024 (14 bytes). Names prefixed ref_
   are inherited hypotheses. */

void wdt_disable(void)

{
  WDT_RSTCSR_W__B = 0x5a1f;
  Ramffffec10 = 0xa518;
  return;
}


