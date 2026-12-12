# Limiter CONSUMER side + limp/throttle cap — 60E15120_N3J1E

Scope: fuel-cut consumers (fuel + spark) and the limp/throttle-cap side of the
rev-limiter subsystem. Producer side (0xe910 decision → requests 0xffffa464/a465 →
arbitration 0xedc4) is covered in `README.md` of this folder; this file covers
everything downstream. All addresses are ROM/RAM addresses in 60E15120_N3J1E.
Evidence: `disasm_consumers.txt` (raw disasm), `refs_scan.txt` (complete PC-relative
pool-reference scan for every tracked address), `dyn_e2d4.txt` (emulator calls to
0xe2d4 via `utilities/scripts/emu/harness.py`).

Label ladder: `FUN_xxxxxxxx`/`ref_`/accepted aliases are quoted as-is; new RAM
meanings below are marked `candidate_`/`inferred_` where not already accepted.

## 1. 0xe2d4 fuel_cut_bitmask_build — full body semantics (324 B, 0xe2d4–0xe43e)

Pool words (ROM 0xe3ee–0xe43e, resolved from the stock ROM, read-only):

- bank A (bit0) tests, each `cmp/eq #1` → set bit: 0xffffa444 (0xe3ee), 0xffffa4a4
  (0xe3f0), 0xffffa964 (0xe3f2), 0xffffc99c (0xe3f4), 0xffffcc71 (0xe3f6),
  0xffffbc86 (0xe3f8), 0xffffcc72 (0xe3fa), 0xffffca45 (0xe3fc), 0xffffcdbe
  (0xe3fe), 0xffffcdbf (0xe400), 0xffffcdc0 (0xe402), 0xffffcdc1 (0xe404)
- bank A immo term: 0xffffc1d0 (0xe406) with `tst` + `bf/s` → **c1d0==0 sets bit0**
  (SH-2E TST sets T=1 when AND==0; confirmed dynamically, see §2)
- bank B (bit1): 0xffffa445 (0xe408), 0xffffa4a5 (0xe40a), then shared 0xffffa964,
  0xffffc99c, 0xffffcc71, plus 0xffffbc87 (0xe40c), 0xffffcc73 (0xe40e),
  0xffffca45, 0xffffcdbe, 0xffffcdbf, 0xffffcdc0, 0xffffcdc1 (0xe43a), and c1d0
  (0xe43c, same `tst` semantics) → bit1 via `or #2,r4` at 0xe430/0xe432
- store: `mov.w r4,@r3` at 0xe438, pool 0xe43e = 0xffffa430 → **0xffffa430 = bit0|bit1<<1**

So: `a430 bit0` = bank-A fuel-cut, `bit1` = bank-B fuel-cut. Shared flags
(a964/c99c/cc71/ca45/cdbe/cdbf/cdc0/cdc1) cut BOTH banks; a444/a4a4/bc86/cc72 cut
bank A only; a445/a4a5/bc87/cc73 cut bank B only; **immo unauthorized (c1d0==0)
cuts both banks**. The function ignores its r4 argument (r4 is the accumulator).

### Callers of 0xe2d4 (complete — 5 pc-pool refs, refs_scan.txt):

| call site | enclosing function | context |
|---|---|---|
| 0xee40→jsr | 0xedc4 `fuel_cut_arbitration` | tail call after setting a444/a445 from requests a464/a465 + param band (0/6 vs 12/18) |
| 0x1e058 (r4=1, `jmp`) | 0x1de6c `FUN_0001de6c` | after computing fuel-cut status flags b0c8–b0cf (diag/report); called from 0x2114a |
| 0x2ca84 (r4=1) | 0x2ca10 `FUN_0002ca10` | called from 0x20df0 with phase param |
| 0x34a1a→jsr | 0x34a04 `immo_eeprom_key_read_kick` | mask-0x10 critical section after e2ram key read; called from task 0x114d0 |
| 0x474a0 (r4=1) | 0x4737a `ref_fuelCutSomethingSomething` | called from 0x20df0 with phase param |

