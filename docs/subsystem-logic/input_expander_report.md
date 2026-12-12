# Input expander (SCI0) — external switch inputs, oil pressure light/gauge — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-12-12 | Initial report | 1 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here). List only ROMs actually investigated for this subsystem
(the reference ROM always present):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | SCI0-attached external input expander polled from two OS tasks; its channel bytes feed switch consumers incl. the oil-pressure light/gauge and CAN 0x420 |

All content in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly
([`firmware_disassembly.asm`](../../reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm))
and the raw ROM bytes, except §4.5, which also lists the functions exercised
dynamically in the SH-2E emulator
([`utilities/scripts/emu/`](../../utilities/scripts/emu/README.md)).

## 1. Introduction — what this subsystem is and does

Several driver-operated switches on the RX-8 (oil pressure switch, A/C request,
and others) are not wired to PCM pins directly; they sit behind an **external
input expander chip** that the PCM reads over its **SCI0 serial port**. This
subsystem is the whole path from that chip to firmware flags:

1. A poller reads the expander's three channel bytes (plus the direct port-F /
   port-H input bytes) into RAM latches once per scheduler round.
2. A second task applies a 2-sample consensus ("sticky") debounce to every
   latched byte.
3. Consumer functions decode individual bits of the channel bytes — some read
   the latched byte, the oil-pressure functions re-read the expander live —
   debounce them further where needed, and drive flags, a gauge drive value,
   and a CAN 0x420 status byte.

The best-documented consumer is the **oil pressure switch** (harness terminal
**2E**, LG wire per the
[pinout](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md)): it
arrives as expander **channel 1, bit 7** (active low). The PCM debounces it
(16 samples) into `0xffffbc0c`, derives a gauge flag from **channel 2, bit 0**
into `0xffffbc14`, and exports the gauge status to the cluster over **CAN ID
0x420** (`0xffffbab0`). The warning lamp itself is in the instrument cluster
and is driven over that CAN message, not by a PCM output pin.

## 2. How it works, step by step

```mermaid
flowchart TD
    subgraph hw["Hardware"]
        SW[Oil pressure switch<br/>terminal 2E, LG] --> EXP[External input expander]
        EXP -- "SCI0 register block<br/>0xfffff000-0xfffff006" --> SCI0
        PH["PH14/PH15 = PHDR_W 0xfffff72c<br/>bits 0x4000/0x8000 = channel select"] --> EXP
        PG["PGDR_W 0xfffff764 bit0 = CS/latch strobe"] --> EXP
    end
    subgraph tasks["Execution order (per scheduler round, crank-angle paced)"]
        T17["task[17] 0x60c8 ref_getSensorStuff__"] --> P1["0x6744 vehicle_inputs_poll_pfdr_phdr<br/>PFDR/PHDR + 0x70ac(0/1/2) -> raw + latches"]
        T8["task[8] 0x648e task8_entry"] --> P2["0x6796 vehicle_inputs_sticky_update<br/>2-sample consensus per byte"]
        B1["FUN_00019640 / FUN_00019ae8 batches"] --> C1["0x2bafc oil light debounce (live 0x70ac(1), bit 0x80)<br/>-> 0xffffbc0c"]
        B1 --> C2["0x2ba88 ch1 bit 0x20 debounce -> 0xffffbc04"]
        B1 --> C3["0x2bb7c oil gauge (live 0x70ac(2), bit 0) -> 0xffffbc14"]
        B1 --> C4["latch readers 0x2f868 / 0x24b64 / 0x1722e / 0x312f8 / 0x32094 / 0x3d7be"]
        B2["monitor_service_batch 0x11880 -> FUN_0002a374"] --> D1["0x2ae7c / 0x2aa88 gauge-light drive calc"]
        B3["ref_updateCAN420Data 0x28c1c"] --> E1["0x28c52 oil gauge CAN status -> 0xffffbab0<br/>0x28be4 ref_can420TXPack -> CAN 0x420"]
    end
    SCI0 --> P1
    P1 --> P2
    P2 --> C4
```

### 2.1 The transport — reading one expander channel over SCI0

`sci0_gpio_expander_read` `0x70ac` (the inherited `ref_` name
`ref_getFromGPIO_` is a misnomer — it is an SCI0 exchange, not a port read)
takes the channel number in `r4` (0, 1 or 2) and:

