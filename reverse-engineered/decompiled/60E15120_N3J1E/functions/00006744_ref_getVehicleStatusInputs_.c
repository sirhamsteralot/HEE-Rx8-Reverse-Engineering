/* [ADDITIONAL SOURCE REVIEW]
 * vehicle_inputs_poll_pfdr_phdr [high]: was ref_getVehicleStatusInputs_. DAT_ffff9ec8 = PFDR_W (0xfffff74e), DAT_ffff9eca = PHDR_W, plus 3 GPIO inputs. Emulator: PFDR bit0 scripted high via GPIO inputs; read observed during the CAN-RX tick.
 * RAM 0xffff9ec8 vehicle_inputs_pfdr_latch (uint8): mov.l pool 0x6854 in 0x6744 vehicle_inputs_poll_pfdr_phdr and 0x6796, pool 0x11e98 in 0x11d88; = PFDR_W 0xfffff74e sampled in 0x6744; bit0 gates the UDS entry 0x680a0 tail-call from 0x11d88.
 * RAM 0xffff9eca vehicle_inputs_phdr_latch (uint8): mov.l pool 0x685c in 0x6744 and 0x6796; = PHDR_W sampled in 0x6744 vehicle_inputs_poll_pfdr_phdr.
 * RAM 0xffff9ecc vehicle_inputs_expander_ch0_latch (uint8): Written by 0x6744 (pool 0x6868) from 0x70ac(0) and sticky-updated by 0x6796; raw copy 0xffff9edc (pool 0x6864). No consumer outside the pollers in this ROM (pool scan, reviews/input_expander/REVIEW_NOTES.md ?3).
 * RAM 0xffff9ecd vehicle_inputs_expander_ch1_latch (uint8): Written by 0x6744 (pool 0x6870) from 0x70ac(1); raw copy 0xffff9edd (pool 0x686c). Consumers: 0x2f868 bit2 -> 0xffffbdb8 (active low A/C), 0x24b64 bit0, 0x1722e bit1, 0x312f8 bit3, 0x32094 bit6 (pools 0x2f88c, 0x24c4a, 0x31334, 0x320b4).
 * RAM 0xffff9ece vehicle_inputs_expander_ch2_latch (uint8): Written by 0x6744 (pool 0x6878) from 0x70ac(2); raw copy 0xffff9ede (pool 0x6874). Consumer: 0x3d7be bit2 -> 0xffffc637 (direct).
 * RAM 0xffff9ed4 candidate_vehicle_inputs_scratch_dword_a (uint32): Zeroed as a dword by 0x6744 (pool 0x687c); read in the 0x6796 tail (0x6824). Purpose unknown - candidate.
 * RAM 0xffff9ed0 candidate_vehicle_inputs_scratch_dword_b (uint32): Zeroed as a dword by 0x6744 (pool 0x6880); read in the 0x6796 tail (0x6828). Purpose unknown - candidate.
 */
/* ROM address: 0x00006744; body bytes: 82; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006744 (82 bytes). Names prefixed ref_
   are inherited hypotheses. */

void vehicle_inputs_poll_pfdr_phdr(void)

{
  vehicle_inputs_pfdr_latch_ffff9ec8 = PFDR_W;
  vehicle_inputs_phdr_latch_ffff9eca = PHDR_W;
  vehicle_inputs_pfdr_prev_ffff9ed8 = vehicle_inputs_pfdr_latch_ffff9ec8;
  vehicle_inputs_phdr_prev_ffff9eda = vehicle_inputs_phdr_latch_ffff9eca;
  vehicle_inputs_expander_ch0_latch_ffff9ecc = sci0_gpio_expander_read(0);
  vehicle_inputs_expander_ch0_prev_ffff9edc = vehicle_inputs_expander_ch0_latch_ffff9ecc;
  vehicle_inputs_expander_ch1_latch_ffff9ecd = sci0_gpio_expander_read(1);
  vehicle_inputs_expander_ch1_prev_ffff9edd = vehicle_inputs_expander_ch1_latch_ffff9ecd;
  vehicle_inputs_expander_ch2_prev_ffff9ede = sci0_gpio_expander_read(2);
  vehicle_inputs_expander_ch2_latch_ffff9ece = vehicle_inputs_expander_ch2_prev_ffff9ede;
  candidate_vehicle_inputs_scratch_dword_a_ffff9ed4 = 0;
  candidate_vehicle_inputs_scratch_dword_b_ffff9ed0 = 0;
  return;
}


