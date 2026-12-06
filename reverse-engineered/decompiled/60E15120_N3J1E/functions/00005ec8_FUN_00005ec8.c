/* [ADDITIONAL SOURCE REVIEW]
 * wdt_iti_fatal_trap_vec_0xe0 [high]: WDT ITI handler: IVT slot 0x7ffd0 (VBR 0x7fc50 set by ldc at 0xd206, pool 0xd2c0=0x7fc50; offset 0x380 = vec 224 = WDT ITI per Sh7055h.pdf table 7.3, IPRL bits 7-4) holds u32 0x3220 (ROM byte-verified); trampoline 0x3220 jsr long 0x3234=0x3238 (interrupt_entry_save_context) then jmp long 0x3230=0x5ec8; 6-byte body calls fatal_interrupt_trap(0xe0) = 0x5348 with param 224 - deliberate halt. WDT ITI priority is 0 (IPRL=0x9909, 0x4dee/0x4d2e) so it never fires while masked; OVF is serviced by polling (0x31c/0x11cc).
 */
/* ROM address: 0x00005ec8; body bytes: 6; decompiled */

void wdt_iti_fatal_trap_vec_0xe0(void)

{
  fatal_interrupt_trap(0xe0);
  return;
}


