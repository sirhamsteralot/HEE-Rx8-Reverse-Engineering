#!/usr/bin/env python3
"""Append reviewed power-management / watchdog / main-relay aliases to the curated TSVs (idempotent).

Runs after review_ignition_power_state_labels.py and before annotate_source_review.py
in scripts/rebuild.sh. Covers the internal SH7055 WDT (keyed config 0x572/0x1364,
poll service 0x31c/0x11cc, disable 0x5024, reset-cause check 0x5b0/0x624/0x364), the
WDT ITI vector (vec 224, IVT slot 0x7ffd0 -> 0x3220 -> 0x5ec8 fatal trap; CORRECTION:
the vec-214 slot 0x7ffa8 -> 0x30b8 -> 0x5e0c is SCI3 TXI3 per Sh7055h.pdf table 7.3, not
WDT ITI), the warm main loop 0x1378, the shutdown quiesce path 0x4c80/0x4cf0/0x4dee,
the port setup 0x50aa/0x51c8 (PB15 + PD11 as GPIO outputs), the relay-hold init batch
0x22f54, and the boot-clean marker 0xffffdfec. Also writes
metadata/power_management_labels.json.
"""

from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'source_review_power_management'


FUNCTIONS = [
    # address, alias, confidence, evidence
    # NOTE: 0x1364 (byte-identical duplicate of 0x572 wdt_keyed_reset, called from the
    # warm dispatcher 0x1038) is deliberately NOT given a function alias here: its export
    # file stem `ref_resetWatchdog_` is shared with 0x572, so an alias would cross-rename
    # 0x572's body. It is tracked as a code_entry_point below instead.
    ("00005024", "wdt_disable", "high",
     "Was ref_writeWatchdog_disable_: RSTCSR_W 0xffffec12 = 0x5a1f (pools 0x514e=0x5a1f, 0x5150=0xec12), rts delay slot stores the low word of long pool 0x51ac (0xa518) as a word write (mov.w r0,@r2) to 0xffffec10 (pool 0x5152=0xec10): TCSR 0x18 = TME=0, timer stopped (Sh7055h.pdf 13.2.2 bit 5). Caller 0x4c80 shutdown_peripheral_quiesce (callgraph 0x4c80->0x5024); 0x5032 is a 4-byte bra back to 0x5024."),
    ("00005ec8", "wdt_iti_fatal_trap_vec_0xe0", "high",
     "WDT ITI handler: IVT slot 0x7ffd0 (VBR 0x7fc50 set by ldc at 0xd206, pool 0xd2c0=0x7fc50; offset 0x380 = vec 224 = WDT ITI per Sh7055h.pdf table 7.3, IPRL bits 7-4) holds u32 0x3220 (ROM byte-verified); trampoline 0x3220 jsr long 0x3234=0x3238 (interrupt_entry_save_context) then jmp long 0x3230=0x5ec8; 6-byte body calls fatal_interrupt_trap(0xe0) = 0x5348 with param 224 - deliberate halt. WDT ITI priority is 0 (IPRL=0x9909, 0x4dee/0x4d2e) so it never fires while masked; OVF is serviced by polling (0x31c/0x11cc)."),
    ("00001378", "main_application_loop", "high",
     "Warm-path main loop (reached from 0x1038 warm_reset_dispatcher via pool 0x1082=0x1378; do-while(true) at 0x1454): entry jsr 0x11c4 (pool 0x1438=0x11c4, clears OVF counter 0xffffdfa0); each iteration at 0x1414 jsr 0x11cc (pool 0x1440=0x11cc = WDT service + PB15 toggle, returns u16 OVF counter); counter >= 0x2e (r9, mov #0x2e at 0x1382) while immo-auth flag r12 set -> jsr 0x11c4 clear + drop auth (0x1448 cmp/ge r9,r4, jsr @r13); counter >= 0x5f6 (r8 = pool 0x143a=0x5f6) otherwise -> jsr 0x16dc ref_handleException_(0) (pool 0x1442=0x16dc) at 0x1428; also dispatches on byte 0xffffd3f0 (pool 0x150a=0xd3f0) to handlers 0x170a..0x1e34."),
    ("00004c80", "shutdown_peripheral_quiesce", "high",
     "Shutdown quiesce, called from 0x9e68 recovery_finalize_set_pf3_halt (callgraph 0x9e68->0x4c80): jsr 0x5292, ICR_W=0xff, 0x4dee (ubc_setup_disable - UBC off), 0x4e0e, 0x4e6c, 0x4fd6, 0x5024 (wdt_disable - stops the internal WDT before halt), 0x5036, 0x503e, 0x505a, 0x5062, 0x50aa (gpio_port_direction_setup), 0x527e ref_callsFlash_."),
    ("00004cf0", "interrupt_priorities_zero_all", "high",
     "Zeroes all twelve IPR words: three pool bases (pools 0x4d28/0x4d2a/0x4d2c) with +6 stride writes cover 0xffffed00..0xffffed16 (symbols.tsv) - masks every IRQ/module interrupt. Called from 0x9e68: jsr @r2 at 0x9e94, long pool 0x9f34 = 0x00004cf0 (recovery finalize before halt)."),
    ("00000624", "boot_clean_marker_check", "high",
     "Returns (byte @0xffffdfec == 0x55): mov.w pool 0x6c2=0xdfec, mov.b @r0,r0 at 0x626, cmp/eq 0x55 at 0x62a, r4 = 1/0. Called from 0x5b0 wdt_overflow_reset_check which stores the result to reset_cause 0xffffdfa8 (pool 0x6b6=0xdfa8). 0x55 marks a previous boot that completed the ring dispatch cleanly (sbl_bootloader_labels ring scan requires 0xffffdfec=='U'); 0x450 writes 0xaa when not 0x55."),
    ("00000364", "reset_cause_dispatch", "medium",
     "Dispatches on reset cause: r14 = pool 0x400=0xdfb4, reads u16 @0xffffdfb4 (ring index), byte @0xffffdfa8 (pool 0x3fc=0xdfa8, reset_cause), computes record offset r4<<3 + long pool 0x414, jsr word pool 0x402=0x210 or long pool 0x418; increments u16 @0xffffdfb4 saturating at 0x64 (0x39a-0x3a8). Called from 0x5b0 (pool 0x6ba=0x364) and 0x6c8 cold_entry_ring_dispatch_loop (pool 0x7a4=0x364)."),
    ("00022f54", "power_latch_init_batch", "medium",
     "Init batch called from the 0x1102a start-up fan-out (callgraph 0x1102a->0x22f54): jsr 0x48670, 0x47570, 0x48538, 0x228d4, 0x23188, then relay_hold_output_pd11 0x251d0 (callgraph 0x22f54->0x251d0), then 0x25216. First drive of the PD11 relay-hold output at init."),
    ("000050aa", "gpio_port_direction_setup", "medium",
     "Sets all port I/O-direction registers PAIOR..PLIOR and control regs PACRH..PLCRL: PBIOR_W=0xf484 (bit15 -> PB15 output), PDIOR_W=0x29ff (bit11 -> PD11 output), PBCRH_W=0x1450 (PB15 bits[15:14]=00 -> general-purpose I/O), PBCRL_W=0, PDCRH_W=PDCRL_W=0 (PD11 GPIO), PFCRH_W=0x8000. Caller 0x4c80 shutdown_peripheral_quiesce (callgraph 0x4c80->0x50aa)."),
    ("000051c8", "gpio_port_control_setup", "medium",
     "Port control registers for the running config: PACRH=0x5445, PACRL=0x5401, PBCRH=0x1450 (PB15 GPIO output), PBCRL=0x4000 (PB7 = TO7D PWM output per the fueling injector-pin review), PCCR=5, PDCRH=PDCRL=0 (PD11 GPIO), PFCRH=0x8000, PJCRH=0x1000. Called from ref_setRegisters 0x4d2e (main init, callgraph 0x4d2e->0x51c8)."),
]

