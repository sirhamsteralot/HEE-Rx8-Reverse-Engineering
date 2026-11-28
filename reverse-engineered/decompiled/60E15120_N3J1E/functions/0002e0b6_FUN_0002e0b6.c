/* ROM address: 0x0002e0b6; body bytes: 34; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002e63a (34 bytes). Names prefixed ref_
   are inherited hypotheses. */

int FUN_0002e0b6(void)

{
  int iVar1;
  
  iVar1 = -((((int)monitor_support_status_ffffcd0c & 0x80U) == 0) - 1);
  DAT_ffffbd49 = iVar1 == 1;
  return iVar1;
}


