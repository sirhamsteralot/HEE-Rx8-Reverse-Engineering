# REVIEW_NOTES — SCI0 external input expander (60E15120_N3J1E)

All addresses are ROM (flash) addresses unless prefixed 0xffff (RAM / I/O).
Pool operands are printed as absolute pool addresses, matching
`reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm`;
pool values re-read from the raw ROM in `rawbin_reverify_log.txt`.
Note: `mov.w @(disp,pc)` **sign-extends** the loaded u16 (emulator learnings),
so pool u16 0xa428 / 0xbc14 / 0xf72c load as 0xffffa428 / 0xffffbc14 /
0xfffff72c — i.e. RAM/IO addresses, not ROM.

## 1. Transport

### 0x70ac `sci0_gpio_expander_read` (inherited label `ref_getFromGPIO_`, misnomer)

Disassembly: `disasm_transport_0x70ac.txt` lines 1-90.

- 0x70b8: pool 0x717c = 0x00003920, r4 = pool 0x715e = 0x00b0 → `jsr 0x3920`:
  raise interrupt mask to ≥0xb0, return old SR (masked 0xf0) saved at r15+4.
- 0x70c6-0x70e4: SCI0 setup — r13 = pool 0x7160 = 0xf002 (SCR0);
  SCR0 &= 0x0b; SMR0 (pool 0x7164 = 0xf000) = pool 0x7162 = 0x0080 (MP bit);
  SCR0 &= 0xfc (internal clock); SDCR0 (pool 0x7166 = 0xf006) = 0x80+0x70 =
  0xf0; BRR0 (pool 0x7168 = 0xf001) = 4.
- 0x70e6-0x70ec: r10 = pool 0x716a = 0x4000, r11 = pool 0x7180 = 0x8000,
  r12 = pool 0x7170 = 0x4bbc, r14 = pool 0x716c = 0xf72c (PHDR).
- Channel select via 0x4bbc(PHDR, mask, bit) (0x4bbc: `r3 = *r4; r6==0 ?
  r3 &= ~r5 : r3 |= r5; *r4 = r3`):
  - arg 0: 0x4bbc(PHDR, 0x4000, 0) then 0x4bbc(PHDR, 0x8000, 0) → PH14=0, PH15=0
  - arg 1: 0x4bbc(PHDR, 0x4000, 1) then 0x4bbc(PHDR, 0x8000, 0) → PH14=1, PH15=0
  - arg 2: 0x4bbc(PHDR, 0x4000, 0) then 0x4bbc(PHDR, 0x8000, 1) → PH14=0, PH15=1
- 0x7130-0x713a: SCR0 = (SCR0 & 0x0b) | 0x30 (TE|RE on); r4 = pool 0x716e =
  0x00ff; `bsr 0x71ea` → **transmits 0xff**, returns received byte in r0.
- 0x713e: `jsr 0x3934` (pool 0x7184) with r4 = saved SR → restore mask; r0 =
  received byte (stored at r15 at 0x713c).

Dynamic (emulator, scripted expander): `0x70ac(0) -> r0=0xa0, PHDR=0x0180`;
`0x70ac(1) -> r0=0x85, PHDR=0x4180`; `0x70ac(2) -> r0=0x3c, PHDR=0x8180`
(`dyn_expander_full.txt` §1) — the low byte 0x0180 is unrelated pre-existing
PHDR content; bits 14/15 exactly as tabulated. **0x4000 = PH14, 0x8000 =
PH15.** The item text's "PH13/PH14" (0x2000/0x4000) is incorrect; the ignition
report's PH14/PH15 is correct.

PHDR 0xfffff72c pool references (u16 0xf72c scan): 0x5170 (FUN_00005062),
0x684c (0x6744, 0x6796), 0x716c (0x70ac), 0x725a (0x7188 x2), 0xab06
(apv_drive_status_sample), 0xb634, 0xb8aa, 0xbb28 x2, 0xbc96 x2 (FUN_0000b99c),
0xbd7e x2, 0x3a64a, 0x3a776, 0x3aa20, 0x3ac24, 0x3ad2a, 0x3d8cc, 0x4c338.
Only 0x70ac/0x7188 drive masks 0x4000/0x8000 (verified: their 0x4bbc calls are
the only sites combining PHDR with those masks).

