# Power management (watchdogs + main relay / power latch) — subsystem report

| Date | What changed | Version |
|------|--------------|---------|
| 2026-12-05 | Initial report | 1 |
| 2026-12-06 | Hardware diagram: backup feed shown at connector terminal 5J instead of a KAM supply pin (the SH7055 has no separate keep-alive pin) | 2 |

**Applicable ROMs** — the behavior described here is **assumed identical across
all ROM bins until proven otherwise**; a row documents any per-ROM difference
(also detailed in [`docs/investigations/<rom-id>/`](../investigations/README.md),
never re-derived here). List only ROMs actually investigated for this subsystem
(the reference ROM always present):

| ROM | ROM specifics | Short one-line description |
|-----|---------------|----------------------------|
| [`60E15120_N3J1E`](../investigations/60E15120_N3J1E/README.md) | reference ROM — all `0x` addresses in this report are from this bin; `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (512 KiB, SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`), untouched | Internal WDT run as a polled interval timer + PB15 external-watchdog heartbeat + PD11 main-relay hold and key-off power-down |

All content in this report is from static analysis of the canonical export
([`reverse-engineered/decompiled/`](../../reverse-engineered/decompiled/60E15120_N3J1E/)),
the disassembly and the raw ROM bytes, plus the SH7055 hardware manual
([`docs/references/Sh7055h.pdf`](../references/Sh7055h.pdf)); the watchdog
service, heartbeat and trap paths were additionally exercised dynamically in
the SH-2E emulator (§4.5).

## 1. Introduction — what this subsystem is and does

The PCM keeps itself alive and controls its own supply through three
cooperating mechanisms:

- **Internal watchdog (SH7055 WDT).** The on-chip watchdog timer is configured
  at every reset as an *interval timer* (TCSR 0x3c: WT/IT=0, TME=1, CKS=4 →
  TCNT overflow every 3.3 ms at φ = 40 MHz, per `Sh7055h.pdf` §13.2.2). The
  firmware never uses the interrupt: it polls the OVF flag and services it
  itself (keyed write 0xa53c to TCSR 0xffffec10). If the interval interrupt
  (ITI, vector 224) ever fired, the handler is a deliberate fatal halt. The
  WDT overflow flag also doubles as the reset-cause signal: a boot that finds
  OVF set takes the *warm* reset path.
- **External watchdog heartbeat (PB15).** Every OVF service toggles port B
  bit 15 (PBDR_W 0xfffff738 bit 0x8000); long blocking operations (E2RAM/flash
  writes, the key-off wait) additionally emit a set–wait–clear pulse on the
  same pin via `external_wdt_heartbeat_pulse` (0xa850). PB15 is a plain GPIO
  output (PBIOR bit 15, PBCRH bits[15:14]=00) and is the firmware-level
  keep-alive for an external watchdog/power-hold chip; the chip-side routing
  is board-level and not traced here (discrepancy D2).
- **Main relay / power latch (PD11).** Port D bit 11 (PDDR_W 0xfffff746 bit
  0x800) is driven by `relay_hold_output_pd11` (0x251d0) with the *inverse* of
  the `shutdown_allowed` flag (0xffffccc1): the pin is held high while the
  PCM wants to stay powered. At key-off the shutdown state machine
  (0x252c2) counts down, saves state to E2RAM, then `shutdown_wait_key_pin_then_halt`
  (0x9ea2) clears the PFDR bit-3 output, keeps pulsing the external watchdog
  while the key pin is low, and halts; on the recovery path the internal WDT is
  disabled
  (0x5024 via the 0x4c80 quiesce) before the final halt.

Key numbers: TCSR service value 0xa53c (clear OVF, keep interval mode running);
disable value 0xa518 (TME=0); main-loop OVF-counter thresholds 0x2e (drop
immobilizer auth) and 0x5f6 (fatal exception) at 0x1378; key-off shutdown
timeout 0x36ee8 slow-task ticks (ROM u32 at 0x74940).

## 2. How it works, step by step

### 2.1 Hardware setup

```text
Battery +12 V ──► main relay coil ──► switched +12 V feed to PCM (terminals 5AC/5AF, B/L)
                 ▲
                 │ held by PCM output PD11 (PDDR_W 0xfffff746 bit 0x800, 0x251d0)
                 │ candidate connector terminal 4E "Main relay control" (G/Y) — board routing, not traced (D2)
Backup feed ─────────────► PCM standby power via connector terminal 5J "Backup power supply (KAM)"
                           (pinout series 1); keeps 0xffffdffc warm-boot magic across key-off.
                           The SH7055 has no separate keep-alive pin — retention follows from the
                           PCM feed staying live, not from a firmware-controlled MCU pin.

PCM pin PB15 (PBDR_W 0xfffff738 bit 0x8000, GPIO output) ──► external watchdog / power-hold chip
                 ▲ toggled on every internal-WDT OVF service (0x31c/0x11cc), pulsed by 0xa850
                 │ chip-side routing unverified (design doc §5.6; D2)

SH7055 internal WDT: TCSR 0xffffec10 / TCNT 0xffffec11 / RSTCSR 0xffffec12 — on-chip, no pin
                 ITI (vec 224, IVT slot 0x7ffd0) masked at IPRL bits[7:4]=0; OVF flag polled
```

