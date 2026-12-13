/* [ADDITIONAL SOURCE REVIEW]
 * saturating_add16 [high]: r0 = min(extu.w(r4)+extu.w(r5), 0xffff) (pool 0x2474 = 0x0000ffff, ROM-verified). Debounce counter step (r5=1) at all expander call sites 0x2bae/0x2bb26/0x2bb44/0x2bbe4/0x2bbf0 (pool 0x2460 in 0x2ba88/0x2bafc/0x2bb7c).
 */
/* [MATH AND UNITS REVIEW]
 * rx8_add_u16_saturate: Inputs are truncated to uint16 before addition; output min(a+b,65535). Saturation, not ordinary wrapping unsigned-short arithmetic.
 */
/* [READABILITY RECONSTRUCTION]
 * Signatures, local names, observed fields and scoped constants refined.
 * See readability/changes.json for evidence and remaining ABI limitations.
 */
/* ROM address: 0x00002460; body bytes: 20; decompiled */

/* Unique exact-byte match to related 60E0FC00 function at 00002460 (20 bytes). Names prefixed ref_
   are inherited hypotheses. */

uint saturating_add16(uint left,uint right)

{
  uint sum;
  
  sum = (left & 0xffff) + (right & 0xffff);
  if (0xfffe < sum) {
    sum = 0xffff;
  }
  return sum;
}