### 0x7188 `sci0_configure_sync_and_exchange_command`

Same SCI0 setup (0x718c-0x71b6). 0x71b8-0x71ca: 0x4bbc(PHDR, 0x4000, 1) and
0x4bbc(PHDR, 0x8000, 1) → **PH14=PH15=1**. 0x71cc-0x71d4: r4 =
`byte@0xffff9f35 | byte@0xffff9f34`. 0x71d6-0x71dc: SCR0 |= 0x30, `bsr 0x71ea`
→ sends that byte. Callers: 0xc7c6 in `ref_setupCoilOutputs` (0xc7c4 loads
0xffff9f34, does `&0xbf` at 0xc7c8 before the call) and 0xca82 in
`update_serial_command_bits_3_to_5_and_send` (`&0xc7 | r5` at 0xca82-0xca84,
r5 = 0x20) — so 0xffff9f34/0xffff9f35 are the expander config/command bits
maintained elsewhere and re-sent on change. Dyn: with 0xffff9f34=0x12,
0xffff9f35=0x40 the expander hook observed `TDR0=0x52, PHDR=0xc180`
(`dyn_expander_full.txt` §9).

### 0x71ea `sci0_exchange_byte_wait_rdrf`

- 0x71f0-0x71f4: r14 = 0x4c14 (NOP-sled delay 0x4c14-0x4c3c), `jsr` with
  delay `mov.b r4,@r15` (byte to send).
- 0x71f6-0x7200: 0x4bbc(0xf764, 1, 0) — clears bit0 of 0xfffff764 (candidate_
  expander CS/latch strobe; pool 0x725c = 0xf764), then delay jsr 0x4c14.
- 0x7204-0x720c: SSR0 (0xf004) = (SSR0 & 0x87) | 0x80.
- 0x720e-0x7212: TDR0 (0xf003) = byte.
- 0x7214-0x721a: SSR0 = (SSR0 & 0x7f) | 0x78 (write-0-to-clear flag dance).
- 0x721c-0x7226: wait loop `tst 0x40` on SSR0 → TEND (bit6).
- 0x7228-0x722c: r1 = RDR0 (0xf005) → @r15 (response byte).
- 0x722e-0x7236: SSR0 = (SSR0 & 0xbf) | 0xb8; jsr 0x4c14 (delay: store).
- 0x7238-0x7240: 0x4bbc(0xf764, 1, 1) — set bit0 of 0xfffff764 (latch).
- returns r0 = @r15 (0x7242).

SCI0 register block (SH7055): SMR0 0xfffff000, BRR0 0xfffff001, SCR0
0xfffff002, TDR0 0xfffff003, SSR0 0xfffff004, RDR0 0xfffff005, SDCR0
0xfffff006. Emulator maps 0xfffff000-0xfffff02f as a plain `sci` RegisterFile
(profile `utilities/scripts/emu/profiles/60E15120_N3J1E.json`) — no expander
model; the dynamic runs hook TDR0 writes to load RDR0 (see §6).

### 0x3920 / 0x3934 (interrupt mask)

0x3920(r4): r0 = SR & 0xf0; if r4 > r0 (unsigned) `ldc r4,sr`; return r0.
0x3934(r4): if r4 != 0, check OS context (0xffff7638+0x18 → task ctx, byte +1)
and possibly switch task (jmp 0x3db0), else `ldc r4,sr`; return. So callers
bracket the expander exchange with mask 0xb0 (0x70ac/0x7188) or 0x10
(0x19ae8, 0x2a374 batches).

### 0x2460

`extu.w r4; extu.w r5; r4 += r5; if r4 >= 0xffff r4 = 0xffff; return r4` —
saturating increment used as debounce counter step (r5=1 at all expander
call sites: 0x2bae/0x2bb26/0x2bb44/0x2bbe4/0x2bbf0 pool 0x2460 with r5=1).

## 2. Pollers

### 0x6744 `vehicle_inputs_poll_pfdr_phdr`

- 0x6748-0x6752: PFDR_W (pool 0x684a = 0xf74e) → word store to 0xffff9ed8
  (pool 0x6850) and 0xffff9ec8 (pool 0x6854).
- 0x6754-0x675e: PHDR_W (pool 0x684c = 0xf72c) → 0xffff9eda (0x6858) and
  0xffff9eca (0x685c).