# In-place corrections to existing accepted rows (alias + evidence rewritten; the
# write_rows pass keeps every other line byte-exact, so re-running is idempotent).
CORRECTIONS = [
    # zeroed out: 0x4dee is NOT the IPR app-default block - its 24-byte body
    # programs the user break controller (UBC), see evidence below
    ("00004dee", "ubc_setup_disable",
     "CORRECTED (was interrupt_priorities_app_default): the 24-byte body writes the user break controller, not the IPRs: long pool 0x4e68=0x7fffffff stored to 0xffffec00 and 0xffffec04 (UBC_UBARH/UBARL and UBC_UBAMRH/UBAMRL, pools 0x4e46=0xec00, 0x4e48=0xec04), word pool 0x4e4a=0xe8 stored to 0xffffec08 (UBC_UBBR), and 0 stored to 0xffffec0a (UBC_UBCR = 0, controller disabled; pools 0x4e4c=0xec08, 0x4e4e=0xec0a). The IPR app defaults incl. IPRL=0x9909 are written inside ref_setRegisters 0x4d2e (pools 0x4e30..0x4e66). Called from 0x4c80 shutdown quiesce."),
    # evidence-only correction: the 0x5a00 word write to 0xffffec10 is a TCNT
    # reload (key 0x5A), not a TCSR write (key 0xA5) - Sh7055h.pdf 13.2.4
    ("00000572", "wdt_keyed_reset",
     "Was ref_resetWatchdog_: RSTCSR_W 0xffffec12 = 0x5a1f (pools 0x596=0x5a1f, 0x598=0xec12), then word 0x5a00 written to 0xffffec10 (pool 0x59a=0xec10) = TCNT reload to 0 (upper key 0x5A selects TCNT per Sh7055h.pdf 13.2.4), read-back at 0x57e, rts delay slot stores the low word of long pool 0x5ac (0xa53c) as a word write (mov.w r0,@r4) to TCSR (0xA5 key): TCSR 0x3c = OVF clear, WT/IT=0 interval mode, TME=1, CKS=100 (phi/512, 3.3 ms overflow @40 MHz). CORRECTION: the 0x5a00 write is TCNT, not TCSR."),
    ("00005e0c", "fatal_trap_vec_0xd6",
     "CORRECTED (was wdt_iti_fatal_trap): its IVT slot 0x7ffa8 = VBR 0x7fc50 + 0x358 = vec 214, which Sh7055h.pdf table 7.3 lists as SCI3 TXI3, not WDT ITI. Slot -> u32 0x30b8 -> trampoline 0x30b8 (jsr long 0x30cc=0x3238, jmp long 0x30c8=0x5e0c) -> this 6-byte body calls fatal_interrupt_trap(0xd6) = 0x5348, param 0xd6 = 214. The WDT ITI is vec 224 (offset 0x380, slot 0x7ffd0 -> 0x3220 -> 0x5ec8 wdt_iti_fatal_trap_vec_0xe0). Both slots are deliberate fatal traps; only the vector attribution changes."),
]

