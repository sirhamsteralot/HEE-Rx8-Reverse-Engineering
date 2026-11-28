/* [ADDITIONAL SOURCE REVIEW]
 * readiness_mask_byte_update [high]: Writes 0xffffd289 (pool @0x5a12e): 0x6d if 0xffffcd0c & 0x60, else 0x69 if & 0x1c, else 0x68 if & 0x80, else 0. Same callers as 0x5a020 (jsr at 0x11910).
 * RAM 0xffffd289 readiness_mask_byte (u8): PID 01 byte C source: read by 0x552a6 (pool @0x55394) and masked into byte D by 0x552ac; written by 0x5a0a2 = 0x6d/0x69/0x68/0 from 0xffffcd0c (pool @0x5a12e).
 */
/* ROM address: 0x0005a0a2; body bytes: 136; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0005885a (136 bytes). Names prefixed ref_
   are inherited hypotheses. */

int readiness_mask_byte_update(void)

{
  int iVar1;
  
  if (((monitor_support_status_ffffcd0c & 0x40) == 0) && ((monitor_support_status_ffffcd0c & 0x20) == 0)) {
    if ((((monitor_support_status_ffffcd0c & 0x10) == 0) && ((monitor_support_status_ffffcd0c & 8) == 0)) && ((monitor_support_status_ffffcd0c & 4) == 0)) {
      iVar1 = -((((int)(char)monitor_support_status_ffffcd0c & 0x80U) == 0) - 1);
      if (iVar1 == 1) {
        readiness_mask_byte_ffffd289 = 0x68;
      }
      else {
        readiness_mask_byte_ffffd289 = 0;
      }
    }
    else {
      iVar1 = 1;
      readiness_mask_byte_ffffd289 = 0x69;
    }
  }
  else {
    iVar1 = 1;
    readiness_mask_byte_ffffd289 = 0x6d;
  }
  return iVar1;
}