- 0x6760-0x6786: 0x70ac(0) → byte to 0xffff9edc (0x6864) + 0xffff9ecc (0x6868);
  0x70ac(1) → 0xffff9edd (0x686c) + 0xffff9ecd (0x6870); 0x70ac(2) →
  0xffff9ede (0x6874) + 0xffff9ece (0x6878). (Note 0x677e re-zeroes r4 before
  the third store pair — dwords next are 0.)
- 0x6788-0x678e: dword 0 → 0xffff9ed4 (0x687c) and 0xffff9ed0 (0x6880).

Dyn §2: with scripted ch bytes 0xA0/0x85/0x3C, after one call:
`edc=a0 edd=85 ede=3c`, `ecc=a0 ecd=85 ece=3c`, `9ed4=0 9ed0=0`, PFDR raw/lat
0x2209 (GPIO inputs), PHDR raw/lat 0x8180. ✓

### 0x6796 `vehicle_inputs_sticky_update`

For each of {PFDR: raw 0xffff9ed8 / latch 0xffff9ec8}, {PHDR: 0xffff9eda /
0xffff9eca}, {ch0: 0xffff9edc/0xffff9ecc}, {ch1: 0xffff9edd/0xffff9ecd},
{ch2: 0xffff9ede/0xffff9ece} — ch0..2 re-read via 0x70ac(0/1/2) — the same
word/byte formula:

```
a = raw_prev        (old @raw)
b = new             (fresh port read / fresh 0x70ac result)
c = latch           (@latch)
latch' = (c & (a | b)) | (a & b)
raw  := b
```

i.e. the latch changes only when the two consecutive samples agree
(a==b → latch'=a; a!=b → latch'=c). 2-of-2 consensus debounce.
Dyn §3 verified exactly: (raw=00,latch=FF,new=A0)→A0; (A0,A0,00)→holds A0;
(00,A0,00)→00.

Callers: 0x6744 ← jsr at 0x610c in task[17] `ref_getSensorStuff__` 0x60c8
(task record at ROM 0x4aa0: u32s 0x04000400, 0xffff7490, 0x000060c8,
0x01000000). 0x6796 ← jsr at 0x6490 in task[8] `task8_entry` 0x648e (record at
ROM 0x4a10: 0x04000200, 0xffff7448, 0x0000648e, 0x02000000); task[8] then calls
0x759e which arms the CMI10B crank tick (0x7778/0x7b58) per
`os_scheduling_deep_dive_report.md` — so both pollers are paced by the
crank-angle tick / scheduler credits, not a fixed wall-clock rate.

## 3. Consumers of the latch/raw bytes

Method: scan ROM for every 2-byte-aligned u16/u32 equal to each target address
(and 0xffff0000|low16 form), map pool offset → instruction via the `@(0x…,pc)`
operands, resolve enclosing function via `function_index.tsv`. Results:

- 0xffff9ecc (ch0 latch): only 0x6768/0x67d4 (poller/sticky). **No consumers.**
- 0xffff9edc/edd/ede (raw ch0/1/2): only 0x6766/0x6772/0x6780 and 0x67d8/0x67f4/0x6810.
- 0xffff9ecd (ch1 latch): pollers + **0x17262, 0x24b68, 0x2f86a, 0x312fa, 0x32096**.
- 0xffff9ece (ch2 latch): pollers + **0x3d7c0**.
- 0xffff9ec8 (PFDR latch): 0x11d8c, 0x1a5dc, 0x1ad9a, 0x1adc6, 0x4e7dc, 0x562be,
  0x60388 (out of expander scope).
- 0xffff9eca/9eda/9ed8: pollers only.
- 0xffff9ed4/0xffff9ed0 (dwords): pollers only (written 0; also read at
  0x6824/0x6828 in 0x6796 tail).

Consumer details (disasm in `disasm_consumers.txt`, dyn in `dyn_*.txt`):

