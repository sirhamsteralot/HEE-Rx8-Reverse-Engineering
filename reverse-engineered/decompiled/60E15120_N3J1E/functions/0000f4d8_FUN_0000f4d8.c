/* [ADDITIONAL SOURCE REVIEW]
 * injection_event_scheduler [high]: 718 B. At 0xf658 calls 0xff04 and caches a430 into 0xffffa56e; on change calls 0xfb8c (0xf670) to rebuild per-event cut state; per-event cut byte at 0xffffa4b4 + i*0x58 + 1 = (u16[PTR_DAT_0004e27c + 2*event[0xc]] & a56e) != 0 (0xf6b8 region); pulse computation/scheduling (fn-ptr table PTR_FUN_0004e2a8) runs only when the cut byte == 0. Called every phase from 0x20df0 (pool 0x21008).
 * RAM 0xffffa56e fuel_cut_bitmask_mirror (uint16): Cached copy of a430 written at 0xf658 in 0xf4d8; change triggers the 0xfb8c cut-state rebuild.
 */
/* ROM address: 0x0000f4d8; body bytes: 718; decompiled */

uint injection_event_scheduler(byte param_1)

{
  short sVar2;
  char cVar3;
  byte bVar4;
  uint uVar1;
  char *pcVar5;
  char *pcVar6;
  byte *pbVar7;
  uint uVar8;
  int iVar9;
  char *pcVar10;
  int iVar11;
  int iVar12;
  
  uVar8 = (uint)param_1;
  iVar9 = uVar8 - DAT_ffffa570;
  if (iVar9 < 0) {
    iVar9 = iVar9 + 0x18;
  }
  if (0xb < uVar8) {
    uVar8 = uVar8 - 0xc;
  }
  pcVar10 = &DAT_ffffa4b4;
  iVar12 = uVar8 * 0x1e0000;
  DAT_ffffa570 = param_1;
  if (DAT_ffffa571 == '\x01') {
    DAT_ffffa571 = '\0';
    DAT_ffffa56d = 0;
    fuel_cut_bitmask_mirror_ffffa56e = 0;
    DAT_ffffa564 = 0;
    DAT_ffffa568 = 0;
    for (pcVar6 = pcVar10; pcVar5 = pcVar10, pcVar6 < &DAT_ffffa564; pcVar6 = pcVar6 + 0x58) {
      *pcVar6 = '\0';
      pcVar6[1] = '\0';
      pcVar6[6] = '\0';
      pcVar6[7] = '\0';
      pcVar6[4] = '\0';
      pcVar6[5] = '\0';
      pcVar6[3] = '\0';
      pcVar6[2] = '\0';
      for (pcVar5 = pcVar6 + 0x10; pcVar5 < pcVar6 + 0x58; pcVar5 = pcVar5 + 0x18) {
        pcVar5[4] = '\0';
        pcVar5[5] = '\0';
        pcVar5[6] = '\0';
        pcVar5[7] = '\0';
        pcVar5[8] = '\0';
        pcVar5[9] = '\0';
        pcVar5[10] = '\0';
        pcVar5[0xb] = '\0';
        pcVar5[0xc] = '\x01';
        pcVar5[0xd] = 'h';
        pcVar5[0xe] = '\0';
        pcVar5[0xf] = '\0';
        pcVar5[0x10] = '\x01';
        pcVar5[0x11] = 'h';
        pcVar5[0x12] = '\0';
        pcVar5[0x13] = '\0';
        pcVar5[0x14] = '\0';
        pcVar5[1] = '\0';
      }
    }
    for (; pcVar5 < &DAT_ffffa564; pcVar5 = pcVar5 + 0x58) {
      iVar9 = FUN_0000fa3a(iVar12,*(undefined4 *)(pcVar5 + 8));
      ref_fuelInjectionRelated(pcVar5);
      iVar11 = 0;
      for (pcVar6 = pcVar5 + 0x10; pcVar6 < pcVar5 + 0x58; pcVar6 = pcVar6 + 0x18) {
        if (iVar11 < *(int *)(pcVar6 + 0x10)) {
          iVar11 = *(int *)(pcVar6 + 0x10);
        }
      }
      if (iVar9 < iVar11) {
        pcVar5[4] = '\0';
        pcVar5[5] = '\0';
        pcVar5[3] = '\0';
        cVar3 = '\x02';
      }
      else {
        DAT_ffffa564 = rx8_add_u16_saturate((int)DAT_ffffa564,1);
        sVar2 = FUN_00003fe8();
        *(short *)(pcVar5 + 4) = sVar2 + 1;
        pcVar5[3] = '\x01';
        cVar3 = '\0';
      }
      pcVar5[2] = cVar3;
    }
  }
  else if (iVar9 != 1) {
    FUN_0000f7f8();
  }
  bVar4 = FUN_0000ff0a();
  if (bVar4 != DAT_ffffa56d) {
    FUN_0000fa4e(iVar12,(int)(char)(&DAT_0004e29c)[bVar4]);
    DAT_ffffa56d = bVar4;
  }
  uVar1 = fuel_cut_bitmask_get();
  uVar8 = uVar1;
  if ((uVar1 & 0xffff) != (uint)fuel_cut_bitmask_mirror_ffffa56e) {
    uVar8 = injection_event_cut_update(iVar12,uVar1);
    fuel_cut_bitmask_mirror_ffffa56e = (ushort)uVar1;
  }
  do {
    if ((char *)0xffffa563 < pcVar10) {
      return uVar8;
    }
    iVar9 = FUN_0000fa3a(iVar12,*(undefined4 *)(pcVar10 + 8));
    if (0x167ffff < iVar9) {
      for (pcVar6 = pcVar10 + 0x10; pcVar6 < pcVar10 + 0x58; pcVar6 = pcVar6 + 0x18) {
        pcVar6[1] = '\0';
      }
      pcVar10[2] = '\0';
      pcVar10[7] = '\0';
      *pcVar10 = (&DAT_0004e29c)[DAT_ffffa56d];
      pcVar10[1] = (*(ushort *)((int)&tbl_injector_channel_bitmask_0004e27c + (uint)(byte)pcVar10[0xc] * 2) &
                   fuel_cut_bitmask_mirror_ffffa56e) != 0;
      pcVar10[3] = '\0';
    }
    iVar11 = (int)*pcVar10;
    uVar8 = (uint)pcVar10[2];
    if (uVar8 == 0) {
      cVar3 = '\x01';
      for (pbVar7 = (byte *)(pcVar10 + 0x10); pbVar7 < pcVar10 + 0x58; pbVar7 = pbVar7 + 0x18) {
        if ((&injector_channel_enable_flag_ffffa017)[(uint)*pbVar7 * 0x18] != '\0') {
          cVar3 = '\0';
          break;
        }
      }
      uVar8 = (uint)cVar3;
      if (uVar8 == 1) {
        if (*(int *)(&DAT_0004e2a4 + iVar11 * 0x10) < iVar9) {
          if (iVar9 <= *(int *)(&DAT_0004e2a0 + iVar11 * 0x10)) {
            if (pcVar10[3] == '\0') {
              DAT_ffffa564 = rx8_add_u16_saturate((int)DAT_ffffa564,1);
              *(short *)(pcVar10 + 4) = DAT_ffffa564;
              pcVar10[3] = '\x01';
            }
            uVar8 = (uint)pcVar10[1];
            if (uVar8 == 0) {
              ref_fuelInjectionRelated(pcVar10);
              for (pcVar6 = pcVar10 + 0x10; pcVar6 < pcVar10 + 0x58; pcVar6 = pcVar6 + 0x18) {
                *(undefined4 *)(pcVar6 + 0xc) = *(undefined4 *)(pcVar6 + 0x10);
              }
              FUN_0000ffd6(pcVar10);
              uVar8 = (*(code *)(&PTR_FUN_0004e2a8)[iVar11 * 4])(pcVar10,iVar9);
            }
          }
        }
        else {
          uVar8 = 2;
          pcVar10[2] = '\x02';
        }
      }
    }
    else if (((uVar8 == 1) && (uVar8 = (uint)pcVar10[1], uVar8 == 0)) &&
            (uVar8 = (uint)(byte)pcVar10[6], uVar8 == 1)) {
      FUN_0000ffd6(pcVar10);
      uVar8 = (*(code *)(&PTR_FUN_0004e2a8)[iVar11 * 4])(pcVar10,iVar9);
    }
    pcVar10 = pcVar10 + 0x58;
  } while( true );
}


