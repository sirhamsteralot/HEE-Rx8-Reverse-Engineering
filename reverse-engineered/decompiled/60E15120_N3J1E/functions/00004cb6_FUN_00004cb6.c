/* ROM address: 0x00004cb6; body bytes: 58; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00004cb6 (58 bytes). Names prefixed ref_
   are inherited hypotheses. */

void FUN_00004cb6(void)

{
  FUN_00004dea();
  jump_to_interrupt_priorities_app_default();
  FUN_00004e0a();
  FUN_00004e12();
  FUN_00004f00();
  FUN_00005020();
  ref_writeWatchdog_disable_00005032();
  FUN_0000503a();
  FUN_00005056();
  FUN_0000505e();
  FUN_000050a6();
  FUN_0000522a();
  ref_callsFlash_0000528e();
  FUN_000052b0();
  return;
}