| site | func | reads | test | writes | semantics (dyn-verified polarity) |
|---|---|---|---|---|---|
| 0x2bb12 | 0x2bafc `ref_writeOilPressureLight__` | 0x70ac(1) direct (pool 0x2bb68) | `tst 0x80` bit7 | rise cnt 0xffffbc0e / fall cnt 0xffffbc10 (saturating +1 via 0x2460), threshold word ROM **0x775b8 = 0x0010 (16)**; flag **0xffffbc0c** | bit7 **clear** → cnt bc0e, ≥16 → bc0c=1; bit7 set → cnt bc10, ≥16 → bc0c=0. Dyn: bit7=0 → bc0c=1 after 20 calls; bit7=0x80 → bc0c=0. Active-low = oil pressure switch low. NOTE: this is ch1 (r4=1), **not** ch0/0xffff9ecc as the item text guessed. |
| 0x2ba9e | 0x2ba88 `FUN_0002ba88` | 0x70ac(1) direct | `tst 0x20` bit5 | cnts 0xffffbc06/0xffffbc08, threshold ROM **0x775b4 = 16**, flag **0xffffbc04** | bit5 set → bc04=1 after ≥16 (dyn) — active-high |
| 0x2bb90 | 0x2bb7c `ref_writeOilPressureGauge__` | 0x70ac(2) direct | `tst 0x01` bit0 | **0xffffbc14**; cnts 0xffffbc18/0xffffbc16; thresholds ROM **0x7bc78 = 0x0271 (625)** and **0x7bc7a = 0x0002 (2)**; gate byte RAM 0xffffa428 (engine_running flag, pool 0x2bc06 = 0xa428 sign-extends) | engine off (0xffffa428==0) → bc14 forced 1 (delay slot 0x2bbae); engine on → debounce with the two counters. Dyn §5/dyn_gauge_engine_running.txt. Open question below on the r4==1 branches. |
| 0x2bb74 | `FUN_0002bb74` | — | — | sets 0xffffbc14 := 1, returns (called at 0x196e4 in FUN_00019640 batch) | dyn: bc14=1 |
| 0x28c52 | `ref_setOilPressureGaugeStatus` | 0xffffbc14 (pool 0x28c8e = 0xbc14), 0xffffb6c8 (pool 0x28c90) | `tst` + `cmp/eq 1` | byte at **0xffffbab0** (pool 0x28cac): 1 if bc14==0 OR b6c8==1, else 0 | packed as byte +4 of CAN 0x420 frame (0x28be4 `ref_can420TXPack` stores it at 0xffffbaa4+4) and queued via 0x99b0; refresh batch `ref_updateCAN420Data` 0x28c1c calls it at 0x28c2e. Dyn: (1,1)→1, (0,1)→1, (1,0)→0 |
| 0x2f870 | 0x2f868 `get_ac_switch_status` | latch 0xffff9ecd (pool 0x2f88c) | `tst 0x4` bit2, `movt` idiom | **0xffffbdb8** (pool 0x2f888) | = NOT bit2 (active-low A/C request). Dyn: bit2=1→bdb8=0; bit2=0→bdb8=1. Consistent with the already-documented A/C consumer. |
| 0x24b6e | 0x24b64 `FUN_00024b64` (+0x24b8c) | latch 0xffff9ecd | `tst 0x1` bit0 | 0xffffb53b (pool 0x24c4a) | = NOT bit0. Dyn: bit0=1→b53b=0 |
| 0x17268 | 0x1722e `FUN_0001722e` | latch 0xffff9ecd | `tst 0x2` bit1 | staged into serial/diag block (ROM 0xa8e8-0xa8f5, 0xa914; RAM 0xffffa906/0xffffa8fa) | static only |
| 0x31300 | 0x312f8 `FUN_000312f8` (+0x31318) | latch 0xffff9ecd | `tst 0x8` bit3 | 0xffffbf3d (pool 0x31334) | = NOT bit3. Dyn: bit3=1→bf3d=0 |
| 0x3209c | 0x32094 `FUN_00032094` | latch 0xffff9ecd | `tst 0x40` bit6 | 0xffffbf9c (pool 0x320b4) | = NOT bit6. Dyn: bit6=1→bf9c=0 |
| 0x3d7c6 | 0x3d7be `FUN_0003d7be` | latch 0xffff9ece | `tst 0x4` bit2 | 0xffffc637 (pool 0x3d8b8) | = bit2 **direct** (not inverted). Dyn: bit2=1→c637=1; bit2=0→c637=0. Called from evap_pressure_frontend_batch 0x38e1c |
| 0x2ae94 | 0x2ae7c `FUN_0002ae7c` | 0xffffbc0c (pool 0x2aeba) | byte | float compares vs ROM floats 0x75790/0x75794/0xbbb4 → **0xffffbb9f** | oil-light/gauge drive value; batch FUN_0002a374 ← monitor_service_batch 0x11880 |
| 0x2aab4 | 0x2aa88 `FUN_0002aa88` | 0xffffbc04 (0x2aaf2), 0xffffbc14 (0x2adde) | bytes | 0xffffbb9a/0xffffbb9b/0xffffbb88 + ROM 0x75768/0x7578c/0x75784/0x7577c | gauge drive; same batch |

