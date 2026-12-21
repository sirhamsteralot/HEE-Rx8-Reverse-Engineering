/* [ADDITIONAL SOURCE REVIEW]
 * oil_pressure_gauge_debounce_update [high]: Inherited ref_ label ref_writeOilPressureGauge__. Calls 0x70ac(2) directly (pool 0x2bc08, r4=2 at 0x2bb8c), tst 0x01 at 0x2bb90 (ch2 bit0). Gate: engine_running 0xffffa428 (pool 0x2bc06 = 0xa428 sign-extends) == 0 -> 0xffffbc14 forced 1 (delay slot 0x2bbae); else counters 0xffffbc16/0xffffbc18 vs ROM 0x7bc7a = 2 / 0x7bc78 = 0x0271 (625) drive 0xffffbc14. Emulator: engine off -> bc14=1; engine on, bit0 set -> 0xffffbc16 counts, bc14=0 (dyn_gauge_engine_running.txt, dyn_gauge_matrix.txt). Open: the r4==1 branches at 0x2bbb2/0x2bbd8 are unreachable (0x70ac leaves r4=0xff) - latent path, not fixed.
 * RAM 0xffffbc16 candidate_oil_gauge_counter_a (uint16): Gauge counter (pool 0x2bc10 = 0xffffbc16 in 0x2bb7c), compared vs ROM 0x7bc7a = 2 at 0x2bbce.
 * RAM 0xffffbc18 candidate_oil_gauge_counter_b (uint16): Gauge counter (pool 0x2bc0c = 0xffffbc18 in 0x2bb7c), compared vs ROM 0x7bc78 = 0x0271 (625) at 0x2bbbe.
 */
/* ROM address: 0x0002bb7c; body bytes: 136; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002c2d0 (136 bytes). Names prefixed ref_
   are inherited hypotheses. */

void oil_pressure_gauge_debounce_update(void)

{
  bool bVar1;
  uint uVar2;
  
  uVar2 = sci0_gpio_expander_read(2);
  bVar1 = (uVar2 & 1) != 0;
  if (engine_running_ffffa428 == '\0') {
    candidate_oil_pressure_gauge_flag_ffffbc14 = 1;
  }
  else if (bVar1) {
    if (1 < candidate_oil_gauge_counter_a_ffffbc16) {
      candidate_oil_pressure_gauge_flag_ffffbc14 = 0;
    }
  }
  else if (0x270 < candidate_oil_gauge_counter_b_ffffbc18) {
    candidate_oil_pressure_gauge_flag_ffffbc14 = 1;
  }
  if (bVar1) {
    candidate_oil_gauge_counter_a_ffffbc16 = saturating_add16((int)(short)candidate_oil_gauge_counter_a_ffffbc16,1);
    candidate_oil_gauge_counter_b_ffffbc18 = 0;
  }
  else {
    candidate_oil_gauge_counter_b_ffffbc18 = saturating_add16((int)(short)candidate_oil_gauge_counter_b_ffffbc18,1);
    candidate_oil_gauge_counter_a_ffffbc16 = 0;
  }
  return;
}


