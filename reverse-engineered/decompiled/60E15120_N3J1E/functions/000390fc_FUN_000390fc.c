/* [ADDITIONAL SOURCE REVIEW]
 * slow_monitor_eval_batch [high]: 634-byte SR-masked (0x3920/0x3934, mask 0x10) monitor evaluation batch in 4 sections, called from 0x117ac. Section 1 hosts the post-cat-trim chain (0x4a1fa, 0x4a356, 0x4a3fc, 0x4a5aa, 0x4a770, 0x4a7fa, 0x4a84e, jsr at 0x391f4); section 3 hosts the catalyst chain (0x3ec48, 0x3ec88, 0x3eefc, 0x3f11e, 0x3f210, 0x4220c, 0x42270, 0x4228e, 0x43b2c, 0x43ba6, 0x43c08, 0x43e64, jsr at 0x392d8, pool @0x39480 = 0x43e64).
 */
/* ROM address: 0x000390fc; body bytes: 634; decompiled */

void slow_monitor_eval_batch(void)

{
  undefined4 uVar1;
  
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  ref_vehicleDistanceCalc_();
  FUN_0004e7da();
  FUN_0004e852();
  FUN_0004e8c6();
  FUN_0004f9b6();
  FUN_0004f8ea();
  FUN_0004f840();
  FUN_00050a18();
  FUN_000512c2();
  evap_test_start();
  FUN_0005138a();
  FUN_00051474();
  FUN_000514c8();
  FUN_0004e928();
  FUN_0004ecd0();
  FUN_0004ecf8();
  FUN_0004ea14();
  FUN_0004ed14();
  FUN_0004f268();
  FUN_0004eac0();
  FUN_0004e950();
  FUN_0004e96c();
  FUN_0004e9d0();
  FUN_0004eb2e();
  candidate_pd7_condition_calc();
  FUN_0004ed80();
  FUN_0004f09c();
  FUN_0004f31a();
  FUN_00051d58();
  FUN_0004f3c2();
  FUN_000529a0();
  FUN_0004e4e8();
  FUN_0003a152();
  candidate_post_cat_trim_enable_calc();
  candidate_post_cat_trim_filter();
  candidate_post_cat_trim_lean_latch();
  candidate_post_cat_trim_rich_latch();
  candidate_post_cat_trim_threshold_calc();
  candidate_post_cat_trim_fault_aggregate();
  post_cat_trim_dtc_set();
  FUN_0003a1d4();
  FUN_0003a282();
  FUN_0003a53c();
  FUN_0003a856();
  FUN_0003a6c8();
  FUN_0003a8cc();
  ref_setSR(uVar1);
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  FUN_00049308();
  FUN_0003a934();
  FUN_0003aa98();
  FUN_0003d7de();
  FUN_0003da86();
  FUN_0003ab08();
  FUN_0003add6();
  FUN_0003ac74();
  FUN_0003ae02();
  FUN_0003b214();
  FUN_0003b5a6();
  FUN_0003b3ea();
  FUN_0003b57a();
  FUN_0003c124();
  FUN_0003c254();
  FUN_0003c3c4();
  FUN_0003c502();
  ref_setSR(uVar1);
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  FUN_0003ec48();
  FUN_0003ec88();
  FUN_0003eefc();
  FUN_0003f11e();
  FUN_0003f210();
  ref_lambdaRelated();
  FUN_00042270();
  FUN_0004228e();
  candidate_catalyst_monitor_latch_calc();
  candidate_catalyst_temp_steady_calc();
  catalyst_monitor_enable_calc();
  catalyst_efficiency_evaluate();
  ref_setSR(uVar1);
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  FUN_00049c5a();
  FUN_00049cd6();
  FUN_00049e16();
  FUN_000498da();
  FUN_00049878();
  FUN_000497ca();
  FUN_00049836();
  FUN_00049bf0();
  FUN_00049964();
  FUN_00049b24();
  FUN_00049730();
  FUN_00049ea8();
  FUN_00049f30();
  FUN_0004a184();
  FUN_0004a11c();
  FUN_0004a8ec();
  FUN_0004c01e();
  ref_counterReset();
  FUN_0004c0a8();
  FUN_0004c418();
  FUN_0004c1ee();
  ref_setSR(uVar1);
  return;
}


