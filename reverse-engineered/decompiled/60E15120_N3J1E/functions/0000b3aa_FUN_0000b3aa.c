/* [ADDITIONAL SOURCE REVIEW]
 * plate_tp_range_check_and_scaling [high]: Throttle-plate ADC front end for TP1/TP2 (entered at 0xb398, an 18-byte head that latches 0xffffa222/0xffffa224): checks ADDR18/ADDR19 (0xffff9f08 / 0xffff9f0a) against the two-entry windows based at 0x6f3dc/0x6f3e0, counts out-of-band samples in 0xffffa226/0xffffa227, and produces the scaled volts 0xffffa218 (TP1 = 0.0 + raw * 25.0 * 5/65536, constants 0x6f3ec = 0.0 / 0x6f3e4 = 25.0) and 0xffffa21c (TP2 = -31.25 + raw * 31.25 * 5/65536, 0x6f3f0 = -31.25 / 0x6f3e8 = 31.25) with range faults 0xffffa220/0xffffa221.
 */
/* ROM address: 0x0000b3aa; body bytes: 268; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0000b3aa (268 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined1 * plate_tp_range_check_and_scaling(void)

{
  ushort uVar1;
  undefined1 *puVar2;
  byte bVar3;
  undefined1 *puVar4;
  undefined1 *puVar5;
  undefined1 *puVar6;
  char *pcVar7;
  uint uVar8;
  int iVar9;
  ushort local_20 [2];
  
  puVar4 = &DAT_ffffa220;
  puVar5 = (undefined1 *)0x0;
  local_20[0] = adc_an18_plate_tp1_raw_ffff9f08;
  bVar3 = 0;
  local_20[1] = adc_an19_plate_tp2_raw_ffff9f0a;
  puVar6 = puVar4;
  do {
    uVar8 = (uint)bVar3;
    iVar9 = uVar8 * 2;
    uVar1 = local_20[uVar8];
    pcVar7 = &DAT_ffffa226 + bVar3;
    if ((uVar1 < *(ushort *)(&DAT_0006f3dc + iVar9)) &&
       (*(ushort *)(&DAT_0006f3e0 + iVar9) <= uVar1)) {
      *pcVar7 = '\0';
      (&DAT_ffffa222)[uVar8] = local_20[uVar8];
    }
    else {
      if (*pcVar7 != -1) {
        *pcVar7 = *pcVar7 + '\x01';
      }
      if (2 < (byte)(&DAT_ffffa226)[bVar3]) {
        (&DAT_ffffa222)[uVar8] = local_20[uVar8];
      }
    }
    (&plate_tp1_volts_ffffa218)[bVar3] =
         (float)(&DAT_0006f3ec)[bVar3] +
         (float)(ushort)(&DAT_ffffa222)[uVar8] * (float)(&DAT_0006f3e4)[bVar3] * 7.6293945e-05;
    if (*(ushort *)(&DAT_0006c172 + iVar9) < local_20[uVar8]) {
      (&DAT_ffffa220)[bVar3] = 1;
      puVar2 = &DAT_ffffa220;
    }
    else {
      puVar2 = puVar5;
      if (*(ushort *)((int)local_20 + (int)puVar5) < *(ushort *)((int)&DAT_0006c176 + (int)puVar5))
      {
        *puVar6 = 2;
      }
      else {
        *puVar4 = 0;
      }
    }
    bVar3 = bVar3 + 1;
    puVar4 = puVar4 + 1;
    puVar6 = puVar6 + 1;
    puVar5 = puVar5 + 2;
  } while (bVar3 < 2);
  return puVar2;
}


