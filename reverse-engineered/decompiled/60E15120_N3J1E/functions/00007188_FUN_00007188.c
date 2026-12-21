/* [CROSS-ECU / RX8DEFS REVIEW]
 * sci0_configure_sync_and_exchange_command [register_dataflow_verified]: Sets SCI_SMR0=0x80, BRR0=4, adjusts SCR0 and pin configuration, exchanges combined RAM command bytes via 0x71ea, restores SR through tail jump. Calls 0x3920 with 0xb0, so transfer can run with mask raised to interrupt level 11. Endpoint purpose is not confirmed.
 */
/* [ADDITIONAL SOURCE REVIEW]
 * sci0_configure_sync_and_exchange_command [high]: Same SCI0 setup as 0x70ac (pool 0x724c = 0x00b0 mask level; pool 0x724e = SCR0 0xf002, pool 0x7250 = 0x0080 MP bit, pool 0x7252 = SMR0 0xf000, pool 0x7254 = SDCR0 0xf006 = 0xf0, pool 0x7256 = BRR0 0xf001 = 4; PH select pools 0x7258 = 0x4000, 0x726c = 0x8000, PHDR pool 0x725a = 0xf72c, helper pool 0x7268 = 0x4bbc; config bytes pools 0x7270 = 0xffff9f35, 0x7274 = 0xffff9f34; IRQ pools 0x7264 = 0x3920, 0x7278 = 0x3934, delay pool 0x727c = 0x4c14; each ROM-verified), then 0x4bbc(PHDR 0xf72c, 0x4000, 1) and 0x4bbc(PHDR, 0x8000, 1) -> PH14=PH15=1 (pools 0x7256/0x7258/0x7262), r4 = byte@0xffff9f35 | byte@0xffff9f34, SCR0 |= 0x30, bsr 0x71ea -> sends that config byte. Callers 0xc7c6 (ref_setupCoilOutputs, 0xffff9f34 & 0xbf) and 0xca82 (update_serial_command_bits_3_to_5_and_send, &0xc7 | 0x20). Emulator: with 0xffff9f34=0x12, 0xffff9f35=0x40 the expander hook observed TDR0=0x52, PHDR=0xc180 (reviews/input_expander/dyn_expander_full.txt).
 * RAM 0xffff9f34 candidate_expander_command_byte_a (uint8): Expander config/command bits maintained by 0xc7c6 (ref_setupCoilOutputs, &0xbf) and 0xca82 (update_serial_command_bits_3_to_5_and_send, &0xc7|0x20); OR'd with 0xffff9f35 and sent by 0x7188 with PH14=PH15=1. Emulator: 0x12|0x40 -> TDR0=0x52.
 * RAM 0xffff9f35 candidate_expander_command_byte_b (uint8): Second half of the 0x7188 config byte (OR'd with 0xffff9f34).
 */
/* ROM address: 0x00007188; body bytes: 98; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00007188 (98 bytes). Names prefixed ref_
   are inherited hypotheses. */

void sci0_configure_sync_and_exchange_command(void)

{
  byte bVar1;
  undefined4 uVar2;
  
  uVar2 = sh_raise_interrupt_mask_return_previous(0xb0);
  bVar1 = SCI_SCR0_B;
  SCI_SCR0_B = bVar1 & 0xb;
  SCI_SMR0_B = 0x80;
  bVar1 = SCI_SCR0_B;
  SCI_SCR0_B = bVar1 & 0xfc;
  SCI_SDCR0_B = 0xf0;
  SCI_BRR0_B = 4;
  gpio_bit_set_clear_16(0xfffff72c,0x4000,1);
  gpio_bit_set_clear_16(0xfffff72c,0x8000,1);
  bVar1 = SCI_SCR0_B;
  SCI_SCR0_B = bVar1 & 0xb | 0x30;
  sci0_exchange_byte_wait_rdrf((int)(char)(candidate_expander_command_byte_a_ffff9f34 | candidate_expander_command_byte_b_ffff9f35));
  ref_setSR(uVar2);
  return;
}