0x20df0 (phase scheduler, called from 0x11b7e in the engine-control task) raises
the interrupt mask (pool 0x20ff8 = 0x3920), and **only for phase param ∈ {0,6,12,18}**
(0x20e00–0x20e1a) calls 0xedc4(param) → 0x4737a(param) → 0x2ca10(param)
(pools 0x20ffc/0x21000/0x21004), then tail-calls 0xf4d8(param) (pool 0x21008) and
restores SR (0x3934). So the bitmask is rebuilt 4× per 24-phase injection cycle
plus on immo key-read and in the diag monitor.

## 2. Dynamic verification of 0xe2d4 (dyn_e2d4.txt)

Emulator (`harness.call(0xe2d4)`) with individual flags set:
a430=0x0003 when all flags 0 and c1d0=0; a430=0x0000 when c1d0=1 or 2;
a444=1→0x0001; a445=1→0x0002; a4a4=1→0x0001; a4a5=1→0x0002; a444&a445→0x0003;
shared flags c99c=1→0x0003, cdc1=1→0x0003, cc73=1→0x0002. Confirms bit=1 ⇒ cut,
immo c1d0==0 ⇒ both banks cut.

## 3. FUEL consumer path

`0xffffa430` has exactly **two** pc-pool refs (refs_scan.txt): the store at 0xe434
(0xe2d4) and the read at 0xff04. 0xff04 (`FUN_0000ff04`, 6 B: `mov.w @(0x10000,pc),r3;
rts; mov.w @r3,r0`) is a pure accessor returning a430.

0xff04 has exactly **two** callers:

1. **0xf658 inside 0xf4d8 `FUN_0000f4d8`** (718 B, injection event scheduler; called
   every phase from 0x20df0 at 0x20e30–0x20e32, pool 0x21008):
   - r13 = ff04() = a430; cached in **0xffffa56e** (u16). On change →
     `FUN_0000fb8c(iVar12, a430)` (0xf670) rebuilds cut state.
   - `FUN_0000fb8c` (0xfb8c, 324 B) walks the event structs at **0xffffa4b4**
     (stride 0x58, up to 0xffffa563): `bit = a430 & tbl_0x4e27c[event[0xc]]`;
     if the event's cut byte `event[1]` disagrees and the event angle is already
     past (`0x167ffff < angle`), it either calls `injector_channel_disable`
     (0x85e4) on each sub-injector and sets `event[1]=1` (cut), or clears
     `event[1]=0` (release). Sub-injector enable flags live at
     **0xffffa017** (`injector_channel_enable_flag`, 0x18 stride).
   - Main loop of 0xf4d8: per event, `event[1] = (tbl_0x4e27c[event[0xc]] & a56e) != 0`
     (0xf6b8 region) — **the per-injection-event cut flag is byte at
     0xffffa4b4 + i*0x58 + 1**; pulse computation/scheduling
     (`ref_fuelInjectionRelated` 0xfa4e, `FUN_0000ffd6`, and the per-type handler
     from fn-ptr table 0x4e2a8) runs only when `event[1]==0`.
2. **0xf976 inside 0xf960 `ref_somethingFuelCutRelated`** (146 B, per-channel pulse
   setter, param_2 = channel 0..15, param_1 = pulse):
   `if ((a430 & tbl_0x4e27c[ch]) == 0)` → for i in 0..2: if `tbl_0x4e2ce[ch*3+i]==1`
   → `jump_to_FUN_00008b4c(tbl_0x4e2c8[ch*3+i], pulse/0.25)` (0x84c2 thunk → 0x8b4c,
   the ATU-II injector pulse write); then `FUN_0000fa06()`. **If the channel's bit
   is set in a430 the injector pulse write is skipped entirely** (early return).

