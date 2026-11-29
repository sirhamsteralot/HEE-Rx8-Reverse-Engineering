/* [ADDITIONAL SOURCE REVIEW]
 * task11_entry [high]: task[11] entry (task table 0x4990 rec[11] u32 entry @0x4a48 = 0x6584): jsr pool @0x66b8 = 0x117ac slow_task_batch_main, then tail jmp pool @0x66bc = 0x3d58 ref_taskEndRoutine_.
 */
/* ROM address: 0x00006584; body bytes: 14; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00006584 (14 bytes). Names prefixed ref_
   are inherited hypotheses. */

void task11_entry(void)

{
  slow_task_batch_main();
  ref_taskEndRoutine_();
  return;
}


