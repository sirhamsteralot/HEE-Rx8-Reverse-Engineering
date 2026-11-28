/* [ADDITIONAL SOURCE REVIEW]
 * post_cat_trim_dtc_set [high]: P2096/P2097 setter (ids 0x59/0x5a -> slots 0x53/0x54): jsr 0x5fd38 with mov #0x59,r4 in delay slots 0x4a864/0x4a8b4 and mov #0x5a,r4 in 0x4a8c6/0x4a8dc (r5 = 1 fail / 2 pass); called from 0x390fc section 1 (jsr at 0x391f4).
 */
/* ROM address: 0x0004a84e; body bytes: 92; decompiled */

uint post_cat_trim_dtc_set(void)

{
  uint uVar1;
  
  if (DAT_ffffcd7c == '\x01') {
    dtc_set_fault_x0(0x59,1);
  }
  else if (DAT_ffffcd81 == '\x01') {
    dtc_set_fault_x0(0x59,2);
  }
  if (DAT_ffffcd7e == '\x01') {
    uVar1 = dtc_set_fault_x0(0x5a,1);
  }
  else {
    uVar1 = (uint)DAT_ffffcd80;
    if (uVar1 == 1) {
      uVar1 = dtc_set_fault_x0(0x5a,2);
    }
  }
  return uVar1;
}