Tables:
- **0x4e27c** = 16-entry u16 channel→bitmask table: 1,2,4,…,0x8000 (0x4e27c–0x4e29a),
  terminator 0x0000 at 0x4e29c (indexed by `a56d`/`ff0a()` stage selector
  0xffffa574). Referenced at 0xf6b8, 0xf990, 0xfbc8.
- **0x4e2c8** = channel→3-byte injector selector table (ch*3 stride; e.g. ch0:
  00 01 02, ch1: 03 04 05, …); **0x4e2ce** = the matching per-entry enable-flag
  table compared ==1. Referenced at 0xf3d0, 0xf466 (0xf4d8), 0xf9a8 (0xf960).
- fn-ptr table **0x4e2a8** = [0xf0dc, 0xf254, 0xfcec, 0xfe4e] per event type
  (type = event[0], 4 types), with thresholds at 0x4e2a0/0x4e2a4.

Final per-injector cut state RAM: `injector_channel_enable_flag` array at
0xffffa017 (cleared by `injector_channel_disable` 0x85e4, which also clears the
channel TIER bit and zeroes DCNT8A — accepted label), plus per-event cut byte
0xffffa4b4+i*0x58+1 and the a430 mirror 0xffffa56e.

## 4. SPARK consumer chain (ignition task 0x142a4)

Call wiring (callgraph + pools 0x144d0–0x144f4, 0x145b8–0x145c4):

- 0x142a4 `ignition_timing_main_task` (called from 0x11ba4 at 0x11bbe) calls
  **0x12938 at 0x1430e–0x14310** (pool 0x144e4), 0x12dec at 0x14316 (pool 0x144e8),
  and 0x12e60 `timing_trim_scale_calc` at 0x1431c (pool 0x144ec).
- 0x1447a (called from task8_sub_batch 0x114d0; the sibling wrapper 0x14462 is
  called from 0x11c2a) under an interrupt mask calls **0x128ac at 0x14484**,
  0x12c22 at 0x1448a, 0x12cd6 at 0x14490, **0x129c0 at 0x14496**
  (pools 0x145b8–0x145c4).

Step by step:

1. **0x12938** reads a444 (pool 0x12a16) / a445 (0x12a18) and computes
   **0xffffa68a** (cut request latch): a68a=1 iff
   `(0xffffb534==1 || 0xffffca4c==1) && 0xffffaa62==1 &&
    ((a69f==1 && a444==0) || (a6a0==1 && a445==0)) &&
    (a68c_prev − rpm ≤ 40.0f) && (2000.0f ≤ rpm)`
   (consts f32 at ROM 0x72310=40.0, 0x72314=2000.0; rpm = 0xffffb548 via 0x12a1a;
   a69f/a6a0 are the previous-call mirrors of a444/a445, stored at 0x129b6–0x129be;
   a68c ← rpm at 0x129b4). I.e. spark-cut latch arms when a fuel-cut flag was set
   last call and is now clear, at rpm ≥ 2000 with rpm not dropped >40 since the
   previous call, while cranking-active/AT conditions hold.
2. **0x128ac** computes **0xffffa689** from a68a: a684 is a countdown (set to 0xfa —
   ROM word 0x72308 — while vehicle speed 0xffffbbb4 > 0, decremented when
   speed ≤ 0); `a689 = 1` iff `0xffffad18 != 0 && a684 != 0 && a68a == 1`,
   else a689 = 0 (0x128d4–0x128fe).
3. **0x129c0** (472 B) computes the per-rotor terms **0xffffa67c / 0xffffa680**:
   if `0xffffb53a==1 || a69c!=0 || a689==1 || rpm ≤ 0xffffa7ac+10` → both terms
   forced to 0 (fr14/fr15 = fldi0 at 0x12a74/0x12a98); also directly 0 when
   `a444==1 && a445==1` (both banks cutting). Otherwise decel tables
   (0x69fac/0x69fc0/0x69fd4/0x69fe8/0x69ffc/0x6a010/0x6a024/0x6a038/0x72328/0x72330).
   Tail (0x12be8–0x12bfa): `a67c = max(fr14, 0)`, `a680 = max(fr15, 0)` via
   0x23e4. So **a689==1 (or both fuel-cut flags) zeroes a67c/a680** — the per-rotor
   timing-trim accumulators.