1. raises the interrupt mask to `0xb0` (`0x3920`, pool `0x717c`);
2. reconfigures SCI0 for clock-synchronous mode: SMR0 `0xfffff000` = `0x80`
   (MP mode), SCR0 `0xfffff002` internal clock, SDCR0 `0xfffff006` = `0xf0`,
   BRR0 `0xfffff001` = 4 (pools `0x7162`/`0x7164`/`0x7166`/`0x7168`);
3. drives the channel-select lines **PH14/PH15** (PHDR_W `0xfffff72c`, masks
   `0x4000`/`0x8000`, pools `0x716a`/`0x7180`/`0x716c`) through the 16-bit
   RMW helper `0x4bbc`: arg 0 → PH14=0/PH15=0, arg 1 → PH14=1/PH15=0,
   arg 2 → PH14=0/PH15=1;
4. turns on TE|RE (SCR0 |= `0x30`) and sends the constant command byte `0xff`
   (pool `0x716e`) via `sci0_exchange_byte_wait_rdrf` `0x71ea`;
5. restores the mask (`0x3934`, pool `0x7184`) and returns the received byte
   (RDR0 `0xfffff005`) in `r0`.

`0x71ea` is the byte exchange: NOP-delay (`0x4c14`), clears bit 0 of PGDR_W
`0xfffff764` (pool `0x725c`) as a CS/latch strobe, sets SSR0 `0xfffff004` =
`(SSR0 & 0x87) | 0x80`, writes TDR0 `0xfffff003` = byte, SSR0 = `… | 0x78`,
waits for SSR0 bit 6 (`0x40`, TEND — `tst 0x40` loop at `0x721e`), reads
RDR0, then sets PGDR_W bit 0 again (pools `0x725e`/`0x7260`/`0x7262`).

`sci0_configure_sync_and_exchange_command` `0x7188` uses the same setup but
sets **PH14=PH15=1** and sends `byte@0xffff9f34 | byte@0xffff9f35` (pools
`0x7270`/`0x7274`) — the expander's configuration/command byte, maintained
elsewhere (`0xc7c6` in `ref_setupCoilOutputs`, `0xca82` in
`update_serial_command_bits_3_to_5_and_send`) and re-sent on change.

### 2.2 The pollers — latching the inputs

`vehicle_inputs_poll_pfdr_phdr` `0x6744`, called from task[17]
`ref_getSensorStuff__` `0x60c8` (task record at ROM `0x4aa0`, jsr at `0x610c`):

- PFDR_W `0xfffff74e` → raw `0xffff9ed8` + latch `0xffff9ec8`;
- PHDR_W `0xfffff72c` → raw `0xffff9eda` + latch `0xffff9eca`;
- `0x70ac(0/1/2)` → bytes to raw `0xffff9edc`/`0xffff9edd`/`0xffff9ede` **and**
  latches `0xffff9ecc`/`0xffff9ecd`/`0xffff9ece`;
- dwords `0xffff9ed4`/`0xffff9ed0` are zeroed.

`vehicle_inputs_sticky_update` `0x6796`, called from task[8] `task8_entry`
`0x648e` (task record at ROM `0x4a10`, jsr at `0x6490`), applies the same
formula to each of the five byte pairs (re-reading the expander live via
`0x70ac(0/1/2)`):

```
latch' = (latch & (prev | new)) | (prev & new);   raw := new
```

i.e. the latch changes only when two consecutive samples agree (2-of-2
consensus debounce). Both tasks are paced by the crank-angle-synchronous
scheduler credits (see
[`os_scheduling_deep_dive_report.md`](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md)),
not by a fixed wall-clock rate.

### 2.3 The consumers — channel bits to flags

**Oil pressure light** — `oil_pressure_light_debounce_update` `0x2bafc`
(inherited `ref_` name `ref_writeOilPressureLight__`): calls `0x70ac(1)`
*live* (pool `0x2bb68`), tests bit `0x80` (`tst` at `0x2bb12`) — the oil
pressure switch, terminal 2E, active low. Rise counter `0xffffbc0e` / fall
counter `0xffffbc10` step by saturating +1 (`saturating_add16` `0x2460`,
pool `0x2bb70`) against the threshold word ROM `0x775b8` = 16; when the
counter passes the threshold, the debounced flag `0xffffbc0c` is set (bit
clear) or cleared (bit set).

**Channel-1 bit 5** — `expander_ch1_bit5_debounce_update` `0x2ba88`: same
pattern with `tst 0x20` at `0x2ba9e`, counters `0xffffbc06`/`0xffffbc08`,
threshold ROM `0x775b4` = 16, flag `0xffffbc04` (active high). The
vehicle-side signal on this bit is not identified.

