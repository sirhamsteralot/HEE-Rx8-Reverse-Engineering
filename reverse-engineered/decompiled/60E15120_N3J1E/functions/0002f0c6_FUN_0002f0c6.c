/* [ADDITIONAL SOURCE REVIEW]
 * ac_pressure_window [medium]: Pressure-window flag 0xffffbd6a (pool 0x2f0f4) = 1 when 1.94 < 0xffffc6ac (pool 0x2f0f2) <= 2.085 (1.94 at ROM 0x77508 pool 0x2f114, plus 0.145 at ROM 0x7750c pool 0x2f118; fcmp at 0x2f0d2/0x2f0e2). 0xffffc6ac is also read as 'load' by the fan high-speed decision 0x2f65c; the exact physical signal behind the window is not fully verified.
 * RAM 0xffffbd6a ac_pressure_window (uint8): Set by 0x2f0c6 (pool 0x2f0f4) = 1 when 0xffffc6ac is inside 1.94-2.085 (ROM 0x77508/0x7750c). Also read by the fan high-speed decision 0x2f65c; physical signal behind 0xffffc6ac not fully verified.
 */
/* ROM address: 0x0002f0c6; body bytes: 42; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002f57e (42 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_ac_pressure_window(void)

{
  if (1.94 < inferred_ram_c6ac_ffffc6ac_ffffc6ac) {
    if (2.085 < inferred_ram_c6ac_ffffc6ac_ffffc6ac) {
      ac_pressure_window_ffffbd6a = 0;
    }
  }
  else {
    ac_pressure_window_ffffbd6a = 1;
  }
  return;
}


