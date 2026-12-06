/* [ADDITIONAL SOURCE REVIEW]
 * gpio_port_direction_setup [medium]: Sets all port I/O-direction registers PAIOR..PLIOR and control regs PACRH..PLCRL: PBIOR_W=0xf484 (bit15 -> PB15 output), PDIOR_W=0x29ff (bit11 -> PD11 output), PBCRH_W=0x1450 (PB15 bits[15:14]=00 -> general-purpose I/O), PBCRL_W=0, PDCRH_W=PDCRL_W=0 (PD11 GPIO), PFCRH_W=0x8000. Caller 0x4c80 shutdown_peripheral_quiesce (callgraph 0x4c80->0x50aa).
 */
/* ROM address: 0x000050aa; body bytes: 164; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000050aa (164 bytes). Names prefixed ref_
   are inherited hypotheses. */

void candidate_gpio_port_direction_setup(void)

{
  PBIR_W = 0;
  PKIR_W = 0x9f3f;
  PLIR_W = 0;
  PAIOR_W = 0x6200;
  PBIOR_W = 0xf484;
  PCIOR_W = 1;
  PDIOR_W = 0x29ff;
  PEIOR_W = 0xff7;
  PFIOR_W = 0x2788;
  PGIOR_W = 5;
  PHIOR_W = 0xc180;
  PJIOR_W = 0x80;
  PKIOR_W = 0x9fff;
  PLIOR_W = 0x720;
  PACRH_W = 0x5000;
  PACRL_W = 0;
  PBCRH_W = 0x1450;
  PBCRL_W = 0;
  PCCR_W = 5;
  PDCRH_W = 0;
  PDCRL_W = 0;
  PECR_W = 0;
  PFCRH_W = 0x8000;
  PFCRL_W = 0;
  PGCR_W = 0;
  PHCR_W = 0;
  PJCRH_W = 0;
  PJCRL_W = 0;
  PKCRH_W = 0;
  PKCRL_W = 0;
  PLCRH_W = 500;
  PLCRL_W = 0;
  return;
}


