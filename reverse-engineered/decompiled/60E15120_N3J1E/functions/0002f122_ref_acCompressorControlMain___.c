/* [ADDITIONAL SOURCE REVIEW]
 * ac_compressor_control_main [high]: SR-mask-0x10 A/C compressor task: jsr pool 0x2f164=0x3920 with r4=0x10 (at 0x2f128), then callees via pools 0x2f168=0x2eb1c, 0x2f16c=0x2ebda, 0x2f170=0x2f04c, 0x2f174=0x2f0c6, 0x2f178=0x2e9a4, 0x2f17c=0x2e89c, 0x2f180=0x2e840, tail jmp pool 0x2f184=0x3934 (jsr at 0x2f12e/0x2f134/0x2f13a/0x2f140/0x2f146/0x2f14c/0x2f152, jmp at 0x2f15a). Called from slow_task_batch_main 0x117ac (mov.l @(0x11a00,pc) at 0x11820, pool 0x11a00=0x2f122, jsr at 0x11822). Inherited ref_acCompressorControlMain___ name confirmed.
 */
/* ROM address: 0x0002f122; body bytes: 60; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002f5da (60 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ac_compressor_control_main(void)

{
  undefined4 uVar1;
  
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  ac_wot_cut_calc();
  candidate_ac_part_load_cut_calc();
  ac_overheat_toggle();
  candidate_ac_low_threshold_latch();
  ac_clutch_on_gate();
  ref_calculateACClutchOn__();
  ac_clutch_relay_drive_pj7_diag();
  ref_setSR(uVar1);
  return;
}


