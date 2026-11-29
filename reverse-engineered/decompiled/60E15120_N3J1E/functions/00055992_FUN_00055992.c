/* [ADDITIONAL SOURCE REVIEW]
 * dtc_clear_begin [high]: Mode 04 / UDS 0x14 clear prologue: sets 0xffffd1c5 = 1 (DTC setting disabled), 0xffffd1c4 = 0x17 (countdown), byte @0xffffd1c9 = arg, then calls 0x5fd84 (RAM-zeroing chain 0x5ff30/0x6004a/0x601b2/0x6028c). Called from uds_service_14_clear_diagnostic_information 0x558ac.
 */
/* ROM address: 0x00055992; body bytes: 20; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00053cae (20 bytes). Names prefixed ref_
   are inherited hypotheses. */

void dtc_clear_begin(undefined1 param_1)

{
  DAT_ffffd1c5 = 1;
  DAT_ffffd1c4 = 0x17;
  DAT_ffffd1c9 = param_1;
  FUN_0005fd84();
  return;
}


