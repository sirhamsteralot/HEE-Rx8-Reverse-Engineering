/* [ADDITIONAL SOURCE REVIEW]
 * readiness_supported_byte_update [high]: Writes 0xffffd288 (pool @0x5a12a): 7 if 0xffffcd0c (pool @0x5a12c) has any of bits 0x40/0x20/0x10/0x08/0x04 set, else 6 if bit 0x80, else 0. Called from dtc_fault_service_batch 0x118d0 (jsr at 0x1190a) and boot init 0x1102a.
 * RAM 0xffffd288 readiness_supported_byte (u8): PID 01 byte B source: read by 0x552a0 (pool @0x55392), written by 0x5a020 = 7/6/0 from status 0xffffcd0c (pool @0x5a12a).
 * RAM 0xffffcd0c monitor_support_status (u8): Monitor support status byte read by 0x5a020/0x5a0a2 to derive readiness bytes 0xffffd288/0xffffd289; written by 0x49308 (jsr at 0x3922a in 0x390fc section 2) via helpers 0x495e0/0x4963e/0x496c6 scanning readiness descriptor tables 0x4e374/0x4e354.
 */
/* ROM address: 0x0005a020; body bytes: 130; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000587d8 (130 bytes). Names prefixed ref_
   are inherited hypotheses. */

int readiness_supported_byte_update(void)

{
  int iVar1;
  
  if (((((monitor_support_status_ffffcd0c & 0x40) == 0) && ((monitor_support_status_ffffcd0c & 0x20) == 0)) &&
      ((monitor_support_status_ffffcd0c & 0x10) == 0)) && (((monitor_support_status_ffffcd0c & 8) == 0 && ((monitor_support_status_ffffcd0c & 4) == 0)))) {
    iVar1 = -((((int)(char)monitor_support_status_ffffcd0c & 0x80U) == 0) - 1);
    if (iVar1 == 1) {
      readiness_supported_byte_ffffd288 = 6;
    }
    else {
      readiness_supported_byte_ffffd288 = 0;
    }
  }
  else {
    iVar1 = 1;
    readiness_supported_byte_ffffd288 = 7;
  }
  return iVar1;
}


