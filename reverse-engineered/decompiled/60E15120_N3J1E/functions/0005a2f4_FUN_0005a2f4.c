/* [ADDITIONAL SOURCE REVIEW]
 * obd_pid2f_fuel_level_byte [high]: Computes OBD PID 0x2F byte 0xffffd287 (mov.w pool 0x5a340 = 0xd287): if 0xffffc000 == 0xff (pool 0x5a342 = 0x00ff, cmp/eq r3,r5 at 0x5a306) and (0xffffc001 >= 0x80 (ROM byte 0x7ab7d via pool 0x5a360, cmp/ge at 0x5a314) or 0xffffc002 >= 0x80 (ROM byte 0x7ab83 via pool 0x5a364, cmp/ge at 0x5a322)) -> 0xff (ROM byte 0x7deea via pool 0x5a368, store at 0x5a32e); else if c000 == 0xff and (c001 < 0x80 or c002 < 0x80) -> 0 (pool 0x5a3aa = 0x00ff path); else d287 = c000 * 0xff >> 8. Called from dtc_fault_service_batch 0x118d0; read by 0x5562c/0x56ad2.
 * RAM 0xffffd287 inferred_ram_d287_ffffd287 (uint8): OBD PID 0x2F (fuel level input) byte: 0x5a2f4 sets d287 = c000*0xff>>8 normally; 0xff when c000 == 0xff and (c001 > 0x7f || c002 > 0x7f) (cmp/ge at 0x5a314/0x5a322 against ROM[0x7ab7d]/[0x7ab83], store of ROM[0x7deea] = 0xff at 0x5a32e); 0 when c000 == 0xff and (c001 < 0x80 || c002 < 0x80). Read by diag_read_d287 0x5562c (Mode 01 PID 0x2F) and diag22_pid002f_ram_d287_raw 0x56ad2 (UDS 22 002F).
 */
/* ROM address: 0x0005a2f4; body bytes: 122; decompiled */

byte obd_pid2f_fuel_level_byte(void)

{
  byte bVar1;
  
  if ((fuel_level_raw_u8_ffffc000 == 0xff) &&
     ((bVar1 = candidate_fuel_sender_a_raw_ffffc001, 0x7f < candidate_fuel_sender_a_raw_ffffc001 || (bVar1 = candidate_fuel_sender_b_raw_ffffc002, 0x7f < candidate_fuel_sender_b_raw_ffffc002)))) {
    inferred_ram_d287_ffffd287_ffffd287 = 0xff;
  }
  else {
    bVar1 = 0xff;
    if ((fuel_level_raw_u8_ffffc000 == 0xff) && ((candidate_fuel_sender_a_raw_ffffc001 < 0x80 || (candidate_fuel_sender_b_raw_ffffc002 < 0x80)))) {
      inferred_ram_d287_ffffd287_ffffd287 = 0;
    }
    else {
      inferred_ram_d287_ffffd287_ffffd287 = (undefined1)((uint)fuel_level_raw_u8_ffffc000 * 0xff >> 8);
    }
  }
  return bVar1;
}