4. **0x12e60** `timing_trim_scale_calc` (called from 0x142a4 at 0x1431c):
   a698 = lookup(0x6a04c, decode(a688)); **a66c = a67c*a698, a670 = a680*a698**
   (0x12e7c/0x12e8a) — consumed as the leading/trailing timing trim subtracted at
   0x125bc/0x125f6 (accepted labels `timing_trim_scale_calc`,
   `leading/trailing_timing_with_corrections`).
5. 0x12c22 / 0x12cd6 (also called from 0x1447a) track fuel-cut flag release edges:
   a686/a687 countdowns (0xff on release edge, decrement per call) feeding the
   decel-trim path of 0x129c0 via a678/a674 (load-delta 0xc0b0−0xc0b4).
6. **0x12dec** (called from 0x142a4 at 0x14316) reads the diag status flags
   b0cc (any of a444/a445) / b0cd (both) produced by 0x1de6c and runs the a688
   countdown → a698 trim scale above.

Net: spark is cut per rotor by forcing a67c/a680 (per-rotor trim accumulators) to
zero through a689 (which requires the a68a latch from a444/a445 release at high
rpm) or through a444&&a445 both set.

## 5. Limp / throttle-demand cap (0xffffc028)

Complete pc-pool refs to c028 (refs_scan.txt): 4 total.

- **Writers (both in 0x33138 `FUN_00033138`, called from 0x22f86 `dbw_control_batch`):**
  0x3317c and 0x3324c — `DAT_ffffc028 = clamp(c034 + c038, 25.0f, 100.0f)`
  (and in the inactive branch: c028=100.0 when pedal a9b4 ≤ c028, else ramp
  c034/c038 +0.3). So **c028 ∈ [25,100]**; 25% is the limp-home floor.
- **Readers:**
  - 0x1949c in **0x193c4 `throttle_percent_and_demand_calc`** (called from 0x199d4
    `pedal_tp_sensor_batch` at 0x19a44, pool 0x19c30): demand
    **0xffffa9bc = min( min(max(a9b4, cruise 0xffffbcf8), c028), a914==1 ? 13.5f : 100.0f )**;
    plus pedal-fault paths: `0xffffcc9b==1 && cc9c==1 → a9bc = 15.0f`,
    `cc9b==1 → min(13.5f, a9b8)`, `cc9c==1 → min(13.5f, a9b4)`.
    So the 13.5/100 demand cap is driven by **0xffffa914** (writers: 0x16cc4, 0x1702c,
    0x1722e, 0x17d10 — pedal/TP sensor-fault code — and 0x3b7e8) and the cc9b/cc9c
    plausibility flags (refs at 0x18fe8, 0x22a14, 0x47704), NOT by c028 itself;
    c028 is the outer limiter cap (≤100, limp floor 25).
  - 0x330e4 in **0x33040 `FUN_00033040`** (same batch): limp-active logic —
    c02c = threshold (500.0 default, or table 0x793e0/0x793e4/0x793e8 selected by
    mode 0xffffbff3 ∈ {1,5,6} and 0xffffbfe4), c042 = (bfa0 ≥ c02c), and
    c030 (limp active latch) is cleared if c042==0 || b53a==1 || (c030==1 && a9b4 < c028);
    i.e. 0x33040 decides limp entry using c028 as the "demand already limited" level.

Limp-home behavior tied to the limiter: throttle demand is capped by c028 (which
the limp monitor 0x33040/0x33138 can pull down toward 25%) and additionally hard-
capped at 13.5% by a914 / 15.0% by cc9b&cc9c (0x193c4). On the rev-limit side there
is no separate fault-reduced limit found in the consumer path; the limiter's own
coolant-margin tables (0x68fe0/0x68ffc in 0xe910) are the only limit reduction.

