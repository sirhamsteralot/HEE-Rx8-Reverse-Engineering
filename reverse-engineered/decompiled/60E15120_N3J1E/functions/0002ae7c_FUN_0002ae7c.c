/* [ADDITIONAL SOURCE REVIEW]
 * oil_light_gauge_drive_calc [medium]: Reads debounced oil-light flag 0xffffbc0c (pool 0x2aeba) plus engine_running 0xffffa428 / key-on 0xffffaa68 / vss 0xffffbbb4, float-compares against ROM floats 0x75790/0x75794 -> writes drive value 0xffffbb9f (pool 0x2aed8). Called from FUN_0002a374 <- monitor_service_batch 0x11880 (task[12] chain).
 * RAM 0xffffbc0c candidate_oil_pressure_low_debounced (uint8): Debounced oil-pressure-switch flag written by 0x2bafc (pools 0x2bb28-0x2bb48): ch1 bit7 (0x70ac(1), pool 0x2bb68) active low, 16-call debounce vs ROM 0x775b8 = 0x10, counters 0xffffbc0e/0xffffbc10. Read by 0x2ae7c. Emulator-verified (bit7 clear x20 -> 1).
 */
/* ROM address: 0x0002ae7c; body bytes: 298; decompiled */

uint candidate_oil_light_gauge_drive_calc(void)

{
  char cVar1;
  uint uVar2;
  
  cVar1 = engine_running_ffffa428;
  if (vehicle_speed_ffffbbb4 <= 3.0) {
    if (vehicle_speed_ffffbbb4 <= 1.0) {
      DAT_ffffbb9f = '\0';
    }
  }
  else {
    DAT_ffffbb9f = '\x01';
  }
  uVar2 = (uint)engine_running_flag_ffffaa68;
  if (candidate_oil_pressure_low_debounced_ffffbc0c == '\x01') {
    if (DAT_ffffc61e == '\0') {
      if ((uVar2 == 1) &&
         (((DAT_ffffbb9f == '\0' && (0x1e < DAT_ffffbb92)) ||
          ((DAT_ffffbb9f == '\x01' && (0x3a8 < DAT_ffffbb92)))))) {
        DAT_ffffbb71 = '\x01';
      }
    }
    else if (0x57d < DAT_ffffbb92) {
      DAT_ffffbb71 = '\x01';
    }
  }
  else {
    DAT_ffffbb71 = '\0';
  }
  if ((uVar2 == 1) &&
     (((engine_running_ffffa428 == '\0' && (DAT_ffffbb94 < 0x1f)) || (DAT_ffffbb71 == '\x01')))) {
    DAT_ffffbb67 = 1;
  }
  else {
    DAT_ffffbb67 = 0;
  }
  if (candidate_oil_pressure_low_debounced_ffffbc0c == '\x01') {
    DAT_ffffbb92 = saturating_add16((int)(short)DAT_ffffbb92,1);
  }
  else {
    DAT_ffffbb92 = 0;
  }
  if ((uVar2 == 1) && (cVar1 == '\0')) {
    uVar2 = saturating_add16((int)(short)DAT_ffffbb94,1);
    DAT_ffffbb94 = (ushort)uVar2;
  }
  else {
    DAT_ffffbb94 = 0;
  }
  return uVar2;
}


