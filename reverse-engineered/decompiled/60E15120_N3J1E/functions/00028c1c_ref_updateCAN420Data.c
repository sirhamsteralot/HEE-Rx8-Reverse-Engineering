/* ROM address: 0x00028c1c; body bytes: 26; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000295c4 (26 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ref_updateCAN420Data(void)

{
  ref_scaleCoolantTempForCAN__();
  FUN_00028c36();
  FUN_00028c40();
  FUN_00028c4a();
  oil_pressure_gauge_can_status_update();
  FUN_00028c78();
  return;
}