**Oil pressure gauge** — `oil_pressure_gauge_debounce_update` `0x2bb7c`
(inherited `ref_` `ref_writeOilPressureGauge__`): calls `0x70ac(2)` live (pool
`0x2bc08`), tests bit 0 (`tst` at `0x2bb90`) into flag `0xffffbc14`, with
counters `0xffffbc16`/`0xffffbc18` against thresholds ROM `0x7bc7a` = 2 and
`0x7bc78` = 625, gated by `engine_running` `0xffffa428` (pool `0x2bc06`): with
the engine off, `0xffffbc14` is forced to 1. `oil_gauge_flag_force_set`
`0x2bb74` also sets `0xffffbc14` = 1 (called from `FUN_00019640` at `0x196e4`).

**CAN export** — `oil_pressure_gauge_can_status_update` `0x28c52` (inherited
`ref_` `ref_setOilPressureGaugeStatus`): byte at `0xffffbab0` =
`(0xffffbc14 == 0) || (0xffffb6c8 == 1)`. `ref_can420TXPack` `0x28be4` packs it
as byte +4 of the CAN 0x420 frame (buffer `0xffffbaa4`, TX queue via `0x99b0`);
the refresh batch `ref_updateCAN420Data` `0x28c1c` calls `0x28c52`.

**Latched-byte readers** (read the polled latches, not a live exchange):
`get_ac_switch_status` `0x2f868` (ch1 latch `0xffff9ecd` bit 2 →
`0xffffbdb8`, inverted = active-low A/C request switch, documented in
[`ac_compressor_clutch_report.md`](ac_compressor_clutch_report.md)),
`expander_ch1_bit0_switch_read` `0x24b64` (bit 0 → `0xffffb53b`, inverted),
`expander_ch1_bit1_diag_stage` `0x1722e` (bit 1 → serial/diag block
`0xffffa906`/`0xffffa8fa` staged from ROM `0xa8e8`–`0xa8f5`/`0xa914`),
`expander_ch1_bit3_switch_read` `0x312f8` (bit 3 → `0xffffbf3d`, inverted),
`expander_ch1_bit6_switch_read` `0x32094` (bit 6 → `0xffffbf9c`, inverted),
`expander_ch2_bit2_switch_read` `0x3d7be` (ch2 latch `0xffff9ece` bit 2 →
`0xffffc637`, **direct**, called from `evap_pressure_frontend_batch` `0x38e1c`).

**Drive stage** — `oil_light_gauge_drive_calc` `0x2ae7c` (reads `0xffffbc0c`)
and `oil_gauge_drive_calc` `0x2aa88` (reads `0xffffbc04` + `0xffffbc14`),
called from `FUN_0002a374` ← `monitor_service_batch` `0x11880`, combine the
flags with `engine_running` `0xffffa428`, key-on `0xffffaa68` and vehicle
speed `0xffffbbb4` and float thresholds (ROM `0x75790`/`0x75794`,
`0x75768`/`0x75784`/`0x7577c`/`0x7578c`) into the gauge/light drive cells
`0xffffbb9f`/`0xffffbb9a`/`0xffffbb9b`/`0xffffbb88`.

### 2.4 Hardware setup

```text
PCM (SH7055)                          External input expander
----------------                      -----------------------
PH14 (PHDR_W bit 14, 0x4000) -------> channel select A        \
PH15 (PHDR_W bit 15, 0x8000) -------> channel select B         > 0x70ac r4 arg 0/1/2
PGDR_W bit 0 (0xfffff764) ----------> CS / latch strobe      /
SCI0 register block 0xfffff000-006 (SMR0/BRR0/SCR0/TDR0/SSR0/RDR0/SDCR0) <-> serial data
                                                         
Harness: terminal 2E (LG) = oil pressure switch -> expander ch1 bit 7
         (pinout doc row 2E; package-pin <-> terminal hop is board routing, D2)
Output:  CAN 0x420 byte at 0xffffbab0 -> instrument cluster oil gauge/light
```

## 3. Technical pseudocode