RAM = [
    # address, alias, type, reader, evidence
    ("ffffdfec", "boot_clean_marker", "uint8", "00000624",
     "Read by 0x624 boot_clean_marker_check (pool 0x6c2=0xdfec, cmp/eq 0x55) and required == 0x55 by the ring scan 0x364 path (sbl_bootloader_labels.json); 0x450 writes 0xaa to it when it != 0x55 at boot (00000450_FUN_00000450.c). 0x55 = previous boot completed the cold-entry ring dispatch cleanly; stored result goes to reset_cause 0xffffdfa8 by 0x5b0."),
]

LOOKUP = []

CODE_ENTRY_POINTS = {
    "0x00001364": {
        "alias": "wdt_keyed_reset_warm_path",
        "evidence": "Byte-identical 20-byte body to 0x572 wdt_keyed_reset (unique_exact_bytes in matched_functions.tsv): RSTCSR_W 0xffffec12 = 0x5a1f (pools 0x1432=0x5a1f, 0x1434=0xec12), then 0x5a1f-0x1f=0x5a00 written to 0xffffec10 (pool 0x1436=0xec10) - 0x5A upper key = TCNT reload to 0 per Sh7055h.pdf 13.2.4 - read-back at 0x1370, rts delay slot stores the low word of long pool 0x1444 (0xa53c) as a word write (mov.w r0,@r4) to TCSR (0xA5 key): TCSR 0x3c = OVF clear, WT/IT=0 interval mode, TME=1, CKS=100 (phi/512). Caller: 0x1038 warm_reset_dispatcher (pool 0x107a=0x1364, callgraph 0x1038->0x1364). Kept as an entry note, not a TSV alias, because its file stem ref_resetWatchdog_ is shared with 0x572."
    },
    "0x7ffd0": {
        "alias": "ivt_slot_vec_224_wdt_iti",
        "evidence": "u32 @ROM 0x7ffd0 = 0x3220 (byte-verified). VBR=0x7fc50 (ldc at 0xd206, pool 0xd2c0). Offset 0x380 = vec 224 = WDT ITI per Sh7055h.pdf table 7.3 (IPRL 7-4). Chain: 0x3220 -> 0x3238 -> 0x5ec8 wdt_iti_fatal_trap_vec_0xe0 -> 0x5348(0xe0)."
    },
    "0x7ffa8": {
        "alias": "ivt_slot_vec_214_sci3_txi3",
        "evidence": "u32 @ROM 0x7ffa8 = 0x30b8 (byte-verified). Offset 0x358 = vec 214 = SCI3 TXI3 per Sh7055h.pdf table 7.3 (NOT WDT ITI - corrected). Chain: 0x30b8 -> 0x3238 -> 0x5e0c fatal_trap_vec_0xd6 -> 0x5348(0xd6)."
    },
    "0x7fc50": {
        "alias": "runtime_ivt_base",
        "evidence": "VBR target: ldc r3,vbr at 0xd206 with long pool 0xd2c0 = 0x7fc50 (byte-verified). 236 u32 slots 0x7fc50-0x7fff8; slot = base + 4*vector_no."
    },
}


