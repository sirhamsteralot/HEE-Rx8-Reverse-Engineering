/* ROM address: 0x000602fc; body bytes: 28; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0005ebec (28 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined4 FUN_000602fc(void)

{
  char cVar2;
  undefined4 uVar1;
  
  cVar2 = FUN_0006229c();
  if (cVar2 != '\0') {
    uVar1 = checksum_cell_change_dispatch();
    return uVar1;
  }
  return 0;
}