Firmware-level paths (port bits, register writes) are distinguished from pin
routing: the package-pin → connector-terminal hop (PD11 → 4E, PB15 → external
chip) is board routing and remains unresolved in this repo (§4.6).

### 2.2 Structured overview — components and execution order

```mermaid
flowchart TD
    R["reset: 0x4e0 reset_handler_warm_cold_select"] --> K["0x572 wdt_keyed_reset:<br/>RSTCSR=0x5a1f, TCNT=0 (keyed 0x5a00), TCSR=0xa53c (interval mode)"]
    R --> W["0x5b0 wdt_overflow_reset_check(7):<br/>reset_cause 0xffffdfa8 = 0x624(); OVF count via 0x31c — any OVF ⇒ warm entry"]
    M["main_application_loop 0x1378 (warm path)"] --> S["0x11cc each iteration:<br/>TCSR OVF? ⇒ keyed 0xa53c clear + PB15 toggle + counter 0xffffdfa0++ (sat 0xffff)"]
    S --> T1{"counter ≥ 0x2e with immo auth"}
    T1 -->|yes| D1["drop auth, clear counter (0x11c4)"]
    S --> T2{"counter ≥ 0x5f6 without auth"}
    T2 -->|yes| X["0x16dc ref_handleException_(0)"]
    B["boot paths 0x11a / 0x6c8"] --> S31["0x31c: OVF ⇒ clear + PB15 toggle"]
    L["long writes: 0x60c8, 0xb99c, 0xd2f6, 0xd518, 0x9ea2"] --> P["0xa850 external_wdt_heartbeat_pulse:<br/>PB15 set, wait, clear, wait"]
    I["init 0x1102a → 0x22f54; slow task 0x1150e → 0x22f86"] --> PD["0x251d0 relay_hold_output_pd11:<br/>PD11 = NOT shutdown_allowed 0xffffccc1 (set by 0x48cc0, evaluated by 0x487d6)"]
    KO["key-off: 0x252c2 state machine (timeout ROM 0x74940 = 0x36ee8)"] --> H["0x9ea2: clear PFDR bit 3, pulse PB15 while key low, halt"]
    H --> Q["0x9e68 recovery finalize → 0x4c80 quiesce → 0x5024 wdt_disable (TME=0) + 0x4dee UBC disabled; 0x9e68 also zeroes the IPRs (0x4cf0)"]
    V["WDT ITI vec 224, IVT slot 0x7ffd0 (masked, IPRL bits[7:4]=0)"] --> F["0x3220 → 0x5ec8 → 0x5348 fatal trap (deliberate halt)"]
```

### 2.3 Internal WDT configuration (keyed writes)

The SH7055 WDT registers are keyed word-writes (`Sh7055h.pdf` §13.2.4): TCNT
and TCSR share the write address 0xffffec10 — upper byte 0x5A selects TCNT,
0xA5 selects TCSR; RSTCSR at 0xffffec12 takes 0x5A (RSTE/RSTS bits) or
0xA5+0x00 (clear WOVF). `wdt_keyed_reset` (0x572, and its warm-path duplicate
0x1364 called from 0x1038) writes RSTCSR=0x5a1f (RSTE=0 — overflow does *not*
reset the chip internally), reloads TCNT=0 via the 0x5a00 word, then in the
`rts` delay slot stores the low word of a long pool as a word write to TCSR
(0xa53c): OVF cleared, WT/IT=0 (interval timer mode), TME=1, CKS=100 (φ/512 →
3.3 ms overflow at φ=40 MHz). `wdt_disable`
(0x5024) writes TCSR=0xa518, i.e. TME=0 — timer stopped; it is called from
the shutdown quiesce 0x4c80. The IPR app defaults are written by
`ref_setRegisters` (0x4d2e, IPR block 0x4d9e–0x4de8), which sets IPRL=0x9909,
leaving the WDT ITI priority (IPRL bits[7:4]) at 0 — the ITI is masked. The
adjacent `ubc_setup_disable` (0x4dee) does not touch the IPRs: it programs the
user break controller (UBAR/UBAMR = 0x7fffffff, UBBR = 0xe8, UBCR = 0) and is
called from the shutdown quiesce 0x4c80. `interrupt_priorities_zero_all`
(0x4cf0, called from 0x9e68) zeroes all IPRs on the finalize path.

