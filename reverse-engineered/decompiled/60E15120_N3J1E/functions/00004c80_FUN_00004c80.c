/* [ADDITIONAL SOURCE REVIEW]
 * shutdown_peripheral_quiesce [high]: Shutdown quiesce, called from 0x9e68 recovery_finalize_set_pf3_halt (callgraph 0x9e68->0x4c80): jsr 0x5292, ICR_W=0xff, 0x4dee (interrupt_priorities_app_default), 0x4e0e, 0x4e6c, 0x4fd6, 0x5024 (wdt_disable - stops the internal WDT before halt), 0x5036, 0x503e, 0x505a, 0x5062, 0x50aa (gpio_port_direction_setup), 0x527e ref_callsFlash_.
 */
/* ROM address: 0x00004c80; body bytes: 54; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00004c80 (54 bytes). Names prefixed ref_
   are inherited hypotheses. */

void shutdown_peripheral_quiesce(void)

{
  FUN_00005292();
  ICR_W = 0xff;
  interrupt_priorities_app_default();
  FUN_00004e0e();
  FUN_00004e6c();
  FUN_00004fd6();
  wdt_disable();
  FUN_00005036();
  FUN_0000503e();
  FUN_0000505a();
  FUN_00005062();
  candidate_gpio_port_direction_setup();
  ref_callsFlash_0000527e();
  return;
}


