/* ROM address: 0x0003ec48; body bytes: 64; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003f1e4 (64 bytes). Names prefixed ref_
   are inherited hypotheses. */

void FUN_0003ec48(void)

{
  if ((DAT_ffffb334 < 10000.0) || (DAT_ffffd1c5 == '\x01')) {
    DAT_ffffc6c4 = rear_o2_voltage_scaled_ffffad20;
    DAT_ffffc6c0 = rear_o2_voltage_scaled_ffffad20;
  }
  else {
    if (DAT_ffffc6c4 < rear_o2_voltage_scaled_ffffad20) {
      DAT_ffffc6c4 = rear_o2_voltage_scaled_ffffad20;
    }
    if (rear_o2_voltage_scaled_ffffad20 <= DAT_ffffc6c0) {
      DAT_ffffc6c0 = rear_o2_voltage_scaled_ffffad20;
    }
  }
  return;
}


