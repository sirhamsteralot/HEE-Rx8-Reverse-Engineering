/* [ADDITIONAL SOURCE REVIEW]
 * interrupt_priorities_zero_all [high]: Writes IPRA_W..IPRL_W (0xffffed00..0xffffed16, symbols.tsv) all = 0: masks every IRQ/module interrupt. Called from 0x9e68 via pool 0x9f34=0x4cf0 (recovery finalize before halt).
 */
/* ROM address: 0x00004cf0; body bytes: 52; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00004cf0 (52 bytes). Names prefixed ref_
   are inherited hypotheses. */

void interrupt_priorities_zero_all(void)

{
  IPRA_W = 0;
  IPRB_W = 0;
  IPRC_W = 0;
  IPRD_W = 0;
  IPRE_W = 0;
  IPRF_W = 0;
  IPRG_W = 0;
  IPRH_W = 0;
  IPRI_W = 0;
  IPRJ_W = 0;
  IPRK_W = 0;
  IPRL_W = 0;
  return;
}


