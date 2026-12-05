/* [ADDITIONAL SOURCE REVIEW]
 * ac_overheat_toggle [high]: Overheat flag 0xffffbd93 (pool 0x2f0f8): 1 when inferred_coolant_temperature 0xffffa98c (pool 0x2f0f0) >= 110.0 (ROM 0x77500, pool 0x2f0fc), hysteresis 107.5 = 110 - 2.5 (ROM 0x77504, pool 0x2f100). While bd93==1 and old bd93 set, counter 0xffffbd8a (pool 0x2f104) counts down from 0x138 (ROM 0x774be, pool 0x2f10c) and then toggles 0xffffbd76 (pool 0x2f108); bd76==1 is required by the ac_clutch_on gate 0x2e9a4.
 */
/* ROM address: 0x0002f04c; body bytes: 122; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 0002f504 (122 bytes). Names prefixed ref_
   are inherited hypotheses. */

void ac_overheat_toggle(void)

{
  char cVar1;
  
  cVar1 = DAT_ffffbd93;
  if (inferred_coolant_temperature_ffffa98c < 110.0) {
    if (inferred_coolant_temperature_ffffa98c < 107.5) {
      DAT_ffffbd93 = '\0';
    }
  }
  else {
    DAT_ffffbd93 = '\x01';
  }
  if (DAT_ffffbd8a == 0) {
    if ((DAT_ffffbd93 == '\x01') && (DAT_ffffbd8a = 0x138, cVar1 != '\0')) {
      if (ac_overheat_toggle_ffffbd76 == '\x01') {
        ac_overheat_toggle_ffffbd76 = '\0';
      }
      else {
        ac_overheat_toggle_ffffbd76 = '\x01';
      }
    }
    else {
      ac_overheat_toggle_ffffbd76 = '\x01';
    }
  }
  if (DAT_ffffbd8a != 0) {
    DAT_ffffbd8a = DAT_ffffbd8a + -1;
  }
  return;
}