```python
# --- transport (per call, IRQs masked at 0xb0) ---
def sci0_gpio_expander_read(ch):            # 0x70ac
    sr_save = irq_mask_raise(0xb0)           # 0x3920
    SCI0.smr, SCI0.scr, SCI0.sdcr, SCI0.brr = 0x80, internal_clk, 0xf0, 4
    PHDR = (PHDR & ~(0x4000|0x8000)) | (0x4000 if ch in (1,) else 0) \
                                  | (0x8000 if ch in (2,) else 0)   # via 0x4bbc
    SCI0.scr |= 0x30                          # TE|RE
    rx = sci0_exchange_byte_wait_rdrf(0xff)   # 0x71ea: PGDR_W bit0 low, TDR0=0xff,
                                              # wait SSR0.6, read RDR0, bit0 high
    irq_mask_restore(sr_save)                 # 0x3934
    return rx                                 # RDR0 byte

def sci0_exchange_byte_wait_rdrf(b):         # 0x71ea
    PGDR_W &= ~1                              # CS strobe low (0x4bbc(0xf764,1,0))
    SSR0 = (SSR0 & 0x87) | 0x80; TDR0 = b; SSR0 = (SSR0 & 0x7f) | 0x78
    while not (SSR0 & 0x40): pass             # TEND
    rx = RDR0; SSR0 = (SSR0 & 0xbf) | 0xb8; PGDR_W |= 1
    return rx

def sci0_configure_sync_and_exchange_command():  # 0x7188
    ... same SCI0 setup ...
    PHDR |= 0x4000 | 0x8000                   # PH14=PH15=1
    return sci0_exchange_byte_wait_rdrf(RAM[0xffff9f34] | RAM[0xffff9f35])

# --- pollers ---
def vehicle_inputs_poll_pfdr_phdr():         # 0x6744, task[17] 0x60c8
    raw_pfdr = latch_pfdr = PFDR_W            # -> 0xffff9ed8 / 0xffff9ec8
    raw_phdr = latch_phdr = PHDR_W            # -> 0xffff9eda / 0xffff9eca
    for i, ch in enumerate((0, 1, 2)):       # 0x70ac(i)
        b = sci0_gpio_expander_read(ch)
        ch_raw[i], ch_latch[i] = b, b         # 0xffff9edc/edd/ede, 0xffff9ecc/cd/ce
    RAM[0xffff9ed4] = RAM[0xffff9ed0] = 0

def vehicle_inputs_sticky_update():          # 0x6796, task[8] 0x648e
    for raw, latch in ((0xffff9ed8, 0xffff9ec8), (0xffff9eda, 0xffff9eca),
                       (0xffff9edc, 0xffff9ecc), (0xffff9edd, 0xffff9ecd),
                       (0xffff9ede, 0xffff9ece)):
        new = PFDR_W/PHDR_W or sci0_gpio_expander_read(ch)
        *latch = (*latch & (*raw | new)) | (*raw & new)
        *raw = new

# --- oil pressure light (terminal 2E, ch1 bit7, active low) ---
def oil_pressure_light_debounce_update():    # 0x2bafc
    b = sci0_gpio_expander_read(1)            # live read, pool 0x2bb68
    if b & 0x80:                              # tst 0x80 at 0x2bb12
        if (cnt := sat_add16(RAM[0xffffbc10], 1)) >= ROM16[0x775b8]:   # 16
            RAM[0xffffbc0c] = 0
        RAM[0xffffbc10] = cnt
        RAM[0xffffbc0e] = 0
    else:
        if (cnt := sat_add16(RAM[0xffffbc0e], 1)) >= ROM16[0x775b8]:
            RAM[0xffffbc0c] = 1
        RAM[0xffffbc0e] = cnt
        RAM[0xffffbc10] = 0

# --- oil pressure gauge (ch2 bit0, engine-running gated) ---
def oil_pressure_gauge_debounce_update():    # 0x2bb7c
    b = sci0_gpio_expander_read(2)            # pool 0x2bc08
    if RAM[0xffffa428] == 0:                  # engine off
        RAM[0xffffbc14] = 1
    else:
        ... counters 0xffffbc16/0xffffbc18 vs ROM 0x7bc7a=2 / 0x7bc78=625 ...

def oil_pressure_gauge_can_status_update():  # 0x28c52
    RAM[0xffffbab0] = 1 if (RAM[0xffffbc14] == 0 or RAM[0xffffb6c8] == 1) else 0
    # packed as CAN 0x420 frame byte +4 by ref_can420TXPack 0x28be4
```

## 4. Proof — evidence and validation

### 4.1 Memory map (mandatory)

#### Functions (ROM addresses)

