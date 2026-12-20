/* [ADDITIONAL SOURCE REVIEW]
 * misfire_threshold_rpm_lookup [high]: DAT_ffffcb8c = lookup_2d(rpm 0xffffb548, tbl 0x6b9f4 [12 cells, rpm axis 0x7c43c = 780..8500]) -- speed ratio A, all cells 0.0 in this ROM; DAT_ffffcb90 = lookup_2d(rpm, tbl 0x6ba00 [12 cells, axis 0x7c49c]) -- speed ratio B, all cells 0.0. Pools verified: 0x44ac4=0xb548, 0x44ad0=0x6b9f4, 0x44ad4=0x2068, 0x44ac6=0xcb8c, 0x44ad8=0x6ba00, 0x44ac8=0xcb90. Called from 0x287aa.
 * RAM 0xffffcb8c misfire_threshold_rpm_a (float): Speed ratio A from tbl 0x6b9f4 (12-cell rpm map, axis 0x7c43c = 780..8500) -- all cells 0.0 in this ROM, so the speed method cannot confirm; used by 0x447e2 as cb8c*ba44 vs ba48. Second ratio DAT_ffffcb90 from tbl 0x6ba00 (also all-zero).
 * RAM 0xffffcb90 misfire_threshold_rpm_b (float): Speed ratio B from tbl 0x6ba00 (12-cell rpm map, axis 0x7c49c) -- all cells 0.0; used by 0x447e2 as cb90*ba44 vs ba40.
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x00044a78; body bytes: 38; decompiled */

void misfire_threshold_rpm_lookup(void)

{
  undefined4 snapshot_engine_speed_rpm_ffffb548;
  
  snapshot_engine_speed_rpm_ffffb548 = engine_speed_rpm_ffffb548;
  misfire_threshold_rpm_a_ffffcb8c = lookup_2d_descriptor_scaled(engine_speed_rpm_ffffb548,&DAT_0006b9f4);
  misfire_threshold_rpm_b_ffffcb90 = lookup_2d_descriptor_scaled(snapshot_engine_speed_rpm_ffffb548,&DAT_0006ba00);
  return;
}


