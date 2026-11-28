/* [ADDITIONAL SOURCE REVIEW]
 * atu_ch4_pwm_isr [high]: ATU-II ch4 software-PWM ISR (IVT 0x204): services struct 0xffff9f38 (period/counter/duty/phase), writes compare GR4B 0xfffff4c4 (pool @0x57fc), reads TCNT4 0xfffff4c0, pokes TIOR4A 0xfffff4cb (0x5718-0x5744). Output TIO4B = PA9 (pkg pin 136); harness terminal 2P (purge solenoid) is the documented connection, chip-pin hop board-level.
 * RAM 0xffff9f38 pwm_ch4_period (u16): ATU-II ch4 software-PWM channel struct: period u16 @0xffff9f38 (init 0x61a8 = 25000 by boot 0x2508c), duty u16 @+4 = 0xffff9f3c, serviced by ISR 0x567a writing GR4B 0xfffff4c4.
 */
/* ROM address: 0x0000567a; body bytes: 234; decompiled */

void atu_ch4_pwm_isr(void)

{
  short sVar1;
  short sVar2;
  byte bVar3;
  ushort uVar4;
  ushort uVar5;
  undefined4 local_10 [2];
  
  ATUII_TSR3_W = 0x7fbf;
  if (DAT_ffff9f41 == '\x01') {
    if (pwm_ch4_duty_ffff9f3c < 0x7e) {
      DAT_ffff9f3a = 0;
      DAT_ffff9f3e = pwm_ch4_period_ffff9f38;
    }
    else if ((ushort)(pwm_ch4_period_ffff9f38 - pwm_ch4_duty_ffff9f3c) < 0x7e) {
      DAT_ffff9f3a = pwm_ch4_period_ffff9f38;
      DAT_ffff9f3e = 0;
    }
    else {
      DAT_ffff9f3a = pwm_ch4_duty_ffff9f3c;
      DAT_ffff9f3e = pwm_ch4_period_ffff9f38 - pwm_ch4_duty_ffff9f3c;
    }
  }
  sVar2 = ATUII_GR4B_W;
  if (DAT_ffff9f40 == '\x01') {
    DAT_ffff9f42 = 1;
    uVar5 = DAT_ffff9f3a;
    if (DAT_ffff9f3e != 0) {
      bVar3 = ATUII_TIOR4A_B;
      ATUII_TIOR4A_B = bVar3 & 0x8f | 0x20;
      DAT_ffff9f40 = '\0';
      DAT_ffff9f41 = '\0';
    }
  }
  else {
    DAT_ffff9f42 = 0;
    uVar5 = DAT_ffff9f3e;
    if (DAT_ffff9f3a != 0) {
      bVar3 = ATUII_TIOR4A_B;
      ATUII_TIOR4A_B = bVar3 & 0x8f | 0x10;
      DAT_ffff9f40 = '\x01';
      if (DAT_ffff9f41 == '\x01') {
        uVar5 = 0;
      }
    }
    DAT_ffff9f41 = '\x01';
  }
  ref_setSR_PARAM(local_10,0xe0);
  sVar1 = ATUII_TCNT4_W;
  uVar4 = (sVar1 - sVar2) + 1;
  if (uVar5 < uVar4) {
    uVar5 = uVar4;
  }
  ATUII_GR4B_W = uVar5 + sVar2;
  FUN_00002064(local_10[0]);
  return;
}


