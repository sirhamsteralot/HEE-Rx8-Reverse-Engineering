/* [ADDITIONAL SOURCE REVIEW]
 * oil_pressure_light_debounce_update [high]: Inherited ref_ label ref_writeOilPressureLight__. Calls 0x70ac(1) directly (pool 0x2bb68 = 0x70ac, r4=1 at 0x2bb0e), extu.b, tst 0x80 at 0x2bb12 (ch1 bit7 = oil pressure switch, active low, harness terminal 2E). Rise counter 0xffffbc0e / fall counter 0xffffbc10 (saturating +1 via 0x2460) vs threshold word ROM 0x775b8 = 0x0010 = 16 samples; bit7 clear sustained past the threshold sets 0xffffbc0c = 1, bit7 set sustained past it clears 0xffffbc0c (pools 0x2bb5e/0x2bb60/0x2bb64/0x2bb6c/0x2bb70). Emulator: bit7=0 x20 -> 0xffffbc0c=1, bit7=0x80 x20 -> 0 (dyn_expander_full.txt).
 * RAM 0xffffbc0e candidate_oil_light_rise_counter (uint16): Rise counter for 0xffffbc0c (pool 0x2bb60), saturating +1 via 0x2460 at 0x2bb30, compared >= ROM 0x775b8 = 16 at 0x2bb22.
 * RAM 0xffffbc10 candidate_oil_light_fall_counter (uint16): Fall counter for 0xffffbc0c (pool 0x2bb64), saturating +1 via 0x2460 at 0x2bb4c, compared >= 16 at 0x2bb3e.
 */
/* ROM address: 0x0002bafc; body bytes: 98; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002c250 (98 bytes). Names prefixed ref_
   are inherited hypotheses. */

void oil_pressure_light_debounce_update(void)

{
  uint uVar1;
  
  uVar1 = sci0_gpio_expander_read(1);
  if ((uVar1 & 0x80) == 0) {
    if (0xf < candidate_oil_light_rise_counter_ffffbc0e) {
      candidate_oil_pressure_low_debounced_ffffbc0c = 1;
    }
    candidate_oil_light_rise_counter_ffffbc0e = saturating_add16((int)(short)candidate_oil_light_rise_counter_ffffbc0e,1);
    candidate_oil_light_fall_counter_ffffbc10 = 0;
  }
  else {
    if (0xf < candidate_oil_light_fall_counter_ffffbc10) {
      candidate_oil_pressure_low_debounced_ffffbc0c = 0;
    }
    candidate_oil_light_fall_counter_ffffbc10 = saturating_add16((int)(short)candidate_oil_light_fall_counter_ffffbc10,1);
    candidate_oil_light_rise_counter_ffffbc0e = 0;
  }
  return;
}


