/* ROM address: 0x00004d2e; body bytes: 188; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00004d2e (188 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ref_setRegisters(void)

{
  candidate_gpio_port_control_setup();
  ATUII_TSR0_W = 0;
  ATUII_TSR1A_W = 0;
  ATUII_TSR1B_W = 0;
  ATUII_TSR2A_W = 0;
  ATUII_TSR2B_W = 0;
  ATUII_TSR3_W = 0;
  ATUII_TSR6_W = 0;
  ATUII_TSR7_W = 0;
  ATUII_TSR8_W = 0;
  ATUII_TSR9_W = 0;
  ATUII_TSR10_W = 0;
  ATUII_TSR11_W = 0;
  HCAN0_IRR_W = 0x100;
  HCAN1_IRR_W = 0x100;
  ISR_W = 0;
  CMCSR0_W = 0;
  CMCSR1_W = 0x40;
  IPRA_W = 0;
  IPRB_W = 0x9000;
  IPRC_W = 0xb;
  IPRD_W = 0x9099;
  IPRE_W = 0x990;
  IPRF_W = 0x9090;
  IPRG_W = 0x9099;
  IPRH_W = 0x9999;
  IPRI_W = 0x99b0;
  IPRJ_W = 0x999;
  IPRK_W = 0x9999;
  IPRL_W = 0x9909;
  ICR_W = 0xff;
  return;
}