### 2.4 WDT service by polling, and the main-loop thresholds

`service_wdt_overflow_and_toggle_pb15` (0x31c) reads TCSR, tests OVF (bit
0x80); if set it keyed-writes 0xa53c (clear OVF, keep running) and XORs PBDR_W
with 0x8000 — toggling PB15. Callers: 0x11a, 0x5b0 (reset-cause scan),
0x6c8 (cold entry). `service_wdt_overflow_toggle_pb15_and_count` (0x11cc) does
the same plus a saturating u16 increment of the OVF-event counter at
0xffffdfa0, returned in the delay slot. Its only caller is the warm-path main
loop `main_application_loop` (0x1378), which calls it once per iteration and
acts on the returned counter: ≥ 0x2e while the immobilizer-authenticated flag
is set → drop auth and clear the counter (0x11c4); ≥ 0x5f6 otherwise →
`ref_handleException_` (0x16dc). The counter is also the cell 0xffffdfa0 that
serves as the initial stack pointer (u32 @ROM 0x4) and is read as an
immobilizer diag bit by 0x16b20 — one cell, three roles (§4.6).

### 2.5 WDT ITI vector and fatal trap (corrected attribution)

The runtime IVT lives at VBR=0x7fc50 (ldc at 0xd206). Per `Sh7055h.pdf` table
7.3, WDT ITI is vector 224 → IVT offset 0x380 → ROM slot 0x7ffd0 = 0x3220 →
trampoline 0x3220 → context save 0x3238 → `wdt_iti_fatal_trap_vec_0xe0`
(0x5ec8): `bra 0x5348` with r4=0xe0, i.e. `fatal_interrupt_trap(224)` —
mask SR 0xe0, report, halt loop. Offset 0x358 (vec 214, slot 0x7ffa8 = 0x30b8
→ 0x5e0c `fatal_trap_vec_0xd6`) is SCI3 TXI3 per the same table, also a fatal
trap in this firmware. Because IPRL keeps the ITI masked, overflow is
flag-only; the ITI handler exists as a deliberate halt if the mask is ever
raised. (Earlier docs attributed 0x7ffa8 to the WDT ITI — corrected, §4.3.)

### 2.6 External watchdog heartbeat (PB15)

`external_wdt_heartbeat_pulse` (0xa850) runs under SR mask 0xe0: PBDR_W |=
0x8000, busy-wait 0x96×8 (0x239c), PBDR_W &= 0x7fff, busy-wait, restore SR — a
single set–wait–clear pulse. Callers: the sensor poll 0x60c8
(`ref_getSensorStuff__`), the key-off wait loop 0x9ea2, and the E2RAM/flash
block-write helpers 0xb99c (← 0x235c8 ← 0x23740) and 0xd2f6 (← 0x46e08 ←
0x38a18), plus the shutdown RAM swap 0xd518. On top of these pulses, every
OVF service in 0x31c/0x11cc toggles PB15. Port setup: PBIOR_W=0xf484 (bit 15
output) and PBCRH_W=0x1450 (bits[15:14]=00 → GPIO) in 0x50aa/0x51c8.

### 2.7 Main relay / power latch (PD11)

`relay_hold_output_pd11` (0x251d0) computes `relay_hold_flag` 0xffffb574 =
(`shutdown_allowed` 0xffffccc1 != 1) and, under SR mask 0xe0, drives PDDR_W
(0xfffff746) bit 0x800 to that value via the bit helper 0x4bbc — PD11 high
while shutdown is not allowed, i.e. the relay-hold / power-latch output. It
is called from the init batch 0x22f54 (← start-up fan-out 0x1102a) and from
the slow-task step 0x22f86 (← 0x1150e), which also evaluates
`shutdown_allowed_flag` (0x48cc0) from the key-on flag, battery-voltage sanity
(0x48d70) and `engine_stop_conditions_eval` (0x487d6). Port setup: PDIOR_W =
0x29ff (bit 11 output), PDCRH_W/PDCRL_W = 0 (GPIO) in 0x50aa/0x51c8.

### 2.8 Key-off power-down and halt