Consumer batches: FUN_00019640 (called from 0x1102a) and FUN_00019ae8 (called
from slow_task_batch_main 0x117ac) call 0x32094, 0x24b64, 0x24b8c, 0x2ba88,
0x2bafc, 0x2bb7c, 0x3daf4, 0x2f868 (0x19708), 0x312f8 …; pedal_tp_sensor_batch
0x199d4 calls get_ac_switch_status + 0x312f8.

## 4. PH-bit discrepancy resolution

- Writes to PHDR 0xfffff72c with masks 0x4000/0x8000 exist **only** inside
  0x70ac (0x70f8-0x712e) and 0x7188 (0x71be-0x71ca), both via 0x4bbc.
- 0x4000 = bit 14 = **PH14**, 0x8000 = bit 15 = **PH15** (pin numbering cross-
  check: intake_solenoids review maps PH12=0x1000→pin79, PH13=0x2000→pin80,
  hence PH14→81, PH15→82).
- Dynamic: PHDR after 0x70ac(0/1/2) = 0x0180/0x4180/0x8180 → bits 14/15 as
  tabulated.
- **Conclusion: the expander channel is selected by PH14/PH15 (0x4000/0x8000),
  matching the ignition report; the PH13/PH14 claim is wrong.** Package-pin ↔
  connector-terminal mapping is board routing (discrepancy D2) and is not
  asserted here.

## 5. Terminal 2E

`docs/architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md` row **2E**:
"Oil pressure switch | Oil pressure switch | LG". So the harness-side oil
pressure switch is terminal 2E (LG wire); firmware-side it arrives via the
expander as ch1 bit7 (0x2bafc). The cluster warning lamp is driven over CAN
(0x420 frame, byte at 0xffffbab0 via 0x28c52/0x28be4), not by a PCM lamp pin.
Only the terminal number is cited from the pinout doc (D2 rule).

## 6. Dynamic validation (emulator)

Setup (scripts run from repo root; outputs in `dyn_*.txt`):

```
import emu, harness  # sys.path.insert(0,'utilities/scripts/emu')
prof, bus, cpu = emu.build('utilities/scripts/emu/profiles/60E15120_N3J1E.json')
emu.run(prof, bus, cpu, 300000)          # boots to idle loop 0x3dac
sci  = next(p for _,_,p in bus.peripherals if type(p).__name__=='SCI')   # base 0xfffff000
# scripted expander: on TDR0 (off 3) write, load RDR0 (off 5) from the
# channel selected by PHDR bits 14/15 (gpio.regs[0x2c:0x2e]), set SSR0 bit6
harness.call(bus, cpu, 0x70ac, r_args=(ch,))   # etc.
```

Results (`dyn_expander_full.txt`, `dyn_gauge_matrix.txt`,
`dyn_gauge_engine_running.txt`):

1. 0x70ac(0/1/2) returns the scripted byte and leaves PHDR = 0x0180/0x4180/0x8180
   (PH14/PH15 select) — transport + channel select confirmed.
2. 0x6744 latches scripted ch bytes into 0xffff9edc/edd/ede **and**
   0xffff9ecc/cd/ce; PFDR/PHDR into 9ed8/9eda + 9ec8/9eca; dwords 9ed4/9ed0 = 0.
3. 0x6796 sticky formula reproduced exactly (see §2; pass1/2/3 in §3 of the
   log).
4. 0x2bafc: ch1 bit7 clear ×20 → 0xffffbc0c=1 (rise cnt 0xffffbc0e=20);
   bit7 set ×20 → 0xffffbc0c=0 (fall cnt 0xffffbc10=20). Threshold ROM
   0x775b8=16.
5. 0x2ba88: ch1 bit5 set ×20 → 0xffffbc04=1 (cnt 0xffffbc06=20; threshold ROM
   0x775b4=16); clear → flag 0.
