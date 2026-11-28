/* [ADDITIONAL SOURCE REVIEW]
 * purge_pwm_duty_write [high]: Writes the software-PWM duty: u16[0xffff9f3c] = sat_mul_shift16(int(clamp(0xffffb2f0,0,100)/100*65536.0) (f32 @pool 0x25194, 100.0 @0x2518c), u16[0xffff9f38]) into the ch4 channel struct at 0xffff9f38 (period u16 @0xffff9f38, init 0x61a8 = 25000 by 0x2508c); called from ref_evapRelated 0x21b8a.
 * RAM 0xffff9f3c pwm_ch4_duty (u16): Purge PWM duty: written by 0x25120 = sat_mul_shift16(clamp(0xffffb2f0,0,100)/100*65536.0, period 0xffff9f38); drives GR4B -> TIO4B/PA9 (terminal 2P purge solenoid).
 */
/* ROM address: 0x00025120; body bytes: 68; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000259a8 (68 bytes). Names prefixed ref_
   are inherited hypotheses. */

void purge_pwm_duty_write(void)

{
  float fVar1;
  float fVar2;
  
  fVar2 = 100.0;
  fVar1 = rx8_clamp_float(inferred_ram_b2f0_ffffb2f0_ffffb2f0,0.0,100.0);
  pwm_ch4_duty_ffff9f3c = rx8_mul_s32_shift16_saturate((int)((fVar1 / fVar2) * 65536.0),pwm_ch4_period_ffff9f38);
  return;
}


