/* [ADDITIONAL SOURCE REVIEW]
 * fatal_trap_vec_0xd6 [high]: CORRECTED (was wdt_iti_fatal_trap): its IVT slot 0x7ffa8 = VBR 0x7fc50 + 0x358 = vec 214, which Sh7055h.pdf table 7.3 lists as SCI3 TXI3, not WDT ITI. Slot -> u32 0x30b8 -> trampoline 0x30b8 (jsr long 0x30cc=0x3238, jmp long 0x30c8=0x5e0c) -> this 6-byte body calls fatal_interrupt_trap(0xd6) = 0x5348, param 0xd6 = 214. The WDT ITI is vec 224 (offset 0x380, slot 0x7ffd0 -> 0x3220 -> 0x5ec8 wdt_iti_fatal_trap_vec_0xe0). Both slots are deliberate fatal traps; only the vector attribution changes.
 */
/* ROM address: 0x00005e0c; body bytes: 6; decompiled */

void fatal_trap_vec_0xd6(void)

{
  fatal_interrupt_trap(0xd6);
  return;
}