6. 0x2bb7c: engine_running(0xffffa428)=0 → 0xffffbc14 forced 1; engine_running
   =1: bit0=1 → cnt 0xffffbc16 counts, bc14=0; bit0=0 → cnt 0xffffbc18 counts.
   0x2bb74 sets 0xffffbc14=1.
7. 0x28c52: (bc14,b6c8) = (1,1)→0xffffbab0 byte=1; (0,1)→1; (1,0)→0.
8. Latch consumers: 0x2f868 bit2 → 0xffffbdb8 = NOT bit; 0x24b64 bit0 →
   0xffffb53b = NOT bit; 0x312f8 bit3 → 0xffffbf3d = NOT bit; 0x32094 bit6 →
   0xffffbf9c = NOT bit; 0x3d7be bit2 → 0xffffc637 = bit (direct).
9. 0x7188: sends 0xffff9f34|0xffff9f35 (observed TDR0=0x52 for 0x12|0x40) with
   PHDR=0xc180 (PH14=PH15=1).

Note: the stock `sci` peripheral is a bare RegisterFile stub
(`peripherals.py` class SCI) — the expander behavior was modeled by the hook
above; SSR0 bit6 is also written by the firmware itself (0x7218 `or 0x78`),
so the TEND wait exits without extra help.

## 7. Cross-ROM check

`cross_rom_check.txt`: all 10 stock ROMs in
`submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/` contain byte-identical
bodies of 0x70ac, 0x6744, 0x7188, 0x71ea — at the same addresses in
60E0E500, 60E0E700_N3YLEE, 60E0FB00, 60E0FC00, 60E15120_N3J1E, and relocated
+0x24 (0x70d0 / 0x6768 / 0x71ac / 0x720e) in 60E1B900, 60E1C500_N3J6EB,
60E1D400, 60E32000_N3M5E, 60E32000_N3N5EB (pool words verified identical too).

## 8. Proposed labels (label ladder — none upgraded beyond evidence)

Functions (existing accepted names kept; new ones proposed):

- 0x70ac `sci0_gpio_expander_read` (already accepted; inherited `ref_getFromGPIO_` stays as alias hypothesis) — high confidence
- 0x7188 `sci0_configure_sync_and_exchange_command` (existing) — high
- 0x71ea `sci0_exchange_byte_wait_rdrf` (existing) — high
- 0x6744 `vehicle_inputs_poll_pfdr_phdr`, 0x6796 `vehicle_inputs_sticky_update` (existing) — high
- 0x4bbc → propose `candidate_gpio_bit_set_clear_16` (RMW bit helper) — high (behavior proven, name candidate)
- 0x2460 → propose `candidate_saturating_add16` — high
- 0x3920/0x3934 → propose `candidate_irq_mask_raise` / `candidate_irq_mask_restore` — medium
- 0x2bafc `ref_writeOilPressureLight__` (existing ref_; behavior now proven: ch1 bit7 debounce → 0xffffbc0c) — keep ref_ name, high confidence in behavior
- 0x2bb7c `ref_writeOilPressureGauge__` (existing) — high
- 0x2bb74 → propose `candidate_set_oil_gauge_flag_0xffffbc14` — medium
- 0x28c52 `ref_setOilPressureGaugeStatus` (existing) — high
- 0x2f868 `get_ac_switch_status` (existing) — high

RAM:

- 0xffff9ec8 `vehicle_inputs_pfdr_latch_ffff9ec8`, 0xffff9ed8 `..._prev_...` ,
  0xffff9eca/0xffff9eda PHDR latch/prev (existing labels) — high