def read_rows(path, fields):
    """Return list of dicts; rows keep their raw line in '_raw' for byte-exact rewrite."""
    if not path.exists():
        return []
    with path.open(newline='', encoding='utf-8', errors='surrogateescape') as f:
        text = f.read()
    lines = text.split('\n')
    rows = []
    rdr = csv.DictReader(lines, delimiter='\t')
    for raw, row in zip(lines[1:], rdr):
        if raw == '' and all(v in (None, '') for v in row.values()):
            continue
        row = {k: (v if v is not None else '') for k, v in row.items()}
        row['_raw'] = raw
        rows.append(row)
    return rows


def write_rows(path, fields, rows):
    """Rewrite preserving original lines byte-exactly; only appended/corrected rows are new."""
    with path.open('w', newline='', encoding='utf-8', errors='surrogateescape') as f:
        f.write('\t'.join(fields) + '\n')
        for r in rows:
            raw = r.get('_raw')
            if raw is not None and not r.get('_corrected'):
                f.write(raw + '\n')
            else:
                f.write('\t'.join(r.get(k, '') for k in fields) + '\n')


def main():
    index = {r['address'] for r in read_rows(b / 'decompiled/function_index.tsv',
                                             ['address', 'name', 'body_bytes', 'status', 'file'])}
    for a, alias, conf, ev in FUNCTIONS:
        assert a in index, 'function %s not in index' % a
    for a, alias, ev in CORRECTIONS:
        assert a in index, 'correction target %s not in index' % a
    for a, alias, typ, reader, ev in RAM:
        assert list((b / 'decompiled/functions').glob(reader + '_*')), 'reader %s has no function file' % reader

    added_fn = added_ram = added_lut = corrected = 0
    conflicts = []

    p = b / 'source_review/accepted_function_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'confidence', 'evidence'])
    existing = {r['address']: r for r in rows}
    for a, alias, ev in CORRECTIONS:
        old = existing.get(a)
        if old is None:
            conflicts.append('correction target %s missing' % a)
            continue
        if old['alias'] == alias and old['evidence'] == ev:
            continue
        old['alias'] = alias
        old['evidence'] = ev
        old['_corrected'] = True
        old['_raw'] = None
        corrected += 1
    for a, alias, conf, ev in FUNCTIONS:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('function %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'confidence': conf, 'evidence': ev, '_raw': None})
        added_fn += 1
    if not conflicts and (added_fn or corrected):
        write_rows(p, ['address', 'alias', 'confidence', 'evidence'], rows)

    p = b / 'source_review/accepted_ram_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'type', 'reader', 'evidence'])
    existing = {r['address']: r for r in rows}
    for a, alias, typ, reader, ev in RAM:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('ram %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'type': typ, 'reader': reader, 'evidence': ev, '_raw': None})
        added_ram += 1
    if not conflicts and added_ram:
        write_rows(p, ['address', 'alias', 'type', 'reader', 'evidence'], rows)

    p = b / 'source_review/accepted_lookup_aliases.tsv'
    fields = ['original', 'alias', 'basis', 'evidence']
    rows = read_rows(p, fields)
    pairs = {(r['original'], r['alias']) for r in rows}
    for orig, alias, ev in LOOKUP:
        if (orig, alias) in pairs:
            continue
        rows.append({'original': orig, 'alias': alias, 'basis': BASIS, 'evidence': ev, '_raw': None})
        added_lut += 1
    if not conflicts and added_lut:
        write_rows(p, fields, rows)

    if conflicts:
        for c in conflicts:
            print('CONFLICT:', c, file=sys.stderr)
        raise SystemExit('alias conflicts; resolve before rerunning')

    vp = b / 'source_review/validation.json'
    val = json.loads(vp.read_text()) if vp.exists() else {
        'date': '', 'function_annotations': 0, 'ram_aliases': 0,
        'ghidra_database_updated': False, 'sources': []}
    val['function_annotations'] = len(read_rows(b / 'source_review/accepted_function_aliases.tsv',
                                                ['address', 'alias', 'confidence', 'evidence']))
    val['ram_aliases'] = len(read_rows(b / 'source_review/accepted_ram_aliases.tsv',
                                       ['address', 'alias', 'type', 'reader', 'evidence']))
    if BASIS not in val.get('sources', []):
        val.setdefault('sources', []).append(BASIS)
    vp.write_text(json.dumps(val, indent=2) + '\n', encoding='utf-8', errors='surrogateescape')

    record = {
        'date': '',
        'pass': 'power_management_labeling',
        'basis': BASIS,
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1) + Sh7055h.pdf (WDT chapter 13, vector table 7.3). Report: docs/subsystem-logic/power_management_report.md.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in FUNCTIONS},
        'corrected_function_aliases': {a: {'alias': al, 'evidence': ev} for a, al, ev in CORRECTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in RAM},
        'code_entry_points': CODE_ENTRY_POINTS,
        'rom_unchanged': True,
        'ghidra_database_updated': False,
        'pin_sources': 'WDT_TCSR 0xffffec10 / TCNT 0xffffec11 / RSTCSR 0xffffec12, IPRA-IPRL 0xffffed00-ed16, PBDR_W 0xfffff738, PDDR_W 0xfffff746, PBIOR/PDCRH etc. from symbols.tsv; PB15/PD11 firmware-level GPIO (PBIOR bit15, PBCRH bits15:14=0; PDIOR bit11, PDCRH=0); connector-terminal routing (4E main relay control) is board-level unresolved (D2)',
    }
    (b / 'metadata/power_management_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'function_rows_corrected': corrected,
        'ram_rows_added': added_ram,
        'lookup_rows_added': added_lut,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
