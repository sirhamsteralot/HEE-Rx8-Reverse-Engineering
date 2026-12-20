/* [ADDITIONAL SOURCE REVIEW]
 * misfire_threshold_a_calc [high]: DAT_ffffba78 = DAT_ffffba74 (one-tick delay, store at 0x2854c); base = lookup_3d(load 0xffffc0b4, rpm 0xffffb548, tbl 0x6a630 [10x17, x 0.16..1.1, y 780..8500, data 3.75..45.86]) x coolant multiplier lookup_2d(coolant 0xffffa98c, tbl 0x6a5e0 when 0xffffb53a==1 else 0x6a5f4 [9 cells, -40..120 C, raw 128 = x1.0, both constant in this ROM]). When DAT_ffffba60==0 a secondary-air offset is added (fmac at 0x285ce): ba94 = 40.0 (float @ ROM 0x74d38 via pool 0x28638) when 0xffffa6b7 (sec-air phase 1), 40.0 (ROM 0x74d3c via 0x2863c) when 0xffffa6b8 (phase 2), 0.0 (ROM 0x74d40 via 0x28640) when 0xffffa6b9 (driving), else 0.0 -- ba74 = ba94 + ba84*base; when ba60!=0 the offset is dropped (fmul at 0x285ee, mult -> ba88). Flags a6b7/a6b8/a6b9 written by FUN_00012ed0. Pools verified: 0x2861c=0x6a630, 0x2862c=0x6a5e0, 0x28630=0x6a5f4, 0x28610=0xa6b7, 0x28612=0xa6b8, 0x28614=0xa6b9, 0x28638=0x74d38, 0x2863c=0x74d3c, 0x28640=0x74d40. Called from 0x287aa.
 * RAM 0xffffba78 misfire_threshold_a (float): Speed-method per-tick threshold (one-tick delayed ba74): 3D tbl 0x6a630 (load x rpm) x coolant multiplier (tbl 0x6a5e0/0x6a5f4) plus the secondary-air offset ba94 (40.0/40.0/0.0 by flags 0xffffa6b7/a6b8/a6b9, ROM 0x74d38/3c/40) when ba60==0, offset dropped when ba60!=0; computed by 0x2853c (fmac 0x285ce / fmul 0x285ee). Arm comparison ba40 > ba78 in 0x27fb4.
 */
/* ROM address: 0x0002853c; body bytes: 194; decompiled */

uint misfire_threshold_a_calc(void)

{
  uint uVar1;
  float *pfVar2;
  undefined *puVar3;
  float fVar4;
  float extraout_fr0;
  
  misfire_threshold_a_ffffba78 = DAT_ffffba74;
  fVar4 = (float)lookup_3d_descriptor_scaled(engine_load_ffffc0b4,engine_speed_rpm_ffffb548,&DAT_0006a630);
  if (misfire_high_rpm_active_ffffba60 != '\0') {
    if (DAT_ffffb53a == '\x01') {
      puVar3 = &DAT_0006a5e0;
    }
    else {
      puVar3 = &DAT_0006a5f4;
    }
    uVar1 = lookup_2d_descriptor_scaled(inferred_coolant_temperature_ffffa98c,puVar3);
    DAT_ffffba74 = extraout_fr0 * fVar4;
    DAT_ffffba88 = extraout_fr0;
    return uVar1;
  }
  if (DAT_ffffb53a == '\x01') {
    puVar3 = &DAT_0006a5e0;
  }
  else {
    puVar3 = &DAT_0006a5f4;
  }
  DAT_ffffba84 = (float)lookup_2d_descriptor_scaled(puVar3);
  if (DAT_ffffa6b7 == '\x01') {
    pfVar2 = (float *)&DAT_00074d38;
  }
  else {
    if (DAT_ffffa6b8 != '\x01') {
      uVar1 = (uint)DAT_ffffa6b9;
      DAT_ffffba94 = 0.0;
      goto LAB_000285c8;
    }
    pfVar2 = (float *)&DAT_00074d3c;
  }
  uVar1 = 1;
  DAT_ffffba94 = *pfVar2;
LAB_000285c8:
  DAT_ffffba74 = DAT_ffffba94 + DAT_ffffba84 * fVar4;
  return uVar1;
}


