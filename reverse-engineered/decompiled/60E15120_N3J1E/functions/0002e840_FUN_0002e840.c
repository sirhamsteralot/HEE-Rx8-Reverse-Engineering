/* [ADDITIONAL SOURCE REVIEW]
 * ac_clutch_relay_drive_pj7_diag [high]: Writes PJDR_W bit 0x80 (PJ7, pkg pin 183) = (FUN_0005c56c(DAT_ffffbd68) == 1) [diag actuator-override gate]. Called from the A/C task 0x2f122 via pool 0x2f180 (jsr at 0x2f152), not through the 0x2f11c thunk (that one targets 0x2e800); start-up 0x1102a only reaches 0x2e800. Disasm: diag gate pool 0x2e898=0x5c56c, cell pool 0x2e884, PJDR pool 0x2e886, mask pool 0x2e888, cmp/eq 0x1 at 0x2e85a, bit helper pool 0x2e890=0x4bbc.
 */
/* ROM address: 0x0002e840; body bytes: 66; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002ecf8 (66 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined4 ac_clutch_relay_drive_pj7_diag(void)

{
  undefined4 uVar1;
  undefined4 local_c;
  char cStack_8;
  
  cStack_8 = FUN_0005c56c((int)ac_clutch_relay_drive_ffffbd68);
  ref_setSR_PARAM(&local_c,0xe0);
  ref_setRegister_REG_BIT_VAL(0xfffff76c,0x80,cStack_8 == '\x01');
  uVar1 = FUN_00002064(local_c);
  return uVar1;
}


