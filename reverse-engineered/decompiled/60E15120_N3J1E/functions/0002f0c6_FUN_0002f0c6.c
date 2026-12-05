/* [ADDITIONAL SOURCE REVIEW]
 * ac_low_threshold_latch [medium]: Low-threshold latch 0xffffbd6a (pool 0x2f0f4): set to 1 while 0xffffc6ac (pool 0x2f0f2) is <= 1.94 (ROM 0x77508, pool 0x2f114) and cleared to 0 only when it is > 2.085 (1.94 + 0.145 at ROM 0x7750c, pool 0x2f118); between the two thresholds the flag keeps its previous value (fcmp/gt fr5,fr4 at 0x2f0d2, fcmp/gt fr6,fr4 at 0x2f0e2, stores at 0x2f0e0/0x2f0ea). The flag is not set inside 1.94-2.085. 0xffffc6ac is also read as 'load' by the fan high-speed decision 0x2f65c; the physical signal behind it is not fully verified.
 * RAM 0xffffbd6a ac_low_threshold_latch (uint8): Set by 0x2f0c6 (pool 0x2f0f4): 1 while 0xffffc6ac <= 1.94 (ROM 0x77508), 0 once it rises above 2.085 (ROM 0x7750c), previous value in between (hysteresis band - the flag is not set inside the band, so it is not a window). Also read by the fan high-speed decision 0x2f65c; physical signal behind 0xffffc6ac not fully verified.
 */
/* ROM address: 0x0002f0c6; body bytes: 42; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002f57e (42 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_ac_low_threshold_latch(void)

{
  if (1.94 < inferred_ram_c6ac_ffffc6ac_ffffc6ac) {
    if (2.085 < inferred_ram_c6ac_ffffc6ac_ffffc6ac) {
      ac_low_threshold_latch_ffffbd6a = 0;
    }
  }
  else {
    ac_low_threshold_latch_ffffbd6a = 1;
  }
  return;
}