| Address | Name | Role |
|---|---|---|
| `0x00006744` | `vehicle_inputs_poll_pfdr_phdr` | PFDR/PHDR + expander ch0/1/2 → raw + latch bytes; task[17] `0x60c8` |
| `0x00006796` | `vehicle_inputs_sticky_update` | 2-sample consensus on all five byte pairs; task[8] `0x648e` |
| `0x000060c8` | `ref_getSensorStuff__` | task[17] entry calling `0x6744` (record ROM `0x4aa0`) |
| `0x0000648e` | `task8_entry` | task[8] entry calling `0x6796` (record ROM `0x4a10`) |
| `0x000070ac` | `sci0_gpio_expander_read` | expander channel read over SCI0 (PH14/PH15 select, sends `0xff`) |
| `0x00007188` | `sci0_configure_sync_and_exchange_command` | PH14=PH15=1, sends config byte `0xffff9f34|0xffff9f35` |
| `0x000071ea` | `sci0_exchange_byte_wait_rdrf` | SCI0 byte exchange (PGDR_W `0xfffff764` bit0 strobe) |
| `0x00004bbc` | `gpio_bit_set_clear_16` | 16-bit RMW bit set/clear helper (PHDR select, PGDR strobe) |
| `0x00002460` | `saturating_add16` | saturating u16 add = debounce counter step |
| `0x00002bafc` | `oil_pressure_light_debounce_update` | live `0x70ac(1)`, ch1 bit `0x80`, 16-sample debounce → `0xffffbc0c` |
| `0x00002ba88` | `candidate_expander_ch1_bit5_debounce_update` | live `0x70ac(1)`, ch1 bit `0x20` → `0xffffbc04` |
| `0x00002bb74` | `candidate_oil_gauge_flag_force_set` | forces `0xffffbc14` = 1 |
| `0x00002bb7c` | `oil_pressure_gauge_debounce_update` | live `0x70ac(2)`, ch2 bit 0, engine-running gated → `0xffffbc14` |
| `0x00028c52` | `oil_pressure_gauge_can_status_update` | `0xffffbab0` = `(bc14==0)\|(b6c8==1)` for CAN 0x420 |
| `0x00028be4` | `ref_can420TXPack` | packs `0xffffbab0` as CAN 0x420 byte +4 |
| `0x00002f868` | `get_ac_switch_status` | ch1 latch bit 2 → `0xffffbdb8` (active-low A/C switch) |
| `0x00024b64` | `candidate_expander_ch1_bit0_switch_read` | ch1 latch bit 0 → `0xffffb53b` (inverted) |
| `0x0001722e` | `candidate_expander_ch1_bit1_diag_stage` | ch1 latch bit 1 → diag block `0xffffa906`/`0xffffa8fa` |
| `0x000312f8` | `candidate_expander_ch1_bit3_switch_read` | ch1 latch bit 3 → `0xffffbf3d` (inverted) |
| `0x00032094` | `candidate_expander_ch1_bit6_switch_read` | ch1 latch bit 6 → `0xffffbf9c` (inverted) |
| `0x0003d7be` | `candidate_expander_ch2_bit2_switch_read` | ch2 latch bit 2 → `0xffffc637` (direct) |
| `0x00002ae7c` | `candidate_oil_light_gauge_drive_calc` | reads `0xffffbc0c` → drive `0xffffbb9f` |
| `0x00002aa88` | `candidate_oil_gauge_drive_calc` | reads `0xffffbc04`/`0xffffbc14` → `0xffffbb9a`/`b9b`/`bb88` |

#### RAM

