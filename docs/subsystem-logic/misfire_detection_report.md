# Misfire detection / monitor — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-11-27 | Initial report | 1 |
| 2026-12-04 | Corrected the crank-sector table attribution in §2.3; window sizes also stated in eccentric-shaft revolutions (400 ticks = 200 rev, 2000 ticks = 1000 rev, §2.7) | 2 |
| 2026-12-20 | Correction pass after raw-ROM re-verification (external rx8-ecu cross-check): confirmation stage (was "threshold checks"), noise counting (was "sustained window"), window-evaluation scale/polarity/fail counts, DTC prefix-selection mechanism, CKP save timing and reset procedure, secondary-air offset flags; ring values are rates | 3 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin unless a row says otherwise; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | Crank-fluctuation misfire monitor: compares per-sector crank speed against a learned baseline per rotor, counts events, and raises P0300/P0301/P0302 |

Everything in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly and the ROM bytes, except where a section explicitly states
otherwise.

## 1. Introduction — what misfire detection is and does

The PCM detects misfire by watching the **crankshaft speed fluctuation**: when a
rotor fails to fire, its power stroke is missing and the eccentric shaft slows
down measurably for that sector. The firmware measures the duration of every
crank sector in the ATU-II input-capture hardware, keeps an 8-entry ring of
sector periods, and — once per matched sector — computes how much the current
sector deviates from a **learned baseline** for the current RPM/load cell, per
rotor bank. Deviations above an RPM/load-dependent threshold raise per-rotor
event flags; surviving events are counted in 400-tick and 2000-tick windows —
200 and 1,000 eccentric-shaft revolutions at two ticks per revolution, one per
rotor power stroke (§2.7); when a window's count exceeds its calibrated limit
the PCM sets the misfire DTCs **P0300** (random/multiple), **P0301** (rotor 1)
or **P0302** (rotor 2).

Key numbers in plain terms:

- The sector period is stored as a float in "period × 6,666,666" units
  (constant at ROM `0xd124`); the deviation math runs on these scaled floats.
- Events are counted per rotor bank over two windows: **400 ticks** (evaluated
  by `0x44b46` → DTC slot 0) and **2000 ticks** (evaluated by `0x445ba` → DTC
  slot 1) — that is **200 and 1,000 eccentric-shaft revolutions** (§2.7). Both
  windows only count while the supply/enable gate `0xffffb69c` is 1.
- The baseline is learned into a **2-bank × 68-cell table** in protected RAM; **bank-0 cells 0..33 (34 cells × 2 bytes) are persisted in the 93C56 EEPROM (chip bytes `0x20-0x63`)**, encoded `round(value×2+126)` with a per-cell flag byte and saved after key-off under the main-relay power hold, while bank 1 is reconstructed by negation on load and load bands 2–3 (cells 34–67) exist in RAM only — so the monitor adapts to the engine's normal roughness over drive cycles (§2.4).

## 2. How it works, step by step

### 2.1 Hardware setup — crank sensing

```mermaid
flowchart LR
    ESS["Eccentric shaft position sensor<br/>(crank)"] -->|"signal"| TT["PCM terminals 2U / 2X (B1-27)"]
    TT --> ATU["ATU-II input capture<br/>ICR0AH 0xfffff434 (ATUII_ICR0AH_W)"]
    ATU -->|"sector periods"| RING["ring 0xffffa390..0xffffa3ac (8 floats)<br/>sector slot 0xffffa3b0"]
    RING --> MON["misfire_monitor_tick 0x287aa<br/>(per crank-tick message)"]
    MON -->|"P0300/P0301/P0302"| DTC["DTC slots 0/1, table 0x7e560,<br/>prefixes 0x7e55a -> dtc_set_fault_xdefault 0x5fd3c"]
```

