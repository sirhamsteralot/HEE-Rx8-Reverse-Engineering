/* [ADDITIONAL SOURCE REVIEW]
 * fuel_cut_phase_dispatch [high]: 80 B. Raises the interrupt mask (pool 0x20ff8 = 0x3920); only for phase param in {0,6,12,18} (tests at 0x20e00-0x20e1a) calls fuel_cut_arbitration 0xedc4 via POOL WORD 0x20ffc = 0x0000edc4 (ROM w32-verified) with r4=param, then 0x4737a (pool 0x21000), 0x2ca10 (pool 0x21004), 0xf4d8 (pool 0x21008); restores SR via 0x3934. Sole caller 0x11b7e at 0x11b8e (ref_task1_ 0x65f6 chain). This pool word is the limiter-patcher repoint site.
 */
/* ROM address: 0x00020df0; body bytes: 80; decompiled */

void fuel_cut_phase_dispatch(uint param_1)

{
  undefined4 uVar1;
  uint uVar2;
  
  uVar1 = sh_raise_interrupt_mask_return_previous(0x10);
  uVar2 = param_1 & 0xff;
  if ((((uVar2 == 0) || (uVar2 == 0xc)) || (uVar2 == 6)) || (uVar2 == 0x12)) {
    fuel_cut_arbitration(param_1);
    ref_fuelCutSomethingSomething(param_1);
  }
  FUN_0002ca10(param_1);
  injection_event_scheduler(param_1);
  ref_setSR(uVar1);
  return;
}