When the key-on flag (0xffffaa68) drops, `key_off_shutdown_state_machine`
(0x252c2, stepped from slow task 0x11534 via 0x253e8) counts in 0xffffb57c;
after the timeout (u32 @ROM 0x74940 = 0x36ee8 ticks) or the early condition it
sets the E2RAM-shadow flag 0xffff8104 and jumps to
`shutdown_wait_key_pin_then_halt` (0x9ea2): PFDR bit 3 cleared, then a loop
that pulses the external watchdog (0xa850) while PFDR bit 0 (key pin) is low
and halts with interrupts masked once it goes high. On the recovery path
`recovery_finalize_set_pf3_halt` (0x9e68) runs `shutdown_peripheral_quiesce`
(0x4c80: `ubc_setup_disable` 0x4dee, then 0x5024 `wdt_disable`, port setup
0x50aa, flash call 0x527e), zeroes all interrupt priorities (0x4cf0, called at
0x9e94), sets PFDR bit 3 and halts. The key-on input path and the state-machine detail are in
[`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md).

### 2.9 Reset-cause / warm-cold split (watchdog's role)

`reset_handler_warm_cold_select` (0x4e0) calls `wdt_overflow_reset_check`
(0x5b0) with r4=7: seven iterations storing `boot_clean_marker_check` (0x624:
byte 0xffffdfec == 0x55) into `reset_cause` 0xffffdfa8, dispatching the ring
(0x364/0x3e0/0x3b0/0x636), and counting TCSR OVF events via 0x31c. Any OVF —
or the retained magic 0x5aa5a55a at 0xffffdffc — selects the warm entry
(u32 @ROM 0x1000 = 0x1298); otherwise the cold entry 0x6c8. So a watchdog
overflow at boot is treated as a warm (RAM-retained) reset.

## 3. Technical pseudocode

```python
# --- internal WDT config at every reset (0x4e0 -> 0x572; warm: 0x1038 -> 0x1364) ---
wdt_keyed_reset():                       # 0x572 / 0x1364
    RSTCSR_W 0xffffec12 = 0x5a1f         # keyed: RSTE=0, RSTS=0 (no internal reset on overflow)
    word 0xffffec10 = 0x5a00             # key 0x5A -> TCNT = 0 (reload counter)
    word 0xffffec10 = 0xa53c             # key 0xA5 -> TCSR = 0x3c: OVF=0, WT/IT=0 (interval
                                         #   timer mode), TME=1, CKS=100 (phi/512, 3.3 ms @40 MHz)

wdt_disable():                           # 0x5024, from 0x4c80 quiesce
    RSTCSR_W = 0x5a1f
    word 0xffffec10 = 0xa518             # TCSR = 0x18: TME=0, timer stopped

# --- polled service (boot paths 0x11a/0x5b0/0x6c8 -> 0x31c; main loop 0x1378 -> 0x11cc) ---
service_wdt_overflow_and_toggle_pb15():  # 0x31c
    tcsr = byte 0xffffec10
    if tcsr & 0x80:                      # OVF
        word 0xffffec10 = 0xa53c         # keyed clear of OVF, keep running
        PBDR_W 0xfffff738 ^= 0x8000      # toggle PB15 (external watchdog heartbeat)
    return tcsr

service_wdt_overflow_toggle_pb15_and_count():   # 0x11cc
    tcsr = byte 0xffffec10
    if tcsr & 0x80:
        word 0xffffec10 = 0xa53c
        PBDR_W ^= 0x8000
        if u16@0xffffdfa0 < 0xffff: u16@0xffffdfa0 += 1     # saturating OVF event counter
    return u16@0xffffdfa0                # via rts delay slot

main_application_loop():                 # 0x1378, warm path, entered from 0x1038
    0x11c4()                             # clear OVF counter at entry
    loop:
        n = service_wdt_overflow_toggle_pb15_and_count()    # 0x11cc each iteration
        if immo_auth_flag and n >= 0x2e:  drop auth; 0x11c4()  # clear counter
        elif not immo_auth_flag and n >= 0x5f6: ref_handleException_(0)   # 0x16dc
        ...                               # dispatch on byte 0xffffd3f0, immo handshake

# --- external watchdog pulse (long blocking ops + key-off wait) ---
external_wdt_heartbeat_pulse():          # 0xa850; callers 0x60c8, 0x9ea2, 0xb99c, 0xd2f6, 0xd518
    SR = mask 0xe0
    PBDR_W |= 0x8000; busy_wait(0x96*8)   # 0x239c
    PBDR_W &= 0x7fff; busy_wait(0x96*8)
    restore SR

# --- WDT ITI (masked) ---
# IVT slot 0x7ffd0 (VBR 0x7fc50 + 0x380, vec 224) = 0x3220 -> 0x3238 -> 0x5ec8:
#   bra fatal_interrupt_trap(0xe0)  # 0x5348: SR mask 0xe0, report 0xa330, halt loop
# IPRL = 0x9909 (0x4d2e ref_setRegisters) -> WDT ITI priority bits[7:4] = 0 (masked)

# --- main relay / power latch ---
relay_hold_output_pd11():                # 0x251d0; callers 0x22f54 (init), 0x22f86 (slow task)
    0xffffb574 = (0xffffccc1 != 1)       # shutdown_allowed set by 0x48cc0, evaluated by 0x487d6
    under SR mask 0xe0: PDDR_W 0xfffff746 bit 0x800 = (0xffffb574 == 1)   # via 0x4bbc

# --- key-off power-down ---
key_off_shutdown_state_machine():        # 0x252c2 <- 0x253e8 <- slow task 0x11534
    ... after timeout u32@ROM 0x74940 (0x36ee8) or early condition:
    0xffff8104 = 1; shutdown_wait_key_pin_then_halt()     # 0x9ea2

shutdown_wait_key_pin_then_halt():       # 0x9ea2
    PFDR_W bit 3 = 0
    while (PFDR_W & 1) == 0: external_wdt_heartbeat_pulse()   # 0xa850
    halt masked                          # 0x9efe

shutdown_peripheral_quiesce():           # 0x4c80
    ubc_setup_disable()                  # 0x4dee
    wdt_disable()                        # 0x5024
    port setup 0x50aa; flash call 0x527e; ...

recovery_finalize_set_pf3_halt():        # 0x9e68
    shutdown_peripheral_quiesce()        # 0x4c80
    interrupt_priorities_zero_all()      # 0x4cf0 (called at 0x9e94)
    PFDR_W bit 3 = 1
    halt
```

## 4. Proof — evidence and validation

### 4.1 Memory map

**Functions (ROM addresses)**

| Address | Name | Role |
|---|---|---|
| 0x0000031c | `service_wdt_overflow_and_toggle_pb15` | OVF ⇒ keyed 0xa53c clear + PB15 toggle; callers 0x11a/0x5b0/0x6c8 |
| 0x000011cc | `service_wdt_overflow_toggle_pb15_and_count` | same + OVF counter 0xffffdfa0++, returns it; caller 0x1378 |
| 0x00000572 | `wdt_keyed_reset` | RSTCSR=0x5a1f, TCNT=0 (keyed 0x5a00), TCSR=0xa53c; caller 0x4e0 |
| 0x00001364 | `ref_resetWatchdog_00001364` | structural duplicate of 0x572 (warm path); caller 0x1038 |
| 0x00005024 | `wdt_disable` | TCSR=0xa518 (TME=0); caller 0x4c80 |
| 0x000005b0 | `wdt_overflow_reset_check` | reset-cause scan + OVF count, called from 0x4e0 with r4=7 |
| 0x00000624 | `boot_clean_marker_check` | returns 0xffffdfec == 0x55 |
| 0x00000364 | `candidate_reset_cause_dispatch` | ring dispatch on reset_cause 0xffffdfa8 |
| 0x00001378 | `main_application_loop` | warm main loop; WDT service + thresholds 0x2e/0x5f6 per iteration |
| 0x000011c4 | `candidate_immo_diag_bit_clear` | clears counter 0xffffdfa0 |
| 0x00005ec8 | `wdt_iti_fatal_trap_vec_0xe0` | IVT vec 224 handler: bra 0x5348 with r4=0xe0 |
| 0x00005e0c | `fatal_trap_vec_0xd6` | IVT vec 214 (SCI3 TXI3) handler: bra 0x5348 with r4=0xd6 |
| 0x00005348 | `fatal_interrupt_trap` | SR mask 0xe0, report 0xa330, halt loop |
| 0x00003238 | `interrupt_entry_save_context` | common ISR context save |
| 0x0000a850 | `external_wdt_heartbeat_pulse` | PB15 set–wait–clear pulse; callers 0x60c8/0x9ea2/0xb99c/0xd2f6/0xd518 |
| 0x000251d0 | `relay_hold_output_pd11` | PDDR bit 0x800 = NOT shutdown_allowed; callers 0x22f54/0x22f86 |
| 0x00022f54 | `candidate_power_latch_init_batch` | init batch incl. first PD11 drive; caller 0x1102a |
| 0x00022f86 | `dbw_control_batch` | slow step: 0x487d6, 0x48cc0, 0x251d0; caller 0x1150e |
| 0x00048cc0 | `shutdown_allowed_flag` | computes 0xffffccc1 |
| 0x000487d6 | `engine_stop_conditions_eval` | rpm/voltage/coolant/E2 shutdown conditions |
| 0x000252c2 | `key_off_shutdown_state_machine` | key-off states → 0x9ea2 |
| 0x00009ea2 | `shutdown_wait_key_pin_then_halt` | clears PFDR bit 3, pulses PB15 while the key pin is low, then halts |
| 0x00009e68 | `recovery_finalize_set_pf3_halt` | 0x4c80 quiesce, PF3=1, halt |
| 0x00004c80 | `shutdown_peripheral_quiesce` | incl. 0x5024 wdt_disable, 0x50aa port setup; caller 0x9e68 |
| 0x00004cf0 | `interrupt_priorities_zero_all` | IPRA–IPRL = 0; called at 0x9e94 |
| 0x00004d2e | `ref_setRegisters` | IPR app defaults (IPR block 0x4d9e–0x4de8), IPRL = 0x9909, ICR = 0xff |
| 0x00004dee | `ubc_setup_disable` | UBC shutdown: UBAR/UBAMR = 0x7fffffff, UBBR = 0xe8, UBCR = 0 (disabled); called from 0x4c80 |
| 0x000050aa | `candidate_gpio_port_direction_setup` | PBIOR=0xf484, PDIOR=0x29ff, PBCRH=0x1450, PDCRH=0 |
| 0x000051c8 | `candidate_gpio_port_control_setup` | port control regs for running config; caller 0x4d2e |
| 0x00004d2e | `ref_setRegisters` | peripheral init incl. IPRL=0x9909 (calls 0x51c8) |
| 0x00004e0 | `reset_handler_warm_cold_select` | warm/cold split; calls 0x572, 0x5b0(7) |
| 0x00001038 | `warm_reset_dispatcher` | warm dispatch; calls 0x1364, enters 0x1378 |
| 0x000006c8 | `cold_entry_ring_dispatch_loop` | cold entry; services WDT via 0x31c |
| 0x000060c8 | `ref_getSensorStuff__` | sensor poll; pulses 0xa850 |
| 0x0000d518 | `shutdown_ram_swap_semaphore_mark` | shutdown RAM swap; pulses 0xa850 |

**ROM data / entry points**

| Address | Contents |
|---|---|
| 0x0007fc50 | runtime IVT base (VBR, set by ldc at 0xd206; pool 0xd2c0) |
| 0x0007ffd0 | IVT slot vec 224 (offset 0x380) = u32 0x3220 — WDT ITI → 0x3220 → 0x5ec8 fatal trap |
| 0x0007ffa8 | IVT slot vec 214 (offset 0x358) = u32 0x30b8 — SCI3 TXI3 → 0x30b8 → 0x5e0c fatal trap |
| 0x00003220 | WDT ITI trampoline (jsr 0x3238, jmp 0x5ec8) |
| 0x000030b8 | vec-214 trampoline (jsr 0x3238, jmp 0x5e0c) |
| 0x0000d2c0 | pool long = 0x7fc50 (VBR value) |
| 0x00074940 | u32 key-off shutdown timeout = 0x36ee8 slow-task ticks |

**RAM cells**

| Address | Name | Meaning |
|---|---|---|
| 0xffffdfa0 | `immo_diag_bit` | multi-role: initial SP (u32 @ROM 0x4), u16 OVF event counter (0x11cc), immo diag bit (0x16b20) |
| 0xffffdfec | `boot_clean_marker` | 0x55 = previous boot completed ring dispatch cleanly (0x624/0x450) |
| 0xffffdfa8 | `reset_cause` | reset-cause selector (0x5b0/0x364, written by 0x4e0 param≠0) |
| 0xffffb574 | `relay_hold_flag` | = NOT shutdown_allowed; drives PD11 (0x251d0) |
| 0xffffccc1 | `shutdown_allowed` | shutdown-allowed flag (0x48cc0) |
| 0xffffb57a / 0xffffb57c | `key_off_state` / `key_off_timer` | key-off state machine (0x252c2) |

**Peripheral registers (I/O window)**

| Address | Register | Use here |
|---|---|---|
| 0xffffec10 | `WDT_TCSR[RW]_B` | TCSR; OVF bit 0x80 polled; keyed 0xa53c/0xa518 writes (0x5a00 key → TCNT) |
| 0xffffec11 | `WDT_TCNT_B` | TCNT counter (read); written via the 0x5a-keyed word at 0xffffec10 |
| 0xffffec12 | `WDT_RSTCSR[W]_B` | RSTCSR; 0x5a1f writes (RSTE=0) |
| 0xffffed16 | `IPRL_W` | IPRL=0x9909 → WDT ITI priority bits[7:4]=0 (masked) |
| 0xfffff730 | `PBIOR_W` | PB15 direction (bit15 output) |
| 0xfffff732 | `PBCRH_W` | PB15 control bits[15:14]=00 → GPIO (value 0x1450) |
| 0xfffff738 | `PBDR_W` | PB15 data bit 0x8000 — external-watchdog heartbeat |
| 0xfffff740 | `PDIOR_W` | PD11 direction (bit11 output; value 0x29ff) |
| 0xfffff742 | `PDCRH_W` | PD11 control = 0 → GPIO |
| 0xfffff746 | `PDDR_W` | PD11 data bit 0x800 — main-relay hold output |

### 4.2 Labeling applied

- 10 new function aliases + 1 RAM alias appended to
  [`accepted_function_aliases.tsv`](../investigations/60E15120_N3J1E/labeling/source_review/accepted_function_aliases.tsv)
  / `accepted_ram_aliases.tsv` by the idempotent, re-runnable
  `utilities/scripts/rx8-pcm-pipeline/review_power_management_labels.py`,
  wired into `rebuild.sh` after the ignition step; medium-confidence rows carry
  the `candidate_` prefix in the export.
- Three entries corrected in place: 0x5e0c renamed `wdt_iti_fatal_trap` →
  `fatal_trap_vec_0xd6` (vector attribution), 0x4dee renamed →
  `ubc_setup_disable` (peripheral attribution), and the 0x572 evidence
  corrected (the 0x5a00 word is a TCNT reload, not a TCSR write).
- Label record: `data/labels/60E15120_N3J1E/power_management_labels.json`.
- Fold-back: the names were carried into the decompiled export
  (`functions/`, `firmware_decompiled.c`, `named/firmware_named.c`,
  `function_index.tsv`, `callgraph.tsv`, `symbols.tsv`,
  `integrated_names.json`) via `annotate_source_review.py` →
  `integrate_reviewed_names.py` → `refine_comment_merge.py`;
  `tests/test_reviewed_name_foldback.py` re-runs that chain and requires the
  committed export back unchanged.
- `os_scheduling_labels.json` 0x5e0c entry corrected to `fatal_trap_vec_0xd6`.

### 4.3 Corrections

1. **WDT ITI vector attribution.** Earlier docs ([`docs/learnings.md`](../learnings.md),
   [`docs/architecture/flash-memory-layout.md`](../architecture/flash-memory-layout.md),
   [`os_scheduler_can_ivt_report.md`](../investigations/60E15120_N3J1E/os_scheduler_can_ivt_report.md),
   [`os_scheduling_deep_dive_report.md`](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md))
   called IVT slot 0x7ffa8
   (offset 0x358, vec 214) the "WDT ITI". Per `Sh7055h.pdf` table 7.3, vec 214
   is SCI3 TXI3; the WDT ITI is vec 224 at offset 0x380 (slot 0x7ffd0 → 0x3220
   → 0x5ec8, trap param 0xe0). Both slots are deliberate fatal traps, so
   behavior is unchanged; all four docs and `os_scheduling_labels.json` carry
   the corrected attribution. The HCAN0 RM0 slot is 0x7ffc8 (vec 222), not
   0x7ffa0 — also fixed in [`docs/learnings.md`](../learnings.md).
2. **0x5a00 keyed write.** [`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md)
   described `wdt_keyed_reset` 0x572 as writing "TCSR = 0x5a00"; per
   `Sh7055h.pdf` §13.2.4 the 0x5A upper key selects TCNT (reload to 0), and
   only the following 0xa53c writes TCSR. Corrected in the source-review TSV
   (0x572 evidence), the export comments,
   `data/labels/60E15120_N3J1E/ignition_power_state_labels.json` (via its generator),
   [`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md)
   and [`reviews/ignition_power_state/README.md`](../investigations/60E15120_N3J1E/reviews/ignition_power_state/README.md).
3. **0x4dee peripheral attribution.** The label `interrupt_priorities_app_default`
   did not match the body: the 24 bytes at 0x4dee write
   0xffffec00/0xffffec04 (UBARH/UBAMRH+UBARL/UBAMRL) from the long pool
   0x4e68 = 0x7fffffff, 0xffffec08 (UBBR) = 0xe8 from the word pool 0x4e4a, and
   0xffffec0a (UBCR) = 0 — the user break controller, disabled. The IPR app
   defaults (IPRL = 0x9909) are written by the adjacent
   `ref_setRegisters` 0x4d2e. 0x4dee is now `ubc_setup_disable`, and its thunk
   0x4e06 `jump_to_ubc_setup_disable`; corrected in the source-review TSVs, the
   export and this report's memory map.

### 4.4 Files

| Artifact | Path |
|---|---|
| Review evidence + notes + validation | [`docs/investigations/60E15120_N3J1E/reviews/power_management/](../investigations/60E15120_N3J1E/reviews/power_management/README.md) |
| Raw-bin re-verify log (89 checks) | [`reviews/power_management/rawbin_reverify_log.txt`](../investigations/60E15120_N3J1E/reviews/power_management/rawbin_reverify_log.txt), generator `utilities/scripts/rx8-pcm-pipeline/verify_power_management_chain.py` |
| Label record (JSON) | `data/labels/60E15120_N3J1E/power_management_labels.json` |
| Label generator (idempotent, in `rebuild.sh`) | `utilities/scripts/rx8-pcm-pipeline/review_power_management_labels.py` |
| Static tests | `tests/test_power_management.py` (22 tests) |
| Dynamic emulator tests | `tests/test_power_management_dynamic.py` (8 tests) |
| Hardware reference | [`docs/references/Sh7055h.pdf`](../references/Sh7055h.pdf) §13 (WDT), table 7.3 (vectors) |
| Pinout (terminals) | [`docs/architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md) |

### 4.5 Validation

- ROM SHA-256 `a7cd953c…f264f1` verified by `validate_export.py` (pass) and
  re-filled `data/labels/60E15120_N3J1E/validation.json`.
- `verify_power_management_chain.py` — 89/89 raw-ROM checks pass
  (pool words, instruction bytes, IVT slots, symbols).
- `python -m pytest tests/test_power_management.py tests/test_power_management_dynamic.py`
  — 30 passed. Dynamic: boot logs PB15 heartbeat toggles; 0x31c clears OVF and
  toggles PB15 only when OVF is set; 0x11cc increments/saturates the counter
  0xffffdfa0 and returns it; 0x11c4 clears it; 0x5024 reads back TCSR=0x18;
  0x572/0x1364 re-key TCSR=0x3c; 0xa850 pulses PB15 high→low; 0x5ec8 reaches
  `fatal_interrupt_trap` 0x5348 with r4=0xe0.
- `validate_reports.py` (this report's memory map machine-checked),
  `verify_claims.py`, `verify_readability.py`, `verify_math_units.py`,
  `tests/test_reviewed_name_foldback.py`, `tests/test_label_artifact_consistency.py`
  — all pass on this tree.

### 4.6 Limits

- PB15 → external watchdog chip → power-cut routing and the PD11 → terminal
  4E hop are board-level, unverified (design doc §5.6 note; discrepancy D2).
  The firmware establishes only the port bits and their values. The backup
  feed is the pinout's connector terminal 5J ("Backup power supply (KAM)",
  [`mazda-rx-8-pcm-pinout-series-1.md`](../architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md)),
  not an MCU pin: the SH7055 exposes no separate keep-alive pin, and the
  terminal ↔ board-feed hop is not traced here.
- Wall-clock periods are computed at φ=40 MHz (the manual's table value); the
  PCM's φ is not pinned in this repo, and emulator cycles are not real time, so
  the 3.3 ms OVF interval and the 0x2e/0x5f6 counter thresholds are unmeasured
  in real seconds.
- 0xffffdfa0 is a shared cell (initial SP / OVF counter / immo diag bit); it
  keeps the existing `immo_diag_bit` alias owned by the immobilizer subsystem.
- 0x1364 (warm-path duplicate of 0x572) is deliberately not aliased: its export
  file stem `ref_resetWatchdog_` is shared with 0x572 and would cross-rename
  0x572's body. Tracked as a code entry point in the labels JSON.
- Neighboring items mapped while tracing, out of scope here: the E2RAM/flash
  block-write helpers that pulse the heartbeat (0xb99c ← 0x235c8 ← 0x23740;
  0xd2f6 ← 0x46e08 ← 0x38a18) belong to the E2RAM/flash subsystems; PF3
  (0x9e68/0x9ea2) and the starter-relay output (terminal 5A) belong to the
  starting/cranking subsystem; the SCI0 input expander is covered by
  [`input_expander_report.md`](input_expander_report.md). No new ROADMAP items needed — those subsystems are covered.
- No hardware execution was performed; nothing here flashes a vehicle.

### 4.7 Related reports

- Key-on input, warm/cold entry selection, key-off state machine and relay
  conditions: [`ignition_power_state_report.md`](../investigations/60E15120_N3J1E/ignition_power_state_report.md)
- Boot chain, SBL and reset vectors: [`sbl_bootloader_report.md`](sbl_bootloader_report.md), [`os_scheduler_can_ivt_report.md`](../investigations/60E15120_N3J1E/os_scheduler_can_ivt_report.md), [`os_scheduling_deep_dive_report.md`](../investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md)
- E2RAM persistence (shutdown saves pulse the heartbeat):
  [`e2ram_nv_storage_report.md`](../investigations/60E15120_N3J1E/e2ram_nv_storage_report.md)
- Emulator WDT/GPIO model notes: [`docs/architecture/emulator-re-guide.md`](../architecture/emulator-re-guide.md), [`docs/learnings.md`](../learnings.md)
- Flash layout (IVT region 0x7fc50–0x7ffff): [`docs/architecture/flash-memory-layout.md`](../architecture/flash-memory-layout.md)
