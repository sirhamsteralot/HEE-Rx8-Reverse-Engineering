/* ROM address: 0x0004e928; body bytes: 40; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0004c3e4 (40 bytes). Names prefixed ref_
   are inherited hypotheses. */

char FUN_0004e928(void)

{
  char cVar1;
  
  cVar1 = '\x01';
  if ((evap_test_running_ffffd040 == '\x01') || (cVar1 = DAT_ffffd0a8, DAT_ffffd0a8 == '\x01')) {
    DAT_ffffcfc6 = 1;
  }
  else {
    DAT_ffffcfc6 = 0;
  }
  return cVar1;
}


