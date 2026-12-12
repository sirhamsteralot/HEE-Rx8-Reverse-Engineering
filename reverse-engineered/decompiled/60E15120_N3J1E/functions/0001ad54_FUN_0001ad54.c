/* ROM address: 0x0001ad54; body bytes: 28; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0001b804 (28 bytes). Names prefixed ref_
   are inherited hypotheses. */

char FUN_0001ad54(void)

{
  inferred_barometric_pressure_ffffad14 = baro_pressure_kpa_ffffa3dc;
  if (DAT_ffffc5d7 == '\x01') {
    inferred_barometric_pressure_ffffad14 = 0x42ca999a;
  }
  return DAT_ffffc5d7;
}


