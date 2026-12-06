/* [ADDITIONAL SOURCE REVIEW]
 * gpio_port_control_setup [medium]: Port control registers for the running config: PACRH=0x5445, PACRL=0x5401, PBCRH=0x1450 (PB15 GPIO output), PBCRL=0x4000 (PB7 = TO7D PWM output per the fueling injector-pin review), PCCR=5, PDCRH=PDCRL=0 (PD11 GPIO), PFCRH=0x8000, PJCRH=0x1000. Called from ref_setRegisters 0x4d2e (main init, callgraph 0x4d2e->0x51c8).
 */
/* ROM address: 0x000051c8; body bytes: 98; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000051c8 (98 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_gpio_port_control_setup(void)

{
  PACRH_W = 0x5445;
  PACRL_W = 0x5401;
  PBCRH_W = 0x1450;
  PBCRL_W = 0x4000;
  PCCR_W = 5;
  PDCRH_W = 0;
  PDCRL_W = 0;
  PECR_W = 0;
  PFCRH_W = 0x8000;
  PFCRL_W = 0;
  PGCR_W = 0;
  PHCR_W = 0;
  PJCRH_W = 0x1000;
  PJCRL_W = 0;
  PKCRH_W = 0x4155;
  PKCRL_W = 0x5555;
  PLCRH_W = 500;
  PLCRL_W = 0x101;
  return;
}