## 6. MIL / lamp paths connected to fuel-cut/rev-limit state

- 0x1de6c computes status flags **b0c8/b0c9** (per-bank cut active incl.
  a964/c99c/cc71/ca45/cdbe/cdbf/cdc0/cdc1 and a444/a4a4(+bc83/cc70) / a445/a4a5),
  b0ca = either bank, b0cb = both banks, b0cc = any of a444/a445, b0cd = both,
  b0ce/b0cf = any/both of rev_limit_state a4a4/a4a5 — then rebuilds a430 via 0xe2d4.
- Readers of these status flags (refs_scan.txt): b0cc at 0x12dec (ignition task —
  §4.6), 0x1dfe8, 0x20934; b0cd at 0x12df0, 0x1e000, 0x25ca4, 0x2f5a2, 0x33e88,
  0x33fcc, 0x497b8, 0x4987a, 0x49c9e; b0ca at 0x1d63e, 0x22356, 0x26e5a, 0x27346,
  0x273ac, 0x274ea, 0x275b2, 0x29658, 0x296fa, 0x29f34, 0x29fa2, 0x34330, 0x382ca,
  0x3a202, 0x3b7f6, 0x3e434, 0x3e584, 0x3e83a, 0x43b3c — i.e. misfire monitor
  (0x26d70), catalyst monitor latch (0x43b2c), fuel-consumed accumulator (0x3b7e8),
  CAN/UDS reporting (0x4xxxx). These feed the DTC monitors; **MIL itself** is
  `mil_lamp_flag` 0xffffd286, set by 0x5a130 when a stored+enabled DTC exists
  (accepted alias; see reviews/dtc_control). No direct MIL write from the
  rev-limit/fuel-cut flags was found — the lamp path is via DTC storage.

## 7. All readers of 0xffffa444 / 0xffffa445 (beyond the known ones)

From refs_scan.txt (13 refs each), mapped to functions:

- 0xe2d4 (bitmask build), 0xedd4/0xedda (0xedc4 arbitration, writer)
- 0x12938, 0x129dc (0x129c0), 0x12c22, 0x12ce0 (0x12cd6) — spark/decel chain §4
- 0x1de80/0x1de90 (0x1de6c) — status-flag producer §6
- 0x202b4 (0x20298), 0x20664 (0x20656), 0x207c0 (0x207b2) — fuel-trim/OBD monitor
  functions reading the cut flags
- 0x23508/0x23514 (0x233ec) — throttle target during cut
  (`throttle_target_plate_percent = (x)*b430` when a444||a445)
- 0x4af1c/0x4afe0 (0x4af14/0x4afd6), 0x4b194/0x4b198 (0x4b190) — OBD/monitor
  (cdf0/cdec/cdf4 region) reading the flags

No other readers exist (no 32-bit pool refs, GBR used only 4× in the whole ROM).

## Files

- `consumers_limp.md` (this file)
- `disasm_consumers.txt` — raw disasm of 0xe2d4, 0xff04–0xff2c, 0x128ac, 0x12938,
  0x129c0, call sites in 0x142a4/0x1447a/0x20df0, 0x193c4, 0x33040, 0x33138,
  0xf4d8/0xf960 consumer sites
- `refs_scan.txt` — complete pc-pool reference scan for a430/a444/a445/a4a4/a4a5/
  c028/c1d0/a464/a465/a4a2/a4a3/a4a8/a67c/a680/a684/a686/a687/a689/a68a/a68c/
  a69c/a69f/a6a0/a6a1/a6a2/a6a7/a6a8/a914/cc9b/cc9c/b0c8–b0cf and fn/table
  addresses 0x4e27c/0x4e2c8/0xe2d4/0xedc4/0xff04/0x12938/0x128ac/0x129c0/
  0x142a4/0x193c4/0x2ca10/0x4737a/0x1de6c
- `dyn_e2d4.txt` — emulator call results for 0xe2d4 (harness.call, profile
  60E15120_N3J1E)
