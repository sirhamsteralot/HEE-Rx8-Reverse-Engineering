/* [ADDITIONAL SOURCE REVIEW]
 * fuel_cut_channel_apply [high]: 146 B; replaces the inherited ref_ hypothesis ref_somethingFuelCutRelated (body now fully traced). mask = fuel_cut_bitmask_get() at 0xf976; if (mask & u16[PTR_DAT_0004e27c + 2*param]) != 0 the injector pulse writes are skipped (early return); else for i in 0..2 with DAT_0004e2ce[3*param+i]==1 calls thunk 0x84c2 (4-byte body a343 0009 = bra 0x8b4c, ROM-verified) -> 0x8b4c injector_pulse_program with channel id DAT_0004e2c8[3*param+i] and r5 = int(fr4/0.25) (float ROM 0xfa90 = 0.25); then sets 0xffffa56c = 1 via tail 0xfa06. Callers 0xf91e (<- 0x21106 <- 0x11c78) and 0x21124 (<- 0x11c84).
 * RAM 0xffffa56c fuel_cut_applied_flag (uint8): Set to 1 via the 0xfa06 tail at the end of 0xf960 after the per-channel cut/pulse apply.
 */
/* ROM address: 0x0000f960; body bytes: 146; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0000f964 (146 bytes). Names prefixed ref_
   are inherited hypotheses. */

void fuel_cut_channel_apply(float param_1,byte param_2)

{
  ushort uVar1;
  int iVar2;
  char *pcVar3;
  char *pcVar4;
  
  uVar1 = fuel_cut_bitmask_get();
  if ((uVar1 & *(ushort *)((int)&tbl_injector_channel_bitmask_0004e27c + (uint)param_2 * 2)) == 0) {
    iVar2 = 0;
    pcVar4 = &tbl_injector_channel_select_0004e2c8 + (uint)param_2 * 3;
    pcVar3 = &tbl_injector_channel_enable_0004e2ce + (uint)param_2 * 3;
    do {
      if (*pcVar3 == '\x01') {
        jump_to_injector_pulse_program((int)*pcVar4,(int)(param_1 / 0.25));
      }
      iVar2 = iVar2 + 1;
      pcVar4 = pcVar4 + 1;
      pcVar3 = pcVar3 + 1;
    } while (iVar2 < 3);
    FUN_0000fa06();
    return;
  }
  return;
}