Terminals 2U/2X are a documented harness connection
([`pcm_connections.tsv`](../architecture/hardware/pcm_connections.tsv),
[`mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md)).
The ATU-II capture path (ICR0AH `0xfffff434`) is firmware-level; its package
pin is not traced, so no terminal is claimed for it here. The monitor output
is firmware-only (DTC storage + OBD reporting); there is no misfire actuator.

### 2.2 Overview — components and execution order

```mermaid
flowchart TD
    ISR["CMI10B tick ISR 0x5b3c<br/>-> crank_edge_period_update 0xcf96"] -->|"on edge match: period into ring 0xffffa390,<br/>slot 0xffffa3b0; post via 0xa156"| HAND["crank_tick_message_handler 0x11c98<br/>(group-1 rec[9] @ 0xd98c, consumed by task 0x96de)"]
    HAND --> TICK["misfire_monitor_tick 0x287aa (SR mask 0x10)<br/>44 jsr calls, in order:"]
    TICK --> G1["snapshot/env: 0x2711a, 0x26940, 0x26982,<br/>0x280be, 0x28118, 0x28198, 0x2842c,<br/>0x44a78, 0x44a9e, 0x26934"]
    TICK --> G2["thresholds: 0x2853c, 0x28648"]
    TICK --> G3["gates: 0x26bda, 0x26d04, 0x26d5c, 0x26d70,<br/>0x26f38, 0x26fc0, 0x28b10, 0x28b50,<br/>0x271b0, 0x27306, 0x27390, 0x273d4, 0x27520"]
    TICK --> G4["learn: 0x276ec, 0x2837c"]
    TICK --> G5["arm: 0x27fb4, 0x28022"]
    TICK --> G6["threshold checks: 0x447e2, 0x4489c,<br/>0x4493a"]
    TICK --> G7["count: 0x26a42, 0x26b34, 0x26aa0"]
    TICK --> G8["windows/DTC: 0x4499c, 0x449e4, 0x44a1e,<br/>0x4441e, 0x44436, 0x44b16, 0x44b46,<br/>0x4458a, 0x445ba"]
    G8 --> DTC["0x44cec (slot 0) / 0x44724 (slot 1)<br/>-> dtc_set_fault_xdefault 0x5fd3c"]
```

### 2.3 Crank sector capture — the fluctuation source

The CMI10B tick ISR (`0x5b3c`, IVT slot `0x7fc50+0x2c8`) calls
`crank_edge_period_update` (`0xcf96`): it matches the current sector key
`0xffff9f95 + 36 × 0xffffa3d8` — the sector index `0xffff9f95` is advanced per
tick by `crank_sector_advance` `0x787a` through the 36-entry next-sector map at
ROM `0xd76c` (byte at `0xd76c + 2·sector`) — against the six slot keys built
from `0xffffa3d6` in steps of 18 (mod 108), keeping per-slot last capture
(`0xffffa3b4..0xffffa3cb`) and match flag (`0xffffa3d0..0xffffa3d5`); on a match
it reads the ATU-II capture register ICR0AH (`0xfffff434`, `ATUII_ICR0AH_W`),
computes the sector period into `0xffffa3cc`, shifts the 8-float ring
`0xffffa390..0xffffa3ac` and stores
`ring[0] = (edges_per_sector × 6666666.0) / period` (the `6666666.0` float is at
ROM `0xd124`; `0xffffa3d7` holds the per-slot edge count). It records the matched
slot index in `0xffffa3b0` and posts a crank-tick message (`0xa156` →
group-1 record[9] at ROM `0xd98c`, handler `0x11c98`), which the message task
(`0x96de`) dispatches: `0x11c98` calls `misfire_monitor_tick` `0x287aa` and the
fuel/load update `0x3a0bc`.

### 2.4 Per-tick pipeline — deviation from the learned baseline

`misfire_monitor_tick` (`0x287aa`, 276 bytes, SR-masked with mask `0x10`) runs
the chain above in fixed order:

1. **Snapshot** (`0x26940`, `0x26982`): copies the sector ring into
   `0xffffb664..0xffffb680` and latches `sector_parity_bank` `0xffffb660` =
   `0xffffa3b0`; `&1` selects the rotor bank for the whole pass.
2. **Learned value** (`0x28198` `e2ram_learned_table_apply`, with
   `0x2711a` cell index and `0x271b0` learn gate): the current cell
   `0xffffb6c4` = RPM cell (0..16, tbl `0x6a694`) + 17 × load band (0..3, load
   thresholds 0.4/0.65/3.0). The learned float for that cell is read from
   `0xffff8108+cell*8` (bank 0) or `0xffff8328+cell*8` (bank 1) and interpolated
   between neighbouring RPM cells; the raw deviation
   `0xffffba2c = (b668 - (b680-b668)/6.0) - b664` (divisor 6.0 float @ ROM `0x2841c`, `fdiv` at `0x28346`) and the residual
   `0xffffba30 = ba2c - learned` are computed. The one-tick delay line
   `0xffffba48 = ba44; ba44 = ba40` is updated here too.
3. **Filter** (`0x2837c`): per bank, if the cell is learned (`0xffffb6c6==1`),
   `0xffffba30` is low-pass filtered (k=0.125) into `0xffffba34/0xffffba38`;
   `0xffffba40 = max(0, filtered)` is the excess deviation.
4. **Delay line / fdt value** (`0x2842c`): `ba58 = ba54; ba54 = ba50; ba50 = max(0, ba4c)` with
   `ba4c = b668-b664 [+ b67c-b680 when word@ba5c ≥ 60 (u16 @ ROM `0x75750`, pool `0x284f8`, `cmp/hs` at `0x28450`) or ba6c < 13.133 (float @ ROM `0x75758`)]` — the full-data-time
   value: `ba5c` is the injectors-on timer (saturates at 0x8000, written by `0x28118` while `0xffffa41c==0`) and `ba6c = max(b67c-b680, 0)` is the segment trend, so the trend term is skipped only when the engine just started (timer < 60 and trend ≥ 13.133).

The learn side (`0x276ec`) stores `0xffffba2c` into the sample accumulator `0xffffb6cc + bank*0x110 + cell*4` (counter array `0xffffb8f4 + bank*0x88 + cell*2`) when the steady-state gate (`0x27520`), the hold counter (`0x27306`) and the ±100 rpm cell window (100.0 float @ ROM `0x755d0`) allow it. `e2ram_learned_table_ram_persist` `0x27808` then updates the RAM learn records — value `0xffff8108 + bank*0x220 + cell*8` (8-byte protected record {float, u16 check, u16 check}), flag `0xffff8548 + bank*0x88 + cell*2` — once per learn period (ba04 reload 11, u16 @ ROM `0x7559c`) when the sample counter reaches 30 (u16 @ ROM `0x7559e`, `cmp/ge` at `0x278d8`); it performs no EEPROM access.
The EEPROM persist is `e2ram_learned_table_save` `0x279d8`: armed while key-on (`0xffffaa68==1` sets pending `0xffffb6c7`), executed on key-off under the PD11 main-relay power hold, writing 34 cells (`mov #0x22` at `0x27aba`) to chip address `0x20` (`mov #0x20` at `0x27aca`) with flush length 68 (`mov #0x44` at `0x27ac6`, flush fn pool `0x27b60` = `0x378dc`), begin/end via `save_request` `0xffff8658`. Encoding is `round(value×2+126)` by `rx8_encode_u8_affine_saturate` `0x24d0` (−63.0 @ ROM `0x27b4c`, 0.5 @ `0x27b50`); decoding is `stored×0.5−63` by `rx8_decode_u8_affine` `0x2500` (−63.0 @ `0x27c80`, 0.5 @ `0x27c84`); bank 1 is written negated on load (`fneg` at `0x27cb2` in `e2ram_learned_table_load` `0x27b8e`); bands 2–3 (cells 34–67) are RAM-only, filled by the copy-column pass `0x27eec` (copy_mask u16 @ ROM `0x755a0` = 3).
The reset procedure is `candidate_e2ram_learned_table_erase` `0x27d06`: with key-on (`0xffffaa68==1`) and engine stopped (`0xffffa41c==1`), brake presses on `0xffffad18` (PFDR `0xffff9ec8` bit 0x20) — 20 presses (u8 @ ROM `0x75591`, `cmp/eq` at `0x27da4`) within 1000 slow-task ticks (u16 @ ROM `0x755a2`, `cmp/hs` at `0x27d86`) — erase {0x7E, 0x00} × 34 at chip `0x20` and flash the oil-pressure gauge (`0xffffb6c8` = 1 for 128 ticks, u8 @ ROM `0x75592`) via `ref_setOilPressureGaugeStatus` `0x28c52` → `ref_can420TXPack` `0x28be4` → CAN ID 0x420 (descriptor u32 @ ROM `0x4df6c`). (Storage layer: [eeprom_content_map_report.md](../investigations/60E15120_N3J1E/eeprom_content_map_report.md)).

### 2.5 Enable conditions — when the monitor runs and arms

- **Supply/enable gate** `0xffffb69c` (`misfire_supply_gate` `0x26fc0`): 0 when
  battery `0xffffb590` < 11.0 V (float pool `0x75474`) or the fault-persistence
  pair `0xffffb6a4/0xffffb6a6` is set; gates the window counters, both event
  arms and the count-floor lookup.
- **Operating window** `0xffffb6ac` (`misfire_enable_window` `0x26d70`): 1 only
  with load-delta pulse `0xffffb6aa`, speed `0xffffb6a0` ≥ 3000.0 (pool
  `0x75450`), persistence `0xffffb6ab`, `0xffffb0ca==0`, coolant `0xffffa98c` >
  0, `0xffffa92c` > 0, 660 ≤ rpm < 4500, load `0xffffc0b4` ≥ floor
  `0xffffb698` (tbl `0x6a680`), engine not stopped (`0xffffa41c==0`) and
  `0xffffd1c5==0`.
- **High-rpm flag** `0xffffba60` (`0x280be`): rpm ≥ 5000.0 (float @ ROM `0x75754`, pool `0x28178`; compare result in `0xffffba70`, hysteresis 0.0 @ ROM `0x7575c`) — in `0x2853c`/`0x28648` it selects the **no-offset** threshold form (the secondary-air offset is dropped; the coolant multiplier feeds both forms), and `0x26d70` zeroes the enable-window persistence counter `0xffffb6bc` while it is set. `0xffffcb87` (`0x44a1e`, 5000.0 @ ROM `0x7c30c` via pool `0x44a74`) latches rpm ≥ 5000 and skips the 400-tick evaluation's pass-path flags.
- **Cell learned** `0xffffb6c6` (`0x271b0`): the current cell's EEPROM flag
  must be set and a learned neighbour cell must cover the current RPM.
- **Neutral/gear** `0xffffb53a` (set by `0x24b8c`): in neutral/park the load
  floor is bypassed for the primary arm.
- All per-tick state (counters, flags, windows) is cleared when `0xffffd1c5==1`
  (engine-stop latch, set by `0x55992`, cleared by `0x55a06`).

### 2.6 Thresholds and event arming

- **Primary threshold** `0xffffba78` (`0x2853c`): one-tick-delayed `0xffffba74`; base = `lookup_3d(load, rpm, tbl 0x6a630 [10×17, load 0.16..1.1 × rpm 780..8500, values 3.75..45.86])` × coolant multiplier (tbl `0x6a5e0` neutral / `0x6a5f4` drive — both constant ×1.0 in this ROM); when `ba60==0` a secondary-air offset is added (`fmac` at `0x285ce`): 40.0 (ROM `0x74d38`) when `0xffffa6b7` (sec-air phase 1), 40.0 (`0x74d3c`) when `0xffffa6b8` (phase 2), 0.0 (`0x74d40`) when `0xffffa6b9` (driving), else 0.0; when `ba60!=0` the offset is dropped (`fmul` at `0x285ee`). **Secondary threshold** `0xffffba80` (`0x28648`): same shape with tbl `0x6a644` (values 6..125), coolant tables `0x6a608` (neutral — the only one with real ECT variation, ×0.8516 below ~30 °C) / `0x6a61c` (drive, ×1.0), offset cells ROM `0x74d44/0x74d48/0x74d4c`, `fmac` at `0x286da`. The flags `0xffffa6b7/a6b8/a6b9` are written by `FUN_00012ed0` from `secondary_air_pump_request` `0xffffbf6c`.
- **Load floor for arming** `0xffffba28` (`0x27fb4`): `lookup_2d(rpm, tbl
  0x6a6b8 [17 cells, 700..8500 rpm])` — all 17 cells are 0 in this ROM (cells @ `0x75738`), so the floor is 0.0 and the load condition is vacuous outside neutral.
- **Primary arm** (`misfire_event_arm` `0x27fb4`): per rotor bank, sets
  `0xffffba24[parity] = 1` when `(0xffffb53a==1 || load ≥ ba28) && b69c==1 &&
  b6c6==1 && ba40 > ba78` (asm: `cmp/eq 0x1` on `0xffffb53a` at `0x27fda`,
  `bt/s 0x27fea` skips the load compare in neutral; final `fcmp/gt` at
  `0x2800a` requires `ba40 > ba78`). **Secondary arm** (`0x28022`): sets
  `0xffffba26[parity] = 1` when `ba50 > ba80 && b69c==1`.
- **Confirmation (isolated-firing check)**: `0x447e2` (speed method) and `0x4489c` (fdt method) examine the **previous firing's** flag — `ba24[1-(b660&1)]` / `ba26[1-(b660&1)]` (`mov.b @(0x1,r5)` at `0x44828`) — and **clear** it when the before-neighbor exceeds ratio A × the flagged value or the after-neighbor exceeds ratio B × it: speed `ba48 > cb8c×ba44` (`fcmp/gt` `0x44840`) or `ba40 > cb90×ba44` (`0x4484a`); fdt `ba58 > cb94×ba54` (`0x448fe`) or `ba50 > cb98×ba54` (`0x44908`). On survival the flag is kept and two saturating counters bump (`cb78/cb7a` speed, `cb7c/cb7e` fdt, via `0x2460`) when `0xffffd1c5==0` (which also zeroes them at entry). The ratios are rpm-indexed lookups (`0x44a78`/`0x44a9e`, fn `0x2068` on rpm `0xffffb548`): the speed ratios from tbl `0x6b9f4/0x6ba00` are **all 0.0** in this ROM (12-cell rpm maps, cells @ `0x7c46c`/`0x7c4cc`), so the speed method cannot confirm here; the fdt ratios from tbl `0x6ba0c/0x6ba18` are 0.30–0.75 / 0.60–0.95. `0x4493a` snapshots only the cat counters (`cb80 = cb78`, `cb82 = cb7c`).

### 2.7 Counting, windows and DTCs

A crank tick is **half an eccentric-shaft revolution**. The next-sector map at
ROM `0xd76c` has exactly 36 entries (sector index `0xffff9f95` runs 0..35, wraps
35→0, sentinel 36), i.e. the eccentric-shaft position plate carries 36 teeth
per revolution — a 10° pitch, the 10° marking on the plate diagram in the
workshop manual (`input/4EngineControl.pdf`) — with two reference notches at
sectors 13 and 31, which are 18 sectors = 180° apart and correspond to the two
BTDC 5° (front/rear) reference positions of the plate. The slot keys in `0xcf96`
are spaced 18 sectors, with a two-stage match: the mark keys are
`0xffffa3d6 + 18·k` and the fire keys `0xffffa3d6 + 0xffffa3d7 + 18·k` (mod 108)
— a slot latches the ICR0AH capture at its mark and fires `0xffffa3d7` sector
counts later, so matches fire 18 sectors = 180° = one rotor power stroke apart,
and the six slots cover three revolutions: **two ticks per eccentric-shaft
revolution**, one per rotor (slot parity `0xffffb660 & 1`). The scale constant
`6666666.0` (ROM `0xd124`) is the rpm numerator `120000000.0` (ROM `0x80d4`,
pool of `ref_getCrankAngle` `0x7fcc`) divided by 18 to within its stored
precision, corroborating that the mark-to-fire span is the 18-sector half
revolution: the ring entries are the mean eccentric-shaft speed over one rotor's
power stroke. Consequently the two windows are **400 ticks = 200 eccentric-shaft
revolutions** and **2000 ticks = 1,000 eccentric-shaft revolutions**.

- **Per-rotor counters** (`0x26a42`/`0x26b34`): if either event flag fired this
  tick, both u16 counters of the current bank saturate up at 0xff — parity 1 bumps
  `0xffffb688` (cat) + `0xffffb68c` (emis), parity 0 bumps `0xffffb68a` (cat) + `0xffffb68e` (emis) — and `0xffffb694 = 1`.
- **Windows**: `0x28b10` counts `0xffffba9c` to 400, `0x28b50` counts
  `0xffffba9e` to 2000 (both only while `b69c==1`, zeroed on `0xffffd1c5==1`).
  `misfire_window_snapshot` `0x26aa0` snapshots `b690 = max(cb78,cb7c)` at
  tick 400 and `b692 = max(cb7a,cb7e)` at tick 2000.
- **Noise counting** (`0x44436`): a tick counts as **noise** when the fdt value sits in the noise band — `cb64 ≤ ba50 ≤ ba80` (`fcmp/gt` at `0x44468`/`0x44472`; `cb64` = noise level from 3D tbl `0x6b9ac` via `0x4441e`, load × rpm, cells 5–79.7) — while `b69c==1`, in gear (`b53a==0`), and (rpm ≥ 4000.0 (float @ ROM `0x7bf58`) or vehicle speed `0xffffbbb4` < 0.0 (ROM `0x7bf5c`) or (no event `b694==0` and hold `cb68==0`)). The noise counters `0xffffcb60` (cat) / `0xffffcb62` (emis) saturate at 1000 (pool `0x44500`); on event ticks the noise hold `0xffffcb68` is set to 40 (u16 @ ROM `0x7bf54`, pool `0x44554`) and otherwise decrements while > 0; `0xffffd1c5==1` resets all three (twin reset `0x443f4` also requires `0xffffa41c==1`).
- **400-tick evaluation** (`0x44b16`/`0x44b46` at `ba9c==400`): fail count `0xffffcba2` = `cb84` (the min over the window of 3D tbl `0x6b9e0` via `0x4499c`, u16 cells 20–128) whenever fuel `0xffffcf90` ≥ 0.0 — the alternative 100 (u16 @ ROM `0x7c5bc`) applies only when fuel < 0, a dead branch because the low-fuel cal is 0.0 (float @ ROM `0x7c5c0`). **Fail ⟺ `b690 ≥ cba2` AND `scaled ≥ cb60`** (`cmp/ge` at `0x44bf6`/`0x44c04`), where `scaled = b690 × 0.25 × lookup_raw_u16(rpm, tbl 0x6ba24)` — the 0.25 float @ ROM `0x44cdc` (`mova` `0x44bd4`) and all 23 table cells are 4, so the effective ratio is 1.0. Pass → `cb9d=1, cb9e=0` unless the high-rpm latch `cb87==1` (skip); fail → `cb9e=1, cb9d=0` plus detail bits `cb9c` from share = `b690×0.9` (float @ ROM `0x44ce8`) vs counters `b688/b68a`. Then `0x44cec` calls `dtc_set_fault_xdefault` `0x5fd3c` **slot 0** with status selector 4 (2 on a detected drive cycle via `0x65690`) on pass, or 1 with the detail bits on fail; resets follow (incl. `cb60=0`, `cb84=1000`).
- **2000-tick evaluation** (`0x4458a`/`0x445ba` at `ba9e==2000`): fail count `0xffffcb72` = 100 (u16 @ ROM `0x7c274`), or 255 when fuel < 0.0 (@ ROM `0x7c276`); **fail ⟺ `b692 ≥ cb72` AND `scaled ≥ cb62`**, `scaled = b692 × 0.25 × lookup_raw_u16(rpm, tbl 0x6b9c0)` (0.25 @ ROM `0x446a0`; cells all 4). Pass → `cb6d=1, cb6e=0`; fail → `cb6e=1, cb6d=0` plus detail bits `cb6c` (share `b692×0.9` @ ROM `0x447a4` vs `b68c/b68e`); the report call `0x44724` is unconditional (no high-rpm skip). Both slots map to code `0x0300` in the DTC slot table `0x7e560` (slots 0/1). **DTC code selection is response-side**: `ref_lookupCodeTypeMisfire` `0x5f98a` is an inverse code→index lookup used only by the service-0x12 echo handler `FUN_0005b13a` (pool `0x5b190`); the on-wire code is composed by mask-bit loops in `FUN_000667c8` (`0x66810`–`0x66846`, pool `0x669f0` = `0x7e55a`) and `FUN_000609ae` over the prefix entries `0x7e55c..0x7e566` — mask bit 0 → P0301, bit 1 → P0302, any multi-bit mask collapses to P0300 (read from `0x7e55a`) — with the mask accumulated in the struct at `0xffff8fa0` from the `dtc_set_fault` detail-bits argument via the event chain `FUN_00060190` → `0x61092` → `FUN_64620` → `FUN_653e0`. The status immediates 4/2/1 are selectors, not DTC numbers ([dtc_control_report.md](../investigations/60E15120_N3J1E/dtc_control_report.md)).

## 3. Technical pseudocode

```python
# --- per crank sector (CMI10B ISR 0x5b3c -> 0xcf96) ---
period = ICR0AH - last_icr0ah                      # ATUII_ICR0AH_W 0xfffff434
ring[0xffffa390..] = shift(ring); ring[0] = edges*6666666.0 / period   # 6666666.0 @ ROM 0xd124
sector_slot 0xffffa3b0 = matched_index
post_crank_tick_message()                           # 0xa156 -> handler 0x11c98

# --- per crank-tick message (0x11c98 -> misfire_monitor_tick 0x287aa, SR mask 0x10) ---
bank = sector_parity_bank 0xffffb660 & 1            # = 0xffffa3b0 & 1 (0x26982)
copy ring 0xffffa390.. to b664..b680                # 0x26940
cell = rpm_cell(rpm, tbl 0x6a694) + 17*load_band(load)   # 0x2711a; bands 0.4/0.65/3.0
learned = read_learned_cell(bank, cell, rpm)        # 0xffff8108/0xffff8328 + 8*cell, interp (0x28198/0x28484)
ba2c = (b668 - (b680-b668)/6.0) - b664              # raw sector-rate deviation (0x28198; 6.0 @ ROM 0x2841c)
ba30 = ba2c - learned                               # misfire_residual
ba40 = max(0, filter(ba30, k=0.125)) if b6c6 else 0 # 0x2837c -> misfire_excess_deviation
ba58, ba54, ba50 = ba54, ba50, max(0, b668-b664 + (b67c-b680 if word@ba5c>=60 or ba6c<13.133 else 0))  # fdt delay line 0x2842c (60 @ ROM 0x75750, 13.133 @ 0x75758)
ba78 = ba74; ba74 = coolant_corr(0x6a5e0/0x6a5f4) * lookup_3d(load, rpm, 0x6a630) + (sec_air_offset if ba60==0 else 0)  # 0x2853c (offset ROM 0x74d38/3c/40 by a6b7/a6b8/a6b9)
ba80 = ba7c; ba7c = coolant_corr(0x6a608/0x6a61c) * lookup_3d(load, rpm, 0x6a644) + (sec_air_offset if ba60==0 else 0)  # 0x28648 (offset ROM 0x74d44/48/4c)
b69c = 0 if battery 0xffffb590 < 11.0 or (b6a4 and b6a6) else 1          # 0x26fc0
b6ac = window_gate(...)                              # 0x26d70: 660<=rpm<4500, load>=b698, coolant>0, ...
ba9c = (ba9c+1) % 400 if b69c else 0                 # 0x28b10
ba9e = (ba9e+1) % 2000 if b69c else 0                # 0x28b50
# arm (per bank)
ba24[bank] = 1 if (b53a==1 or load >= lookup_2d(rpm, 0x6a6b8)) and b69c==1 and b6c6==1 and ba40 > ba78 else 0   # 0x27fb4
ba26[bank] = 1 if ba50 > ba80 and b69c==1 else 0     # 0x28022
# confirmation (per bank): examine the PREVIOUS firing flag ba24/ba26[1-bank]
if ba24[1-bank] and not (ba48 > cb8c*ba44 or ba40 > cb90*ba44): cb78+=1; cb7a+=1   # 0x447e2 speed (ratios tbl 0x6b9f4/0x6ba00 = all 0.0)
else: ba24[1-bank] = 0
if ba26[1-bank] and not (ba58 > cb94*ba54 or ba50 > cb98*ba54): cb7c+=1; cb7e+=1   # 0x4489c fdt (ratios tbl 0x6ba0c/0x6ba18)
else: ba26[1-bank] = 0
# count (per bank)
if ba24[bank] or ba26[bank]: counters[bank] = saturate(counters[bank]+1, 0xff); b694 = 1   # 0x26a42/0x26b34
# noise (0x44436): if cb64 <= ba50 <= ba80 and b69c==1 and b53a==0 and (rpm>=4000.0 or vss<0.0 or (b694==0 and cb68==0)): cb60+=1; cb62+=1 (sat 1000); cb68 = 40 on event ticks else decrements while >0
# windows
if ba9c == 400: b690 = max(cb78, cb7c); evaluate_400()    # 0x26aa0, 0x44b16/0x44b46 -> 0x44cec -> slot 0
if ba9e == 2000: b692 = max(cb7a, cb7e); evaluate_2000()  # 0x26aa0, 0x4458a/0x445ba -> 0x44724 -> slot 1
# evaluate_2000 (0x445ba/0x44724): fail iff b692>=cb72 and scaled>=cb62, scaled = b692*0.25*lookup_raw_u16(rpm, 0x6b9c0) (cells all 4); pass -> cb6d=1, fail -> cb6e=1 + detail cb6c (share b692*0.9 @ ROM 0x447a4); dtc_set_fault_xdefault(1, status 4|2 on pass / 1 on fail, detail_bits)
```

## 4. Proof — evidence and validation

### 4.1 Memory map (mandatory)

Functions (ROM addresses, reference ROM `60E15120_N3J1E`):

| Address | Name | Role |
|---------|------|------|
| 0x000024d0 | rx8_encode_u8_affine_saturate | CKP encode round(value*2+126) (−63.0 @ ROM 0x27b4c, 0.5 @ 0x27b50) |
| 0x00002500 | rx8_decode_u8_affine | CKP decode stored*0.5−63 (−63.0 @ ROM 0x27c80, 0.5 @ 0x27c84) |
| 0x00005b3c | cmi10b_tick_isr | CMI10B tick ISR (IVT 0x7fc50+0x2c8); calls 0xcf96 |
| 0x0000cf96 | crank_edge_period_update | sector period into ring 0xffffa390, slot 0xffffa3b0, posts 0xa156 |
| 0x0000a156 | post_crank_tick_message | posts group-1 rec[9] (ROM 0xd98c) |
| 0x00011c98 | crank_tick_message_handler | calls 0x287aa and 0x3a0bc |
| 0x000287aa | misfire_monitor_tick | per-tick misfire pass, SR mask 0x10, 44 jsr calls |
| 0x00026940 | misfire_sector_ring_copy | ring 0xffffa390.. -> 0xffffb664.. |
| 0x00026982 | sector_parity_latch | 0xffffb660 = 0xffffa3b0 |
| 0x000280be | misfire_high_rpm_flag | ba70 = rpm >= 5000.0 (ROM 0x75754); ba60 = ba70!=0; seg cfg ba5e/ba5f from ROM 0x7574c-0x7574f (09 09 0c 0c, lo=hi) |
| 0x00028118 | misfire_sector_counter | ba5c injectors-on timer (sat 0x8000, gated on 0xffffa41c==0); ba6c = max(b67c-b680, 0) segment trend |
| 0x00026934 | candidate_misfire_aux_pool_update | calls 0xcf30(ba5e, ba5f) |
| 0x0002711a | e2ram_learned_table_cell_index | cell = rpm_cell + 17*load_band |
| 0x00028198 | e2ram_learned_table_apply | learned value, ba2c/ba30 residual, ba44/ba48 delay |
| 0x0002842c | misfire_deviation_delay_line | fdt value ba50 = max(0, b668-b664 [+ b67c-b680 trend when ba5c>=60 (ROM 0x75750) or ba6c<13.133]) + ba54/ba58 delay |
| 0x00044a78 | misfire_threshold_rpm_lookup | speed-ratio lookups cb8c/cb90 (tbl 0x6b9f4/0x6ba00 — all cells 0.0) |
| 0x00044a9e | misfire_threshold_load_lookup | fdt-ratio lookups cb94/cb98 (tbl 0x6ba0c/0x6ba18, rpm-indexed 0.30-0.75 / 0.60-0.95) |
| 0x0002853c | misfire_threshold_a_calc | ba78 threshold (3D 0x6a630 x coolant) |
| 0x00028648 | misfire_threshold_b_calc | ba80 threshold (3D 0x6a644 x coolant) |
| 0x00026bda | candidate_misfire_load_delta_gate | b6b0 lookup, b6aa pulse |
| 0x00026d04 | candidate_misfire_persistence_count | b6a8/b6ab/b6ad |
| 0x00026d5c | misfire_load_floor_lookup | b698 = tbl 0x6a680(rpm) |
| 0x00026d70 | misfire_enable_window | b6ac operating window |
| 0x00026f38 | candidate_misfire_fault_persistence | b6a4/b6a6 persistence |
| 0x00026fc0 | misfire_supply_gate | b69c supply/enable gate |
| 0x00028b10 | misfire_window_400_tick | ba9c 400-tick counter |
| 0x00028b50 | misfire_window_2000_tick | ba9e 2000-tick counter |
| 0x000271b0 | e2ram_learned_table_learn_gate | b6c6 cell-learned gate |
| 0x00027306 | candidate_misfire_learn_hold_decay | ba04 hold counter decay |
| 0x00027390 | candidate_misfire_ol_fuel_gate | ba08/ba0c OL-fuel gate |
| 0x000273d4 | candidate_misfire_sustained_gate | ba09 sustained gate |
| 0x00027520 | misfire_learn_steady_state | ba0a learn steady-state |
| 0x000276ec | e2ram_learned_table_cell_learn | learns ba2c into live cell |
| 0x00027808 | e2ram_learned_table_ram_persist | RAM learn-record update when sample counter >= 30 (ROM 0x7559e); no EEPROM access |
| 0x000279d8 | e2ram_learned_table_save | EEPROM save of 34 cells to chip 0x20 on key-off (0xffffaa68) under PD11 relay hold; flush 68 bytes |
| 0x00027b8e | e2ram_learned_table_load | EEPROM load; bank 1 written negated (fneg 0x27cb2) |
| 0x00027d06 | candidate_e2ram_learned_table_erase | brake-press reset: 20 presses (ROM 0x75591) in 1000 ticks (ROM 0x755a2), key-on engine-off; gauge flash via CAN 0x420 |
| 0x0002837c | e2ram_learned_table_correction_filter | ba34/ba38/ba40 filtered residual |
| 0x00027fb4 | misfire_event_arm | primary arm ba24/ba25 |
| 0x00028022 | misfire_event_arm_secondary | secondary arm ba26/ba27 |
| 0x000447e2 | misfire_threshold_check_rpm | speed-method confirmation of the previous firing flag ba24[1-bank]; counters cb78/cb7a |
| 0x0004489c | misfire_threshold_check_load | fdt-method confirmation of the previous firing flag ba26[1-bank]; counters cb7c/cb7e |
| 0x0004493a | misfire_counter_delay | cat-counter snapshot cb80=cb78, cb82=cb7c |
| 0x00026a42 | misfire_event_count | per-bank counter select |
| 0x00026b34 | misfire_counter_bump | counter bump + b694 |
| 0x00026aa0 | misfire_window_snapshot | b690 @400, b692 @2000 |
| 0x0004499c | misfire_count_floor_lookup | cb84 min of 3D 0x6b9e0 |
| 0x000449e4 | candidate_misfire_load_ceiling_lookup | cb88/cb86 |
| 0x00044a1e | candidate_misfire_high_rpm_latch | cb87 rpm>=5000 |
| 0x0004441e | misfire_type_count_lookup | noise level cb64 = 3D 0x6b9ac (load x rpm, cells 5..79.7) |
| 0x00044436 | misfire_sustained_window | noise counter: cb60/cb62 (sat 1000) in band cb64<=ba50<=ba80; hold cb68=40 (ROM 0x7bf54) |
| 0x00044b16 | candidate_misfire_400_threshold | cat fail count cba2 = cb84 (min of 0x6b9e0); 100 only if fuel<0 (dead branch, cal 0.0 @ ROM 0x7c5c0) |
| 0x00044b46 | misfire_dtc_evaluate_400 | 400-tick evaluation: fail iff b690>=cba2 and scaled>=cb60 (scaled = b690*0.25*lookup(0x6ba24)); pass cb9d / fail cb9e + detail cb9c; high-rpm skip cb87 |
| 0x00044cec | misfire_dtc_set_400 | dtc_set_fault_xdefault slot 0, status 4|2 on pass / 1 on fail + detail bits |
| 0x0004458a | misfire_2000_threshold | emis fail count cb72 = 100 (ROM 0x7c274) / 255 low-fuel (ROM 0x7c276) |
| 0x000445ba | misfire_dtc_evaluate | 2000-tick evaluation: fail iff b692>=cb72 and scaled>=cb62 (scaled = b692*0.25*lookup(0x6b9c0)); pass cb6d / fail cb6e + detail cb6c |
| 0x00044724 | misfire_dtc_set | dtc_set_fault_xdefault slot 1, status selector + detail bits |
| 0x0005b13a | FUN_0005b13a | service-0x12 sub-2 DTC status echo; sole caller of 0x5f98a |
| 0x0005fd3c | dtc_set_fault_xdefault | DTC setter (slots 0/1) |
| 0x0005f98a | ref_lookupCodeTypeMisfire | inverse code->index lookup over 0x7e55a; sole caller FUN_0005b13a (service-0x12 echo) (inherited name) |
| 0x000609ae | FUN_000609ae | single-code composer, same prefix mask loop |
| 0x000667c8 | FUN_000667c8 | OBD mode 03/07 DTC list builder; prefix mask-bit loops over 0x7e55c..0x7e566 (bit0=P0301, bit1=P0302, multi-bit=P0300) |
| 0x0000ab8a | ref_misfireDetectInit_ | init called from 0x60c8/0x61a8 (inherited name; see §4.3) |
| 0x00012ed0 | FUN_00012ed0 | writes sec-air phase flags 0xffffa6b7/a6b8/a6b9 from secondary_air_pump_request 0xffffbf6c |

RAM:

| Address | Alias | Type | Meaning |
|---------|-------|------|---------|
| 0xffffa390 | sector_period_ring | float[8] | crank sector rate ring — values ∝ 1/period (edges×6666666.0/period), newest at ring[0] (0xcf96) |
| 0xffffa3b0 | crank_sector_slot | uint8 | matched sector slot index |
| 0xffffb660 | sector_parity_bank | uint16 | rotor bank = slot & 1 |
| 0xffffb664 | misfire_sector_ring_copy | float[8] | sector ring copy 0xffffb664..0xffffb680 (0x26940) |
| 0xffffb688 | misfire_counter_bank1_a | uint16 | bank1 counter pair b688/b68c |
| 0xffffb68a | misfire_counter_bank0_a | uint16 | bank0 counter pair b68a/b68e |
| 0xffffb68c | misfire_counter_bank1_b | uint16 | bank1 second counter |
| 0xffffb68e | misfire_counter_bank0_b | uint16 | bank0 second counter |
| 0xffffb694 | misfire_any_event_tick | uint8 | any event this tick |
| 0xffffb69c | misfire_supply_enable | uint8 | supply/enable gate |
| 0xffffb6c6 | misfire_cell_learned | uint8 | learned cell covers current rpm |
| 0xffffba04 | misfire_learn_hold | uint8 | learn-hold counter |
| 0xffffba24 | misfire_event_flag_a | uint8[2] | primary per-rotor event flags |
| 0xffffba26 | misfire_event_flag_b | uint8[2] | secondary per-rotor event flags |
| 0xffffba28 | misfire_load_floor | float | arm load floor (tbl 0x6a6b8 — all cells 0, floor 0.0) |
| 0xffffba30 | misfire_residual | float | deviation minus learned baseline |
| 0xffffba34 | misfire_residual_filtered_bank0 | float | filtered residual bank 0 |
| 0xffffba38 | misfire_residual_filtered_bank1 | float | filtered residual bank 1 |
| 0xffffba40 | misfire_excess_deviation | float | speed deviation now = max(0, filtered residual) |
| 0xffffba44 | misfire_excess_deviation_delayed | float | speed deviation prev (one-tick delay of ba40) |
| 0xffffba50 | misfire_deviation_now | float | fdt value now (full_data_time final, max(0, ba4c)) |
| 0xffffba54 | misfire_deviation_d1 | float | fdt value prev |
| 0xffffba58 | misfire_deviation_d2 | float | fdt value prev2 |
| 0xffffba60 | misfire_high_rpm_active | uint8 | rpm >= 5000 flag; drops the sec-air offset in 0x2853c/0x28648 |
| 0xffffba78 | misfire_threshold_a | float | speed-method threshold (delayed ba74; sec-air offset added when ba60==0) |
| 0xffffba80 | misfire_threshold_b | float | fdt-method threshold (delayed ba7c; offset added when ba60==0) |
| 0xffffba9c | misfire_window_400 | uint16 | 400-tick window counter |
| 0xffffba9e | misfire_window_2000 | uint16 | 2000-tick window counter |
| 0xffffb690 | misfire_event_count_400 | uint16 | max(cb78,cb7c) at tick 400 |
| 0xffffb692 | misfire_event_count_2000 | uint16 | max(cb7a,cb7e) at tick 2000 |
| 0xffffcb60 | misfire_sustained_counter_a | uint16 | noise count cat (sat 1000) |
| 0xffffcb62 | misfire_sustained_counter_b | uint16 | noise count emis (sat 1000) |
| 0xffffcb68 | misfire_sustained_decay | uint8 | noise hold: 40 on event ticks (ROM 0x7bf54), decrements while >0 |
| 0xffffcb6c | misfire_dtc_rotor_bits | uint8 | emis detail bits (>90% share rule); feed the response-side mask struct 0xffff8fa0 |
| 0xffffcb6d | misfire_dtc_pending | uint8 | 2000-tick window PASSED flag |
| 0xffffcb6e | misfire_dtc_confirmed | uint8 | 2000-tick window FAILED flag |
| 0xffffcb72 | misfire_threshold_2000 | uint16 | emis fail count: 100 (ROM 0x7c274) / 255 low-fuel (ROM 0x7c276) |
| 0xffffcb78 | misfire_rpm_counter_a | uint16 | speed-method confirm counter cat |
| 0xffffcb7a | misfire_rpm_counter_b | uint16 | speed-method confirm counter emis |
| 0xffffcb7c | misfire_load_counter_a | uint16 | fdt-method confirm counter cat |
| 0xffffcb7e | misfire_load_counter_b | uint16 | fdt-method confirm counter emis |
| 0xffffcb8c | misfire_threshold_rpm_a | float | speed ratio A (tbl 0x6b9f4 — all cells 0.0) |
| 0xffffcb90 | misfire_threshold_rpm_b | float | speed ratio B (tbl 0x6ba00 — all cells 0.0) |
| 0xffffcb94 | misfire_threshold_load_a | float | fdt ratio A (tbl 0x6ba0c, rpm-indexed 0.30..0.75) |
| 0xffffcb98 | misfire_threshold_load_b | float | fdt ratio B (tbl 0x6ba18, rpm-indexed 0.60..0.95) |

ROM tables / pools:

| Address | Name | Contents |
|---------|------|----------|
| 0x0006a630 | DAT_0006a630 | 3D 10x17 threshold base, load 0.16..1.1 x rpm 780..8500, 3.75..45.86 |
| 0x0006a644 | DAT_0006a644 | 3D 10x17 secondary threshold base, 6..125 |
| 0x0006a6b8 | DAT_0006a6b8 | 2D 17-cell arm load floor vs rpm 700..8500 — all cells 0 |
| 0x0006a5e0 / 0x0006a5f4 | DAT_0006a5e0 / DAT_0006a5f4 | 2D 9-cell coolant correction (-40..120 C, 128 = x1.0), neutral / in-gear |
| 0x0006a608 / 0x0006a61c | tbl_table_2d_156_0006a608 / DAT_0006a61c | 2D 9-cell coolant correction for secondary threshold |
| 0x0006a658 / 0x0006a66c | DAT_0006a658 / DAT_0006a66c | 2D 18-cell load-delta limit vs rpm 500..9000 |
| 0x0006a680 | tbl_table_2d_157_0006a680 | 2D 18-cell load floor vs rpm 1000..9000 (20..71 raw) |
| 0x0006a694 | tbl_table_2d_332_check_datatype_0006a694 | 2D 17-cell RPM cell index (axis 0..8750) |
| 0x0006a6a0 | tbl_table_2d_333_check_datatype_0006a6a0 | 2D 17-cell RPM breakpoints 750..9000 |
| 0x0006a6ac | PTR_PTR_0006a6ac | 2D 5-cell OL-fuel target scale (axis 0..0.5, data 1.25) |
| 0x0006b9ac | tbl_table_3d_126_0006b9ac | 3D 10x17 noise level (load x rpm), cells 5..79.7 |
| 0x0006b9c0 | DAT_0006b9c0 | 2D 23-cell emis noise-ratio rpm table (all cells 4, ×0.25), rpm 400..9200 |
| 0x0006b9cc | tbl_table_2d_277_0006b9cc | 2D 13-cell load ceiling vs rpm 700..6500 (raw 58..96) |
| 0x0006b9e0 | tbl_table_3d_127_0006b9e0 | 3D 10x8 cat fail count (min over window), load 0.125..1.2 x rpm 500..4000, cells 20..128 |
| 0x0006b9f4 / 0x0006ba00 | DAT_0006b9f4 / DAT_0006ba00 | 2D 12-cell speed ratios A/B, rpm 780..8500 — all cells 0.0 |
| 0x0006ba0c / 0x0006ba18 | tbl_load_limit_a_0006ba0c / tbl_load_limit_b_0006ba18 | 2D 12-cell fdt ratios A/B (0.30..0.75 / 0.60..0.95), rpm-indexed 780..8500 |
| 0x0006ba24 | DAT_0006ba24 | 2D 23-cell cat noise-ratio rpm table (all cells 4, ×0.25), rpm 400..9200 |
| 0x0007e55a | dtc_misfire_prefix_codes | BE u16 0x0300/0x0301/0x0302 prefixes (P0300/P0301/P0302) |
| 0x0007e560 | DAT_0007e560 | DTC slot table; slots 0/1 = 0x0300 |
| 0x00075474 | (float pool) | 11.0 V supply gate constant (0x26fc0) |
| 0x00075450 | (float pool) | 3000.0 window speed constant (0x26d70) |
| 0x0007bf58 | (float pool) | 4000.0 noise rpm bound (0x44436) |
| 0x00075758 | (float pool) | 13.133 trend max (0x2842c) |
| 0x00075750 | (u16 pool) | trend time 60 (0x2842c, pool 0x284f8, cmp/hs 0x28450) |
| 0x0007bf54 | (u16 pool) | noise hold 40 (0x44436, pool 0x44554) |
| 0x000044cdc / 0x000446a0 | (float pool) | noise-ratio scale 0.25 (0x44b46 mova 0x44bd4 / 0x445ba mova 0x4462a) |
| 0x000044ce8 / 0x000447a4 | (float pool) | detail-share 0.9 (0x44b46 / 0x445ba) |
| 0x0007c274 / 0x0007c276 | (u16 pool) | emis fail count 100 / 255 low-fuel (0x4458a) |
| 0x0007c5bc / 0x0007c5c0 | (u16/f32 pool) | cat low-fuel count 100 / low-fuel cal 0.0 (0x44b16) |
| 0x0007574c..0x0007574f | (bytes) | ISR segment config lo/hi A/B = 09 09 0c 0c (identical; written to ba5e/ba5f by 0x280be) |
| 0x0007559e / 0x0007559c | (u16 pool) | learn sample-counter threshold 30 / learn period 11 (0x27808) |
| 0x00075591 / 0x000755a2 / 0x00075592 | (u8/u16 pool) | reset presses 20 / reset window 1000 ticks / gauge flash 128 (0x27d06) |
| 0x00027b4c / 0x00027b50 / 0x00027c80 / 0x00027c84 | (float pool) | CKP encode/decode constants −63.0 / 0.5 (0x24d0 / 0x2500) |
| 0x0004df6c | (u32) | CAN ID 0x420 descriptor (gauge flash; packer ref_can420TXPack 0x28be4) |
| 0x00075754 / 0x0007c30c | (float pool) | high-rpm threshold 5000.0 (0x280be pool 0x28178 / 0x44a1e pool 0x44a74) |
| 0x0002841c | (float pool) | speed-deviation divisor 6.0 (0x28198 mova 0x28340) |
| 0x00075760 | (float pool) | residual filter k 0.125 (0x2837c pool 0x28420) |
| 0x00074d38..0x00074d4c | (float pool) | secondary-air offset cells 40.0/40.0/0.0 per threshold pair, selected by 0xffffa6b7/a6b8/a6b9, added only when ba60==0 (0x2853c/0x28648) |
| 0x0000d124 | (pool of 0xcf96) | 6666666.0 sector-period scale float |
| 0x0000d76c | tbl_crank_next_sector_0000d76c | 36-entry next-sector map (byte at +2·sector, wrap 35→0); reference notches at sectors 13 and 31 |

### 4.2 Labeling applied

All names above are accepted aliases in
[`accepted_function_aliases.tsv` / `accepted_ram_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/)
(basis `misfire_detection`) and are folded into the decompiled export
(`function_index.tsv`, `symbols.tsv`, the per-function files and both
monoliths). The label record is
[`misfire_detection_labels.json`](../../data/labels/60E15120_N3J1E/misfire_detection_labels.json);
the `misfire_*` entries live there, and the EEPROM-content record keeps the
learned-table storage layer (`e2ram_learned_table_*`). Evidence strings cite
pool words re-read from the raw ROM (e.g. `0x28058=0xb660`, `0x447ac=0x5fd3c`,
`0x44d54=0x5fd3c`, `0x75474=11.0f`); `tests/test_misfire_detection.py`
re-verifies them against the pinned ROM bytes.

### 4.3 Corrections

- `misfire_event_arm` (`0x27fb4`) arms when the neutral flag `0xffffb53a==1`
  **or** engine load ≥ `0xffffba28`: `cmp/eq 0x1` on `0xffffb53a` at `0x27fda`
  takes `bt/s 0x27fea`, which skips the load compare (`fcmp/gt` at `0x27fe4`),
  so the two conditions are OR-ed, not AND-ed. The misfire detection label
  record carries this condition.
- `ref_misfireDetectInit_` (`0xab8a`) is an inherited `ref_` name whose body
  does not initialize crank/misfire state: it initializes an ADC-pair monitor
  block (`0xffffa1cc`=1.0f, `0xffffa1d4/a1d8`=512.0f,
  `adc_pair_*_ffffa1dc..0xa207`, learned default read from `0xffff8030` via
  `0x3dc22`, write-back `0x3dcd0`) and calls `FUN_0000ac02()`; it is called from
  `ref_getSensorStuff__` `0x60c8` and `ref_mainInit__` `0x61a8`. The name is
  kept per the label ladder (no new evidence to rename it); the misfire monitor
  state itself is initialized implicitly (zeroed RAM) and cleared on
  engine-stop (`0xffffd1c5==1`) by the per-tick functions.
- §2.3 previously described the sector matching in `0xcf96` as running against
  an "edge table (ROM `0xd124`)". ROM `0xd124` is the `6666666.0` float pool word
  of `0xcf96`; the matching actually runs off the RAM slot tables
  (`0xffffa3b4..0xffffa3cb` last captures, `0xffffa3d0..0xffffa3d5` flags,
  `0xffffa3d6/d7/d8` key/edge/phase) with the sector index advanced by the
  36-entry next-sector map at ROM `0xd76c` (`crank_sector_advance` `0x787a`).
  §2.3 now says so.
- The crank sector index spans **36 sectors per 360° — one eccentric-shaft
  revolution at a 10° pitch**, not 36 sectors per 720° as
  [os_scheduling_deep_dive_report.md](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md)
  stated; that report already carries the correction (its §7). Evidence: the
  next-sector map `0xd76c` has exactly 36 entries (byte at `0xd76c + 2·sector`,
  wrap 35→0, sentinel 36) with two reference notches at sectors 13 and 31 —
  18 sectors = 180° apart, matching the two BTDC 5° front/rear reference
  positions on the eccentric-shaft position plate — and the misfire slot stride
  of 18 sectors then equals half a revolution, i.e. two ticks per revolution
  (§2.7).

- **Confirmation stage (2026-12-20):** `0x447e2`/`0x4489c` are the isolated-firing confirmation of the speed/fdt methods, not "threshold checks": they examine the previous firing's flag `ba24/ba26[1-(b660&1)]` and clear it when a neighbor exceeds ratio × flagged value (`fcmp/gt` `0x44840`/`0x4484a`, `0x448fe`/`0x44908`). The speed-ratio tables `0x6b9f4/0x6ba00` are all-zero in this ROM, so only the fdt method confirms.
- **Noise counting (2026-12-20):** `0x44436` counts noise ticks (fdt in `[cb64, ba80]`, `cb64` = 3D tbl `0x6b9ac`), not a "sustained window"; the previous §2.7 wording misread the band as a load window and inverted the rpm/vss clause.
- **Window evaluation (2026-12-20):** the noise-ratio scale is 0.25 (float @ ROM `0x44cdc`/`0x446a0`), not ×0.5; `cb9d/cb6d` are window-passed flags and `cb9e/cb6e` window-failed flags (not pending/confirmed); the emissions fail count is 100 (255 low-fuel), not 50; `cba2` defaults to `cb84` (the 100 branch is dead, low-fuel cal 0.0 @ ROM `0x7c5c0`).
- **DTC prefix selection (2026-12-20):** `ref_lookupCodeTypeMisfire` `0x5f98a` is an inverse code→index lookup used only by the service-0x12 echo handler `FUN_0005b13a`; P0301/P0302 are selected response-side by mask-bit loops in `FUN_000667c8`/`FUN_000609ae` over `0x7e55c..0x7e566` (bit0→P0301, bit1→P0302, multi-bit→P0300), mask accumulated at `0xffff8fa0`. The 4/2/1 immediates are status selectors.
- **CKP save timing (2026-12-20):** `0x27808` updates RAM learn records only (sample counter ≥ 30, ROM `0x7559e`); the EEPROM save is `0x279d8` on key-off under the PD11 main-relay hold. Only 34 cells (bank-0 cells 0..33) persist at chip `0x20-0x63`; bank 1 is negated on load (`fneg` `0x27cb2`); the brake-press reset (`0x27d06`, 20 presses in 1000 ticks, gauge flash via CAN 0x420) was undocumented.
- **Secondary-air offset (2026-12-20):** the 40.0/0.0 add terms (ROM `0x74d38-0x74d4c`) are selected by three flags `0xffffa6b7/a6b8/a6b9` (sec-air phase 1/2/driving, writer `FUN_00012ed0`) and apply only when `ba60==0`.
- **Ring values (2026-12-20):** the ring `0xffffa390..a3ac` holds rates (∝ 1/period), not periods; newest at ring[0].
- Export-comment correction (rule 6d — generator fixed, output regenerated, no hand-edit): the decompiled header comment for arm `0x27fb4` previously stated the neutral/load conditions as AND-ed; the evidence string in `review_misfire_detection_labels.py` was corrected (disassembly: `bt/s` at `0x27fdc` skips the load compare when neutral → OR) and the export regenerated through the fold-back chain.
### 4.4 Files

- Report: this file.
- Label record: [`data/labels/60E15120_N3J1E/misfire_detection_labels.json`](../../data/labels/60E15120_N3J1E/misfire_detection_labels.json), generated by `utilities/scripts/rx8-pcm-pipeline/review_misfire_detection_labels.py` (re-run = idempotent; `tests/test_misfire_detection.py`).
- TSV rows: `docs/investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv`, `accepted_ram_aliases.tsv` (basis `misfire_detection` in `source_review/validation.json`).
- Export fold-back: `reverse-engineered/decompiled/60E15120_N3J1E/` (function files, `firmware_decompiled.c`, `named/firmware_named.c`, `function_index.tsv`, `callgraph.tsv`, `symbols.tsv`, `data/labels/60E15120_N3J1E/integrated_names.json`) via `annotate_source_review.py` + `integrate_reviewed_names.py` + `refine_comment_merge.py`.
- Review evidence: [`docs/investigations/60E15120_N3J1E/reviews/misfire_detection/`](../investigations/60E15120_N3J1E/reviews/misfire_detection/).
- Tests: `tests/test_misfire_detection.py`.

### 4.5 Validation

- ROM SHA-256 pinned in every artifact: `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1` (unchanged; no binary touched).
- Binary-level verification (rule 7): every pool word, threshold constant,
  call target and table descriptor cited above was re-read from the raw ROM and
  the committed disassembly this session; `tests/test_misfire_detection.py`
  re-checks the cited pool words/instruction addresses against the pinned ROM.
- Pipeline validators green on this revision: `validate_export.py`,
  `validate_reports.py` (this report's memory map resolves row by row),
  `verify_claims.py`, `verify_readability.py`, `verify_math_units.py`;
  `tests/test_misfire_detection.py` 9 passed and the fold-back regeneration
  test `tests/test_reviewed_name_foldback.py` 5 passed. Full suite (504 tests,
  run on a byte-faithful local copy of the working tree because the sandbox
  mount stalls during write-heavy tests): 499 passed, 1 skipped (pre-existing
  content skip), 4 failed — all four environmental and pre-existing (one needs
  the git metadata absent from the copy; three are CRLF-worktree byte-compare
  failures on files this revision does not touch, the failure mode
  `.gitattributes` documents); the two git-dependent test files pass on the
  real tree (7 + 28 passed).
- Correction pass 2026-12-20 (external cross-check against
  connorrigby/rx8-ecu `src/engine/misfire/`, applied only where this ROM's own
  bytes agree; findings and per-hypothesis verdicts:
  [external_crosscheck_2026-12-20.md](../investigations/60E15120_N3J1E/reviews/misfire_detection/external_crosscheck_2026-12-20.md)):
  `verify_misfire_chain.py` extended to 277 raw-ROM checks, 277/277 PASS
  (`rawbin_reverify_log.txt`); label evidence strings corrected at the
  generator and regenerated through the fold-back chain (aliases unchanged).
- Static analysis only: no emulator or bench run was part of this report; the
  monitor's dynamic behavior (event counting over drive cycles) is not
  claimed as verified.
- The next-sector map at ROM `0xd76c` (36 entries, byte at `0xd76c + 2·sector`, wrap 35→0, sentinel 36) and the slot-key stride of 18 in the `0xcf96` disassembly were re-read from the raw ROM and the committed disassembly; the mark-to-fire span derivation built on them (§2.7) is disputed by the slot-key byte decode (`0xffffa3d7` = 12, §4.6) and is not claimed as verified.

### 4.6 Limits

- Neighboring items mapped while tracing, out of scope here: the co-handler
  `0x3a0bc` (fuel/load update sharing the crank-tick message, `0x11c98`), the
  aux pool update `0xcf30` called by `0x26934` with `ba5e=9`/`ba5f=0xc`, and the
  ADC-pair monitor block `0xffffa1cc..0xffffa207` initialized by `0xab8a` (see
  §4.3) — sensor-acquisition scope, covered by the sensor-acquisition subsystem report.
- `0xffffd1c5` (engine-stop latch; set `0x55992`, cleared `0x55a06`) is used
  as the state-clear flag throughout the monitor but has no accepted alias yet;
  it stays `DAT_ffffd1c5`.
- The DTC response-side rotor-bit → P0301/P0302 mapping runs through
  `0x5b13a`/`0x667c8`/`0x67bbc` (covered by
  [dtc_control_report.md](../investigations/60E15120_N3J1E/dtc_control_report.md));
  only the monitor-side production of the rotor bits is covered here.
- The learned-table persistence (load/save/erase to the 93C56, chip `0x20-0x63`)
  is the EEPROM subsystem's scope
  ([eeprom_content_map_report.md](../investigations/60E15120_N3J1E/eeprom_content_map_report.md));
  this report covers only its use as the misfire baseline.
- Table semantics (e.g. 0x6a630 as "threshold base") are inferred from the
  dataflow, not from an upstream def name; the shared-logic assumption across
  ROM bins is unproven for the other 10 ROMs.
- The 36-teeth-per-revolution plate geometry (§2.7) is read from this ROM's
  next-sector map `0xd76c`; the other ROM bins carry their own sector maps, so
  the tick count per revolution is verified for `60E15120_N3J1E` only.

- The §2.7 mark-to-fire span derivation (18 sectors) is disputed by the slot-key decode: `0xffffa3d7` = 12 (config bytes ROM `0x7574e/0x7574f` → ba5f → `0xcf30`), which makes the span 12 key-counts with 18 as the inter-slot spacing; the window-to-revolution mapping (400 ticks = 200 revs) is corroborated independently. The span derivation is not verified.
- P0301/P0302 are statically emittable (single-bit response mask) but their actual on-wire occurrence vs the P0300 collapse needs a dynamic emulator run; not claimed here.
- `0xffffd1c5` naming (engine-stop latch vs DTC-clear-busy semantics) is under review; the address and its uses are unchanged.
### 4.7 Related reports

- [Knock control](knock_control_report.md) — the other per-rotor abnormal-combustion monitor; shares the rotor-bank concept and the learned-offset-to-EEPROM pattern.
- [Starting/cranking](starting_cranking_report.md) — crank/rpm input chain context.
- [DTC control](../investigations/60E15120_N3J1E/dtc_control_report.md) — DTC slot table `0x7e560`, prefix codes `0x7e55a`, response builder `0x667c8`.
- [EEPROM content map](../investigations/60E15120_N3J1E/eeprom_content_map_report.md) — learned-table storage (chip `0x20-0x63`, RAM `0xffff8108/0xffff8328/0xffff8548`).
- [OS scheduler / CAN IVT](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md) — CMI10B vector, crank-tick message posting and task dispatch.
- Per-ROM differences, if any are found later: `docs/investigations/<rom-id>/`.
