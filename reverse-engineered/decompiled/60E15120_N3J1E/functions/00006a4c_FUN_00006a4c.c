/* [ADDITIONAL SOURCE REVIEW]
 * adc_scan_state_machine [high]: Per-pass ADC scheduler of task record 7 (entry 0x63f0 reaches it through long pool 0x6518). Each pass: bsr 0x6b94 / 0x6c4c / 0x6cdc harvest the previous pass's bank0/bank1/bank2 groups; bump bytes 0xffff9ee2 / 9ee1 / 9ee0 selected by the 0xffff9f28 value read at entry; 0xffff9f24++ and 0xffff9f25 = 0; group codes for the next pass are pass&0xF == 0 -> 0xffff9f2b = 0xC, 0xffff9f2e = 0xC, 0xffff9f31 = 8, 0xffff9f26++ (0xffff9f25 = 1 and sub-counter reset once the 4th such pass ran), else pass&3 == 0 -> 0xC / 8 / 0, else 4 / 4 / 0; then bsr 0x6d7c (bank0), SR mask 0x90 + 0x6de2 (bank1), tail 0x6ec4 (bank2). State cells come from long pools 0x6aec = 0xffff9f29, 0x6afc = 0xffff9f25, 0x6b00 = 0xffff9f26. Emulator: entry 0xffff9f24 = 0x0f -> codes 0xC/0xC/8 with 0xffff9f28 = 2; 0x10/0x11/0x12 -> 4/4/0; 0x13 -> 0xC/8/0; 0xffff9f26 = 3 on an A pass -> 0xffff9f25 = 1.
 * RAM 0xffff9f24 adc_scan_pass_counter (uint8): Free-running pass counter of the staged scan; only its low bits are used (pass & 0xF selects the 12-channel superframe pass, pass & 3 the 8-channel pass). Never initialised by the firmware.
 * RAM 0xffff9f26 adc_superframe_subcount (uint8): Counts the 12-channel superframe passes; at the fourth one 0x6a4c sets 0xffff9f25 and resets this counter.
 * RAM 0xffff9f28 adc_bank_bump_level (uint8): Bump level of the previous pass (0 = bank0 only, 1 = bank0+bank1, 2 = all three banks, written by 0x6a4c from the pass pattern); 0x6884 resets it to 0xff, which no pass branch matches.
 */
/* ROM address: 0x00006a4c; body bytes: 248; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006a4c (68 bytes). Names prefixed ref_
   are inherited hypotheses. */

undefined4 adc_scan_state_machine(void)

{
  bool bVar1;
  undefined4 uVar2;
  
  adc_bank0_result_harvest();
  adc_bank1_result_harvest();
  adc_read_ect_iat_group();
  if (adc_bank_bump_level_ffff9f28 == '\x02') {
    DAT_ffff9ee2 = DAT_ffff9ee2 + '\x01';
LAB_00006a84:
    DAT_ffff9ee1 = DAT_ffff9ee1 + '\x01';
  }
  else {
    if (adc_bank_bump_level_ffff9f28 == '\x01') goto LAB_00006a84;
    if (adc_bank_bump_level_ffff9f28 != '\0') goto LAB_00006a90;
  }
  DAT_ffff9ee0 = DAT_ffff9ee0 + '\x01';
LAB_00006a90:
  adc_scan_pass_counter_ffff9f24 = adc_scan_pass_counter_ffff9f24 + 1;
  adc_bank1_isr_mode_ffff9f25 = 0;
  if ((adc_scan_pass_counter_ffff9f24 & 0xf) == 0) {
    adc_bank_bump_level_ffff9f28 = 2;
    adc_bank0_group_code_ffff9f2b = '\f';
    adc_bank1_group_code_ffff9f2e = '\f';
    adc_bank2_group_code_ffff9f31 = '\b';
    adc_superframe_subcount_ffff9f26 = adc_superframe_subcount_ffff9f26 + 1;
    if (3 < adc_superframe_subcount_ffff9f26) {
      adc_bank1_isr_mode_ffff9f25 = 1;
      adc_superframe_subcount_ffff9f26 = 0;
    }
  }
  else {
    bVar1 = (adc_scan_pass_counter_ffff9f24 & 3) != 0;
    if (bVar1) {
      adc_bank1_group_code_ffff9f2e = '\x04';
      adc_bank0_group_code_ffff9f2b = '\x04';
    }
    else {
      adc_bank0_group_code_ffff9f2b = '\f';
      adc_bank1_group_code_ffff9f2e = '\b';
    }
    adc_bank_bump_level_ffff9f28 = !bVar1;
    adc_bank2_group_code_ffff9f31 = '\0';
  }
  if (adc_bank0_group_code_ffff9f2b != '\0') {
    adc_bank0_scan_start();
  }
  if (adc_bank1_group_code_ffff9f2e != '\0') {
    uVar2 = sh_raise_interrupt_mask_return_previous(0x90);
    adc_external_trigger_armed_ffff9f27 = 0;
    adc_bank1_scan_start();
    ref_setSR(uVar2);
  }
  if (adc_bank2_group_code_ffff9f31 == '\0') {
    return 0;
  }
  uVar2 = adc_bank2_scan_start();
  return uVar2;
}