| Address | Name | Meaning |
|---|---|---|
| `0xffff9ec8` / `0xffff9ed8` | `vehicle_inputs_pfdr_latch` / `vehicle_inputs_pfdr_prev` | PFDR_W sample latch / previous |
| `0xffff9eca` / `0xffff9eda` | `vehicle_inputs_phdr_latch` / `vehicle_inputs_phdr_prev` | PHDR_W sample latch / previous |
| `0xffff9ecc` | `vehicle_inputs_expander_ch0_latch` | expander ch0 byte (no consumer in this ROM) |
| `0xffff9ecd` | `vehicle_inputs_expander_ch1_latch` | expander ch1 byte (A/C bit2, oil switch consumers read live instead) |
| `0xffff9ece` | `vehicle_inputs_expander_ch2_latch` | expander ch2 byte |
| `0xffff9edc` / `0xffff9edd` / `0xffff9ede` | `vehicle_inputs_expander_ch0/1/2_prev` | raw previous channel bytes |
| `0xffff9ed4` / `0xffff9ed0` | `candidate_vehicle_inputs_scratch_dword_a/b` | zeroed by `0x6744`, read in `0x6796` tail (purpose unknown) |
| `0xffffbc0c` | `candidate_oil_pressure_low_debounced` | debounced oil-pressure-switch flag (ch1 bit7, active low) |
| `0xffffbc0e` / `0xffffbc10` | `candidate_oil_light_rise/fall_counter` | its debounce counters |
| `0xffffbc04` | `candidate_expander_ch1_bit5_debounced` | ch1 bit5 flag (active high) |
| `0xffffbc06` / `0xffffbc08` | `candidate_expander_ch1_bit5_counter_a/b` | its counters |
| `0xffffbc14` | `candidate_oil_pressure_gauge_flag` | gauge flag (ch2 bit0, engine-running gated) |
| `0xffffbc16` / `0xffffbc18` | `candidate_oil_gauge_counter_a/b` | its counters |
| `0xffffbab0` | `can420_oil_pressure_status_byte` | CAN 0x420 frame byte +4 |
| `0xffff9f34` / `0xffff9f35` | `candidate_expander_command_byte_a/b` | config byte halves sent by `0x7188` |
| `0xffffbdb8` | `inferred_ram_bdb8_ffffbdb8` | A/C request switch (inverted ch1 bit2) |
| `0xffffb53b` | `inferred_ram_b53b_ffffb53b` | inverted ch1 bit0 |
| `0xffffbf3d` / `0xffffbf9c` / `0xffffc637` | `DAT_ffffbf3d` / `inferred_ram_bf9c_ffffbf9c` / `DAT_ffffc637` | ch1 bit3 / bit6 / ch2 bit2 outputs |
| `0xffffa428` | `engine_running` (see [ignition_power_state_report.md](../investigations/60E15120_N3J1E/ignition_power_state_report.md)) | gates the gauge debounce |
| `0xffffb6c8` | `DAT_ffffb6c8` | OR-ed into the CAN status byte |

#### ROM tables, pools and constants

| Address | Contents |
|---|---|
| `0x775b8` | word `0x0010` — oil-light debounce threshold (16 samples) |
| `0x775b4` | word `0x0010` — ch1-bit5 debounce threshold |
| `0x7bc78` / `0x7bc7a` | words `0x0271` (625) / `0x0002` — gauge counter thresholds |
| `0x4aa0` / `0x4a10` | task[17] / task[8] records (entries `0x60c8` / `0x648e`) |
| `0x717c`–`0x7184`, `0x724c`–`0x727c` | pool words of `0x70ac` / `0x7188` / `0x71ea` (all raw-verified, §4.5) |
| `0x684a`–`0x6880` | pool words of `0x6744` (PFDR/PHDR/latch addresses) |
| `0xfffff000`–`0xfffff006` | SCI0 register block: SMR0/BRR0/SCR0/TDR0/SSR0/RDR0/SDCR0 |
| `0xfffff72c` | PHDR_W — PH14/PH15 channel select (bits `0x4000`/`0x8000`) |
| `0xfffff764` | PGDR_W — bit 0 CS/latch strobe |

### 4.2 Labeling applied

New accepted aliases: 15 functions, 20 RAM cells, appended to
[`accepted_function_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv)
and
[`accepted_ram_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_ram_aliases.tsv)
by the idempotent generator
[`review_input_expander_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_input_expander_labels.py)
(wired into
[`rebuild.sh`](../../utilities/scripts/rx8-pcm-pipeline/rebuild.sh)), and
recorded in
[`input_expander_labels.json`](../../data/labels/60E15120_N3J1E/input_expander_labels.json).
The names were folded into the export by the `annotate_source_review.py` →
`integrate_reviewed_names.py` → `refine_comment_merge.py` chain. Existing
labels kept: `sci0_gpio_expander_read` `0x70ac`,
`sci0_exchange_byte_wait_rdrf` `0x71ea`, `vehicle_inputs_poll_pfdr_phdr`
`0x6744`, `vehicle_inputs_sticky_update` `0x6796`, `task8_entry` `0x648e`,
`get_ac_switch_status` `0x2f868`, `ref_can420TXPack` `0x28be4`, and the
inherited `ref_` hypotheses `ref_writeOilPressureLight__` (`0x2bafc`),
`ref_writeOilPressureGauge__` (`0x2bb7c`), `ref_setOilPressureGaugeStatus`
(`0x28c52`), `ref_getFromGPIO_` (`0x70ac`), which stay recorded as the export
names' origin.

### 4.3 Corrections

- The channel-select pins are **PH14/PH15** (PHDR_W `0xfffff72c` bits
  `0x4000`/`0x8000`), not PH13/PH14: only `0x70ac`/`0x7188` ever write those
  masks (full PHDR pool-reference scan in the review notes), and the emulator
  shows PHDR = `0x0180`/`0x4180`/`0x8180` after `0x70ac(0/1/2)`.
  [`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md)
  §4 already said PH14/PH15 and is confirmed.
