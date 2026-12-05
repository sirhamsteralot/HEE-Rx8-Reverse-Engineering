/* [ADDITIONAL SOURCE REVIEW]
 * fuel_consumed_accumulate [medium]: Was inherited misnomer ref_setFuelingRequestPointer: if 0xffffc5ac == 1 (pool 0x3b828) && 0xffffb0ca == 0 (pool 0x3b834) && 0xffffa914 == 0 (pool 0x3b836): 0xffff86ec (pool 0x3b82e) = read(0x3dc22, pool 0x3b850) + 0xffffbeb0 fuel_volume_final (pool 0x3b838), stored via 0x3dcd0 (pool 0x3b84c). Called from 0x38dca <- 0x11ba4 <- ref_engineControlTASK 0x661e.
 * RAM 0xffff86ec fuel_consumed_accumulator (float32): E2RAM cell accumulating fuel_volume_final 0xffffbeb0 (0x3b7e8, when in-range 0xffffc5ac and !0xffffb0ca && !0xffffa914): when it reaches 100000.0 (f32 ROM[0x7ab8c]) the P0461 plausibility check 0x3bbc4 fires and the cell is reset to 0 (jsr 0x3dcd0 pool 0x3bcf0).
 */
/* ROM address: 0x0003b7e8; body bytes: 64; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0003bc1c (64 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined1 * candidate_fuel_consumed_accumulate(void)

{
  undefined1 *puVar1;
  float fVar2;
  
  puVar1 = (undefined1 *)(uint)fuel_level_in_range_ffffc5ac;
  if (((puVar1 == (undefined1 *)0x1) && (DAT_ffffb0ca == '\0')) &&
     (puVar1 = &DAT_ffffa914, DAT_ffffa914 == '\0')) {
    fVar2 = (float)ref_readValue_float_DEFAULTVAL_ADDRESS(0,&fuel_consumed_accumulator_ffff86ec);
    puVar1 = (undefined1 *)
             ref_updateMemoryAtAddress_float_VAL_ADDR(fVar2 + fuel_volume_final_ffffbeb0,&fuel_consumed_accumulator_ffff86ec);
    return puVar1;
  }
  return puVar1;
}


