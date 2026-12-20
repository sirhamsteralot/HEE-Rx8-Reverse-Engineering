/* [ADDITIONAL SOURCE REVIEW]
 * sector_parity_latch [high]: DAT_ffffb660 = DAT_ffffa3b0 = crank sector slot index 0..5 latched in the CMI10B sector path (0xcf96 writes 0xffffa3b0); &1 selects the rotor bank everywhere in the monitor. Called from 0x287aa.
 * RAM 0xffffb660 sector_parity_bank (uint16): DAT_ffffb660 = DAT_ffffa3b0 = crank sector slot 0..5; &1 selects the rotor bank in the learned table (0x271b0/0x276ec/0x28198) and the event/counter indexing (0x27fb4/0x28022/0x26a42/0x447e2/0x4489c): bank 0 reads value_pos 0xffff8108, bank 1 reads value_neg 0xffff8328.
 */
/* ROM address: 0x00026982; body bytes: 12; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 000272a6 (12 bytes). Names prefixed ref_
   are inherited hypotheses. */

void sector_parity_latch(void)

{
  sector_parity_bank_ffffb660 = (ushort)crank_sector_slot_ffffa3b0;
  return;
}