- The oil-pressure light does **not** read the latch `0xffff9ecc`: `0x2bafc`
  calls `0x70ac(1)` directly (pool `0x2bb68`) and tests bit `0x80` of the fresh
  channel-1 byte. Latch `0xffff9ecc` (ch0) has no consumer outside the
  pollers in this ROM.
- The accepted-alias evidence for `0x70ac` said the exchange "toggles PGDR_W
  `0xfffff764` bit 1"; the strobe is **bit 0** (mask `0x0001`, r5=1 at
  `0x71fe`/`0x723a` through `0x4bbc`) — fixed in the TSV row.
- `get_ac_switch_status` `0x2f868` stores the **inverted** ch1 bit 2
  (`movt` idiom) to `0xffffbdb8`; polarity now pinned (emulator-verified),
  consistent with [`ac_compressor_clutch_report.md`](ac_compressor_clutch_report.md).

### 4.4 Files

| Artifact | Path |
|---|---|
| Review evidence (folder) | [`docs/investigations/60E15120_N3J1E/reviews/input_expander/`](../investigations/60E15120_N3J1E/reviews/input_expander/README.md) |
| Review notes (transport/poller/consumer traces, discrepancies, open questions) | [`REVIEW_NOTES.md`](../investigations/60E15120_N3J1E/reviews/input_expander/REVIEW_NOTES.md) |
| Disassembly traces | [`disasm_transport_0x70ac.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/disasm_transport_0x70ac.txt), [`disasm_pollers_0x6744_0x6796.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/disasm_pollers_0x6744_0x6796.txt), [`disasm_consumers.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/disasm_consumers.txt) |
| Emulator logs (scripted expander hook on SCI0) | [`dyn_expander_full.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/dyn_expander_full.txt), [`dyn_gauge_matrix.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/dyn_gauge_matrix.txt), [`dyn_gauge_engine_running.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/dyn_gauge_engine_running.txt) |
| Raw-bin re-verify log (103 checks) | [`rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/rawbin_reverify_log.txt) |
| Cross-ROM comparison | [`cross_rom_check.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/cross_rom_check.txt) |
| Review validation record | [`validation.json`](../investigations/60E15120_N3J1E/reviews/input_expander/validation.json) |
| Label record (JSON) | [`data/labels/60E15120_N3J1E/input_expander_labels.json`](../../data/labels/60E15120_N3J1E/input_expander_labels.json) |
| Label generator (idempotent, in `rebuild.sh`) | [`review_input_expander_labels.py`](../../utilities/scripts/rx8-pcm-pipeline/review_input_expander_labels.py) |
| Raw-bin verifier | [`verify_input_expander_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_input_expander_chain.py) |
| Static tests | [`tests/test_input_expander.py`](../../tests/test_input_expander.py) |
| Dynamic emulator tests | [`tests/test_input_expander_dynamic.py`](../../tests/test_input_expander_dynamic.py) |
| Harness pinout | [`mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md) (terminal 2E) |

### 4.5 Validation

- ROM SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`,
  512 KiB, asserted unchanged; the raw-bin verifier
  [`verify_input_expander_chain.py`](../../utilities/scripts/rx8-pcm-pipeline/verify_input_expander_chain.py)
  passes **103/103** pool-word / instruction / constant checks —
  [`rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/rawbin_reverify_log.txt).
