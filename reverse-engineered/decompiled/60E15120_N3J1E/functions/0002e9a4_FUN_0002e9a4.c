/* [ADDITIONAL SOURCE REVIEW]
 * ac_clutch_on_gate [high]: Sets ac_clutch_on 0xffffbd69 (pool 0x2eb58) = 1 only when engine-running flag 0xffffbf3c == 1 (pool 0x2eb5a), engine_running_timer 0xffffa424 (pool 0x2eb5c) >= engine-on-time threshold 0xffffbd88, injectors_off 0xffffa42c == 0 (pool 0x2ea30), counter 0xffffbd92 > 2, rpm gates bd96==1/bd97==0 (rpm 0xffffb548 pool 0x2ea32 vs 600.0 at ROM 0x774c0 pool 0x2ea3c with inner 400.0 = 600 + (-200.0, 0xc3480000 at pool 0x2ea38), and 7800.0 at ROM 0x774c4 pool 0x2ea44 with inner 7300.0 = 7800 - 500.0 at ROM 0x774c8 pool 0x2ea40), coolant gate bd98==0 (118.0 at ROM 0x774cc pool 0x2ea4c, inner 115.5 = 118 - 2.5 at ROM 0x774d0 pool 0x2ea48, keyed on 0xffffa98c pool 0x2ea34), 0xffffc5e6==0 (pool 0x2eb5e), bd72==0, bd73==0, bd76==1. bd88 = rx8_lookup_2d_raw_u16 (helper pool 0x2ea54=0x20c4) of coolant against tbl descriptor 0x6a95c (pool 0x2ea50); bd92 incremented via 0x2478 while a42c==0.
 * RAM 0xffffbd76 ac_overheat_toggle (uint8): Toggled by 0x2f04c (pool 0x2f108) each time counter 0xffffbd8a runs down from 0x138 (ROM 0x774be) while coolant 0xffffa98c >= 110.0 C (ROM 0x77500). Read at 0x2eae0 (pool 0x2eb80): must be 1 for ac_clutch_on 0xffffbd69 in 0x2e9a4. Exact toggle purpose not fully verified.
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x0002e9a4; body bytes: 320; decompiled */

undefined1 * ac_clutch_on_gate(void)

{
  byte snapshot_engine_injectors_off_ffffa42c;
  undefined1 *puVar2;
  float fVar3;
  float fVar4;
  float snapshot_inferred_coolant_temperature_ffffa98c;
  float snapshot_engine_speed_rpm_ffffb548;
  
  snapshot_engine_injectors_off_ffffa42c = engine_injectors_off_ffffa42c;
  fVar4 = 7300.0;
  fVar3 = 115.5;
  snapshot_inferred_coolant_temperature_ffffa98c = inferred_coolant_temperature_ffffa98c;
  snapshot_engine_speed_rpm_ffffb548 = engine_speed_rpm_ffffb548;
  DAT_ffffbd88 = rx8_lookup_2d_raw_u16(inferred_coolant_temperature_ffffa98c,&tbl_engine_on_time_threshold_0006a95c);
  if (snapshot_engine_speed_rpm_ffffb548 < 600.0) {
    if (snapshot_engine_speed_rpm_ffffb548 < 400.0) {
      DAT_ffffbd96 = 0;
    }
  }
  else {
    DAT_ffffbd96 = 1;
  }
  if (snapshot_engine_speed_rpm_ffffb548 < 7800.0) {
    if (snapshot_engine_speed_rpm_ffffb548 < fVar4) {
      DAT_ffffbd97 = '\0';
    }
  }
  else {
    DAT_ffffbd97 = '\x01';
  }
  if (snapshot_inferred_coolant_temperature_ffffa98c < 118.0) {
    if (snapshot_inferred_coolant_temperature_ffffa98c < fVar3) {
      DAT_ffffbd98 = '\0';
    }
  }
  else {
    DAT_ffffbd98 = '\x01';
  }
  puVar2 = (undefined1 *)(uint)inferred_ram_bf3c_ffffbf3c_ffffbf3c;
  if ((((((puVar2 == (undefined1 *)((int)&vector_Poweron_Reset + 1)) &&
         (puVar2 = (undefined1 *)(int)DAT_ffffbd88, puVar2 <= (undefined1 *)(int)engine_running_timer_ffffa424)) &&
        (puVar2 = (undefined1 *)(uint)snapshot_engine_injectors_off_ffffa42c, puVar2 == (undefined1 *)0x0)) &&
       ((puVar2 = &DAT_ffffbd92, 2 < DAT_ffffbd92 &&
        (puVar2 = (undefined1 *)(uint)DAT_ffffbd96,
        puVar2 == (undefined1 *)((int)&vector_Poweron_Reset + 1))))) &&
      ((puVar2 = (undefined1 *)(int)DAT_ffffbd97, puVar2 == (undefined1 *)0x0 &&
       ((puVar2 = &DAT_ffffbd98, DAT_ffffbd98 == '\0' && (DAT_ffffc5e6 == '\0')))))) &&
     ((ac_wot_cut_active_ffffbd72 == '\0' &&
      ((ac_load_cut_active_ffffbd73 == '\0' &&
       (puVar2 = (undefined1 *)(uint)ac_overheat_toggle_ffffbd76,
       puVar2 == (undefined1 *)((int)&vector_Poweron_Reset + 1))))))) {
    ac_clutch_on_ffffbd69 = 1;
  }
  else {
    ac_clutch_on_ffffbd69 = 0;
  }
  if (snapshot_engine_injectors_off_ffffa42c == 0) {
    puVar2 = (undefined1 *)rx8_add_u8_saturate((int)(char)DAT_ffffbd92,1);
    DAT_ffffbd92 = (byte)puVar2;
  }
  else {
    DAT_ffffbd92 = 0;
  }
  return puVar2;
}


