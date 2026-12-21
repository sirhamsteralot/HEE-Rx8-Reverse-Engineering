/* [ADDITIONAL SOURCE REVIEW]
 * oil_pressure_gauge_can_status_update [high]: Inherited ref_ label ref_setOilPressureGaugeStatus. Reads 0xffffbc14 (pool 0x28c8e) and 0xffffb6c8 (pool 0x28c90): byte at 0xffffbab0 (pool 0x28cac) = 1 if (bc14==0) OR (b6c8==1) else 0 (tst at 0x28c58, cmp/eq 1 at 0x28c64). Packed as byte +4 of the CAN 0x420 frame by ref_can420TXPack 0x28be4 (frame buffer 0xffffbaa4, queue via 0x99b0); refresh batch ref_updateCAN420Data 0x28c1c calls it at 0x28c2e. Emulator: (bc14,b6c8) = (1,1)->1, (0,1)->1, (1,0)->0.
 * RAM 0xffffbc14 candidate_oil_pressure_gauge_flag (uint8): Oil-pressure gauge flag: written by 0x2bb7c (ch2 bit0 via 0x70ac(2), engine_running 0xffffa428 gate, counters 0xffffbc16/0xffffbc18 vs ROM 0x7bc7a=2 / 0x7bc78=625) and forced to 1 by 0x2bb74; read by 0x28c52 and 0x2aa88.
 */
/* ROM address: 0x00028c52; body bytes: 38; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000295fa (38 bytes). Names prefixed ref_
   are inherited hypotheses.
   
   [WIRING REVIEW 2026-09-08]
   Harness context: oil pressure switch is PCM 2E and closes on low pressure (pp18-19); oil level
   switch is separate at PCM 2R. This inherited oil-pressure status name is not proof that the
   underlying input bit has been traced to PCM 2E. */

void oil_pressure_gauge_can_status_update(void)

{
  if ((candidate_oil_pressure_gauge_flag_ffffbc14 == '\0') || (DAT_ffffb6c8 == '\x01')) {
    can420_oil_pressure_status_byte_ffffbab0 = 1;
  }
  else {
    can420_oil_pressure_status_byte_ffffbab0 = 0;
  }
  return;
}