- Emulator (SH-2E, profile `60E15120_N3J1E`, scripted expander hooked onto
  SCI0 TDR0→RDR0 selected by PHDR bits 14/15): `0x70ac(0/1/2)` returns the
  scripted bytes and leaves PHDR `0x0180`/`0x4180`/`0x8180`; `0x6744` latches
  all five byte pairs and zeroes the two dwords; the `0x6796` consensus formula
  reproduces exactly; `0x2bafc` sets `0xffffbc0c` = 1 after 20 calls with ch1
  bit7 clear and clears it with bit7 set; `0x2ba88`, `0x2bb7c`/`0x2bb74`,
  `0x28c52` truth tables as tabulated in §2.3; `0x7188` sends `0x52` for
  `0xffff9f34|0xffff9f35` = `0x12|0x40` with PHDR `0xc180`. Logs:
  [`dyn_expander_full.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/dyn_expander_full.txt),
  [`dyn_gauge_matrix.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/dyn_gauge_matrix.txt),
  [`dyn_gauge_engine_running.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/dyn_gauge_engine_running.txt).
  Note: the stock emulator `sci` peripheral is a bare register stub, so the
  expander itself was modeled by the hook; the firmware side (stores, polls,
  bit tests, PHDR/PGDR writes) is what the runs prove.
- Pipeline validators `validate_export.py`, `validate_reports.py`,
  `verify_claims.py`, `verify_readability.py`, `verify_math_units.py` all exit 0
  on this tree; `python -m pytest tests/test_input_expander.py
  tests/test_input_expander_dynamic.py tests/test_reviewed_name_foldback.py`
  passes.
- Cross-ROM: all 10 stock ROMs in `submodules/.../Stock_ROMs/` carry
  byte-identical `0x70ac`/`0x6744`/`0x7188`/`0x71ea` bodies — same addresses in
  60E0E500, 60E0E700_N3YLEE, 60E0FB00, 60E0FC00, 60E15120_N3J1E, relocated +0x24
  in 60E1B900, 60E1C500_N3J6EB, 60E1D400, 60E32000_N3M5E, 60E32000_N3N5EB —
  [`cross_rom_check.txt`](../investigations/60E15120_N3J1E/reviews/input_expander/cross_rom_check.txt).

### 4.6 Limits

- **Channel 0 (`0xffff9ecc`) has no firmware consumer** in this ROM, and the
  raw copies `0xffff9edc/edd/ede` are touched only by the pollers; the dwords
  `0xffff9ed4`/`0xffff9ed0` are zeroed by `0x6744` and read in the `0x6796`
  tail — purpose unknown (candidate labels only).
- **Vehicle-side meaning of the other expander bits is unidentified**: ch1
  bits 0/1/3/5/6 and ch2 bit 2 map to `0xffffb53b` / the diag block /
  `0xffffbf3d` / `0xffffbf9c` / `0xffffc637`, but which physical switch drives
  each needs the expander chip's input wiring — board routing (discrepancy D2).
  Only terminal 2E (oil pressure switch, ch1 bit7) is cited from the pinout;
  the package-pin ↔ connector-terminal hop is not traced.
- **`0x2bb7c` contains latent branches**: after `jsr 0x70ac` the `r4==1`
  tests at `0x2bbb2`/`0x2bbd8` always fail (`0x70ac` leaves r4 = `0xff`), so
  the `0xffffbc18`-vs-625 path is unreachable as written; observed behavior is
  recorded, not "fixed" (label-ladder rule: no silent corrections of ROM
  behavior).
- **Poll rate** is scheduler-credit paced on the crank-angle tick; a
  per-sector count for `0x6744` specifically was not derived.
- The expander chip's part number / protocol document is not in the repo; the
  `0xff`-command + per-channel response model is inferred from `0x70ac`/`0x71ea`
  and the PH14/PH15 select lines.
- No hardware execution was performed; nothing here flashes a vehicle.

### 4.7 Related reports

- Key-on / power-state logic and the PFDR latch consumers:
  [`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md)
  (documents the `0x70ac` misnomer and the transport at §4)
- A/C request switch consumer of ch1 bit 2:
  [`ac_compressor_clutch_report.md`](ac_compressor_clutch_report.md)
- Task table, tick sources and scheduling:
  [`os_scheduler_can_ivt_report.md`](../investigations/60E15120_N3J1E/os_scheduler_can_ivt_report.md),
  [`os_scheduling_deep_dive_report.md`](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md)
- CAN 0x420 framing and arbitration:
  [`can_mailbox_config_report.md`](../investigations/60E15120_N3J1E/can_mailbox_config_report.md),
  [`dsc_can_arbitration_report.md`](../investigations/60E15120_N3J1E/dsc_can_arbitration_report.md)
- A/D converter inputs (the other external-input family):
  [`sensor_acquisition_report.md`](sensor_acquisition_report.md)
- Pinout (terminal 2E = oil pressure switch):
  [`mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md)
