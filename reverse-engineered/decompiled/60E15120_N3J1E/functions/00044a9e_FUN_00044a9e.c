/* [ADDITIONAL SOURCE REVIEW]
 * misfire_threshold_load_lookup [high]: DAT_ffffcb94 = lookup_2d(rpm, tbl 0x6ba0c [12 cells, rpm axis 0x7c4fc, data 0.30..0.75]) -- fdt ratio A; DAT_ffffcb98 = lookup_2d(rpm, tbl 0x6ba18 [12 cells, axis 0x7c55c, data 0.60..0.95]) -- fdt ratio B. Both rpm-indexed (input 0xffffb548 via pool 0x44ac4). Used by 0x4489c as cb94*ba54 < ba58 || cb98*ba54 < ba50. Called from 0x287aa.
 * RAM 0xffffcb94 misfire_threshold_load_a (float): Fdt ratio A lookup (tbl 0x6ba0c, 12-cell rpm map, data 0.30..0.75) -> DAT_ffffcb94; used by 0x4489c as cb94*ba54 vs ba58. (The upstream defs name these 'Load Limit A/B', but the axis is rpm and the cells are dimensionless neighbor ratios.)
 * RAM 0xffffcb98 misfire_threshold_load_b (float): Fdt ratio B lookup (tbl 0x6ba18, 12-cell rpm map, data 0.60..0.95) -> DAT_ffffcb98; used by 0x4489c as cb98*ba54 vs ba50.
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x00044a9e; body bytes: 38; decompiled */

void misfire_threshold_load_lookup(void)

{
  undefined4 snapshot_engine_speed_rpm_ffffb548;
  
  snapshot_engine_speed_rpm_ffffb548 = engine_speed_rpm_ffffb548;
  misfire_threshold_load_a_ffffcb94 = lookup_2d_descriptor_scaled(engine_speed_rpm_ffffb548,&tbl_load_limit_a_0006ba0c);
  misfire_threshold_load_b_ffffcb98 = lookup_2d_descriptor_scaled(snapshot_engine_speed_rpm_ffffb548,&tbl_load_limit_b_0006ba18);
  return;
}