- 0xffff9ecc/0xffff9ecd/0xffff9ece → propose `vehicle_inputs_expander_ch0/1/2_latch_…` — high (proven by 0x6744/0x6796 writes + consumers)
- 0xffff9edc/0xffff9edd/0xffff9ede → `..._ch0/1/2_prev_…` — high
- 0xffff9ed4/0xffff9ed0 → `candidate_vehicle_inputs_scratch_dword_…` — low (written 0 by 0x6744, read in 0x6796 tail; meaning unknown)
- 0xffffbc0c → `candidate_oil_pressure_low_debounced_ffffbc0c` (ch1 bit7, active-low, 16-tick debounce) — high
- 0xffffbc0e/0xffffbc10 → rise/fall counters for 0xffffbc0c — high
- 0xffffbc14 → `candidate_oil_pressure_gauge_flag_ffffbc14` (ch2 bit0, engine-running gated) — high
- 0xffffbc18/0xffffbc16 → its counters — medium
- 0xffffbc04/0xffffbc06/0xffffbc08 → ch1 bit5 debounced flag + counters — medium (bit5 meaning unknown)
- 0xffffbab0 `DAT_ffffbab0` (existing) → CAN 0x420 byte — high
- 0xffffbdb8, 0xffffb53b, 0xffffbf3d, 0xffffbf9c, 0xffffc637 → existing `inferred_ram_…` / diag labels kept; meaning = inverted/direct expander ch1/ch2 bits as tabulated — medium-high
- 0xffff9f34/0xffff9f35 → expander config command bytes (OR'd and sent by 0x7188) — medium
- 0xfffff764 bit0 → `candidate_expander_cs_latch_strobe` — candidate only

Lookup/cal:
- ROM 0x775b8 = 0x0010 (oil-light debounce threshold, calls), 0x775b4 = 0x0010
  (ch1 bit5 debounce), 0x7bc78 = 0x0271 (625), 0x7bc7a = 0x0002 (gauge
  counters) → propose `CAL_…` entries only after XML annotation cross-check —
  left as raw addresses here.

## 9. Corrections to existing docs

1. "PH13/PH14 select the expander" (item text) → **PH14/PH15 (0x4000/0x8000)**;
   the ignition report (`ignition_power_state_report.md` §5, line ~203) is
   already correct.
2. "ref_writeOilPressureLight__ tests 0x80 on ch1 = 0xffff9ecc" (item text) →
   it calls **0x70ac(1)** directly (pool 0x2bb68 = 0x70ac, r4=1 at 0x2bb0e) and
   tests bit 0x80 of the **fresh ch1 byte**, not the latched 0xffff9ecc (which
   has no consumers at all). The latch 0xffff9ecc is written but never read
   outside the pollers.
3. A/C switch: 0x2f868 reads latch 0xffff9ecd bit **2** (mask 0x4) and stores the
   **inverted** bit to 0xffffbdb8 (active-low) — the "bit 2" claim is
   consistent; polarity was undocumented and is now pinned.

## 10. Open questions

1. **0x2bb7c r4==1 branches**: after `jsr 0x70ac` (0x2bb8a), r4 is left =
   0xff by 0x70ac (pool 0x716e), so the `cmp/eq #1,r4` tests at 0x2bbb2/0x2bbd8
   always fail and the 0x2bbb8 path (counter 0xffffbc18 vs threshold
   ROM 0x7bc78=625, store r13=1 at 0x2bbc6) appears unreachable; observed
   behavior (dyn) is: engine off → 0xffffbc14=1; engine on → 0xffffbc16
   counts when ch2 bit0 set, 0xffffbc18 when clear, 0xffffbc14 := r11 (=0)
   while 0xffffbc16 < 2. Either the ROM relies on r4 being preserved (it is
   not) or these are latent/dead paths — flag for the label pass, do not
   "fix".
2. Meaning of individual expander bits beyond ch1 bit7 (oil pressure switch,
   terminal 2E), ch1 bit5, ch2 bit0 (gauge), ch1 bit2 (A/C switch): ch1 bits
   0/1/3/6 and ch2 bit2 map to 0xffffb53b / diag-block / 0xffffbf3d / 0xffffbf9c
   / 0xffffc637 but their vehicle-side signals are not identified (would need
   the expander chip's input wiring — board routing, D2).
3. ch0 (0x70ac(0) → 0xffff9ecc) has no firmware consumer in this ROM —
   possibly read only via 0x7188 config responses or reserved.
4. 0xffff9ed4/0xffff9ed0 dwords are zeroed by 0x6744 and read by 0x6796's tail
   — purpose unknown.
5. The expander's own part number / protocol doc is not in the repo; the
   0xff-command + per-channel response model is inferred from 0x70ac/0x71ea and
   the PH14/PH15 select lines.
6. Exact poll rate: task[17]/task[8] run per scheduler credit on the
   crank-angle tick (os_scheduling_deep_dive_report.md §4); a per-rev or
   per-sector count for 0x6744 specifically was not derived here.
