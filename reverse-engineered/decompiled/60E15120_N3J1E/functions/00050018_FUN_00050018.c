/* [CROSS-ECU / RX8DEFS REVIEW]
 * Descriptor 0x0006b4b0: Table 2D - 368 Check DataType (RX8Defs data pointer, axes and dimensions match).
 */
/* [ADDITIONAL SOURCE REVIEW]
 * evap_pressure_drop_calc [medium]: When test running && elapsed >= lookup_2d(fuel level 0xffff867c, tbl 0x6b4b0) && 0xffffcf85 < 0x28: 0xffff8684 = 0xffffcfe0 - 0xffffcfe8 (total pressure drop during the sealed test); called from 0x3957c.
 * RAM 0xffff867c fuel_level_e2ram_cell (floatpair): E2RAM-backed checksummed float cell holding filtered fuel level %: written from 0xffffcf90 when (0xffffcfb5 & 0x80) == 0 by 0x4e60a/0x4e622; X axis of the leak thresholds (0x50018 tbl 0x6b4b0, 0x50b58, 0x5104a, ...).
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x00050018; body bytes: 152; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0004dc34 (152 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined1 * candidate_evap_pressure_drop_calc(void)

{
  ushort snapshot_DAT_ffffcfaa;
  undefined1 *puVar2;
  undefined4 uVar3;
  undefined4 uVar4;
  
  snapshot_DAT_ffffcfaa = DAT_ffffcfaa;
  uVar4 = 0;
  uVar3 = ref_readValue_float_DEFAULTVAL_ADDRESS(0,&fuel_level_e2ram_cell_ffff867c);
  DAT_ffffd078 = rx8_lookup_2d_raw_u16(uVar3,&tbl_table_2d_368_check_datatype_0006b4b0);
  if (DAT_ffffd1c5 == '\x01') {
    puVar2 = (undefined1 *)ref_updateMemoryAtAddress_float_VAL_ADDR(uVar4,&DAT_ffff8684);
    return puVar2;
  }
  if (((evap_test_running_ffffd040 != '\x01') || (DAT_ffffd078 < snapshot_DAT_ffffcfaa)) &&
     ((DAT_ffffcf85 < 0x28 || ((snapshot_DAT_ffffcfaa <= DAT_ffffcfa8 || (DAT_ffffcff8 != '\0')))))) {
    return &DAT_0007dd8d;
  }
  puVar2 = (undefined1 *)
           ref_updateMemoryAtAddress_float_VAL_ADDR(DAT_ffffcfe0 - DAT_ffffcfe8,&DAT_ffff8684);
  return puVar2;
}


