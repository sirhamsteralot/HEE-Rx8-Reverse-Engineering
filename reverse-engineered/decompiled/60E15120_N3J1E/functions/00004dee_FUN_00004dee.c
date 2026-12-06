/* [ADDITIONAL SOURCE REVIEW]
 * ubc_setup_disable [high]: CORRECTED (was interrupt_priorities_app_default): the 24-byte body writes the user break controller, not the IPRs: long pool 0x4e68=0x7fffffff stored to 0xffffec00 and 0xffffec04 (UBC_UBARH/UBARL and UBC_UBAMRH/UBAMRL, pools 0x4e46=0xec00, 0x4e48=0xec04), word pool 0x4e4a=0xe8 stored to 0xffffec08 (UBC_UBBR), and 0 stored to 0xffffec0a (UBC_UBCR = 0, controller disabled; pools 0x4e4c=0xec08, 0x4e4e=0xec0a). The IPR app defaults incl. IPRL=0x9909 are written inside ref_setRegisters 0x4d2e (pools 0x4e30..0x4e66). Called from 0x4c80 shutdown quiesce.
 */
/* ROM address: 0x00004dee; body bytes: 24; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00004dee (24 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ubc_setup_disable(void)

{
  UBC_UBARH_W = 0x7fffffff;
  UBC_UBAMRH_W = 0x7fffffff;
  UBC_UBBR_W = 0xe8;
  UBC_UBCR_W = 0;
  return;
}


