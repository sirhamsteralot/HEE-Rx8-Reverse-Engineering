#!/usr/bin/env python3
"""Append reviewed A/C compressor clutch aliases to the curated TSVs (idempotent).

Runs after review_fan_control_labels.py and before annotate_source_review.py in
scripts/rebuild.sh. Covers the A/C compressor control task
ref_acCompressorControlMain___ 0x2f122 (from slow_task_batch_main 0x117ac),
its gate chain 0x2eb1c / 0x2ebda / 0x2f04c / 0x2f0c6 / 0x2e9a4, the drive
decision ref_calculateACClutchOn__ 0x2e89c, the PJ7 output writers
0x2e800 / 0x2e840 (thunk 0x2f11c) and the A/C request switch reader 0x2f868.

Clutch relay output: PJDR_W 0xfffff76c bit 0x80 (PJ7, SH7055F pkg pin 183),
harness candidate terminal 5AA "A/C relay". The A/C request switch input is
the SCI0 expander latch byte 0xffff9ecd bit 2 (active low) read by 0x2f868
into 0xffffbdb8.

Also (re)writes metadata/ac_compressor_clutch_labels.json, so the label record
is generator-owned (AGENTS.md rule 6d): re-running this script on the committed
TSVs must reproduce the committed JSON byte-for-byte.
"""

from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py): maps input/Tuning-merged keys to this repo
BASIS = 'source_review_ac_compressor_clutch'

ROM_SHA = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'

FUNCTIONS = [

    # address, alias, confidence, evidence
    ("0002f122", "ac_compressor_control_main", "high",
     "SR-mask-0x10 A/C compressor task: jsr pool 0x2f164=0x3920 with r4=0x10 (at 0x2f128), then callees via pools 0x2f168=0x2eb1c, 0x2f16c=0x2ebda, 0x2f170=0x2f04c, 0x2f174=0x2f0c6, 0x2f178=0x2e9a4, 0x2f17c=0x2e89c, 0x2f180=0x2e840, tail jmp pool 0x2f184=0x3934 (jsr at 0x2f12e/0x2f134/0x2f13a/0x2f140/0x2f146/0x2f14c/0x2f152, jmp at 0x2f15a). Called from slow_task_batch_main 0x117ac (mov.l @(0x11a00,pc) at 0x11820, pool 0x11a00=0x2f122, jsr at 0x11822). Inherited ref_acCompressorControlMain___ name confirmed."),
    ("0002e9a4", "ac_clutch_on_gate", "high",
     "Sets ac_clutch_on 0xffffbd69 (pool 0x2eb58) = 1 only when engine-running flag 0xffffbf3c == 1 (pool 0x2eb5a), engine_running_timer 0xffffa424 (pool 0x2eb5c) >= engine-on-time threshold 0xffffbd88, injectors_off 0xffffa42c == 0 (pool 0x2ea30), counter 0xffffbd92 > 2, rpm gates bd96==1/bd97==0 (rpm 0xffffb548 pool 0x2ea32 vs 600.0 at ROM 0x774c0 pool 0x2ea3c with inner 400.0 = 600 + (-200.0, 0xc3480000 at pool 0x2ea38), and 7800.0 at ROM 0x774c4 pool 0x2ea44 with inner 7300.0 = 7800 - 500.0 at ROM 0x774c8 pool 0x2ea40), coolant gate bd98==0 (118.0 at ROM 0x774cc pool 0x2ea4c, inner 115.5 = 118 - 2.5 at ROM 0x774d0 pool 0x2ea48, keyed on 0xffffa98c pool 0x2ea34), 0xffffc5e6==0 (pool 0x2eb5e), bd72==0, bd73==0, bd76==1. bd88 = rx8_lookup_2d_raw_u16 (helper pool 0x2ea54=0x20c4) of coolant against tbl descriptor 0x6a95c (pool 0x2ea50); bd92 incremented via 0x2478 while a42c==0."),
    ("0002eb1c", "ac_wot_cut_calc", "high",
     "Wide-open-throttle A/C cut flag 0xffffbd72 (pool 0x2eb78): set to 1 only on a rising edge through 60.06 - inferred_throttle_position 0xffffad44 (pool 0x2eb60) >= 60.06 (ROM 0x774d4, pool 0x2eb90) while the previous sample 0xffffbd78 (pool 0x2eb94) is below 60.06 - with counter 0xffffbd6c (pool 0x2eb88) > 0x9c (ROM 0x774ac, pool 0x2eb8c); the set also clears that counter. Otherwise bd72 is cleared when the counter is > 0x9c without the edge, when TP <= 45.045 (ROM 0x774d8, pool 0x2ecac), or when TP > 45.045 with counter > 0x5e (ROM 0x774ae, pool 0x2ecb0) and A/C switch 0xffffbdb8 == 1 (pool 0x2ec94), and keeps its previous value in the remaining cases (branch block 0x2eb36/0x2eb98); counter saturating (helper 0x2478 pool 0x2eb84), bd78 latches TP (pool 0x2ecb8)."),
    ("0002ebda", "ac_part_load_cut_calc", "medium",
     "882-byte load-condition batch: coolant-keyed lookups tbl 0x6a934 -> 0xffffbd7c (pools 0x2ecbc/0x2ecc4) and 0x6a948 -> 0xffffbd80 (pools 0x2ecc8/0x2eccc); part-throttle cut flag 0xffffbd74 and rpm-drop cut flag 0xffffbd75 from inputs 0xffffbdb8/0xffffa98c/0xffffb548/0xffffad44/0xffffa7ac/0xffffbbb4/0xffffb534/0xffffaa62/0xffffb53b/0xffffbf9c/0xffffb53a (pool words 0x2ec94/0x2ec96/0x2ec98/0x2ec9a/0x2ec9c/0x2ec9e/0x2eca0/0x2eca2/0x2eca4/0x2eca6/0x2eca8) with counters 0xffffbd6e/0xffffbd70 (hysteresis 0x3e/0x1f, TP 8.0 at ROM 0x774ec, rpm margin -250.0 at ROM 0x774f8); composite 0xffffbd73 = (0xffffbd9d==0 && 0xffffbd9b==1 && 0xffffbd9c==0 && (bd74==1 || bd75==1))."),
    ("0002f04c", "ac_overheat_toggle", "high",
     "Overheat flag 0xffffbd93 (pool 0x2f0f8): 1 when inferred_coolant_temperature 0xffffa98c (pool 0x2f0f0) >= 110.0 (ROM 0x77500, pool 0x2f0fc), hysteresis 107.5 = 110 - 2.5 (ROM 0x77504, pool 0x2f100). While bd93==1 and old bd93 set, counter 0xffffbd8a (pool 0x2f104) counts down from 0x138 (ROM 0x774be, pool 0x2f10c) and then toggles 0xffffbd76 (pool 0x2f108); bd76==1 is required by the ac_clutch_on gate 0x2e9a4."),
    ("0002f0c6", "ac_low_threshold_latch", "medium",
     "Low-threshold latch 0xffffbd6a (pool 0x2f0f4): set to 1 while 0xffffc6ac (pool 0x2f0f2) is <= 1.94 (ROM 0x77508, pool 0x2f114) and cleared to 0 only when it is > 2.085 (1.94 + 0.145 at ROM 0x7750c, pool 0x2f118); between the two thresholds the flag keeps its previous value (fcmp/gt fr5,fr4 at 0x2f0d2, fcmp/gt fr6,fr4 at 0x2f0e2, stores at 0x2f0e0/0x2f0ea). The flag is not set inside 1.94-2.085. 0xffffc6ac is also read as 'load' by the fan high-speed decision 0x2f65c; the physical signal behind it is not fully verified."),
    ("0002f868", "get_ac_switch_status", "high",
     "A/C request switch input: 0xffffbdb8 (pool 0x2f888) = (0xffff9ecd & 4) == 0 (pool 0x2f88c; SCI0 input-expander latch byte, active-low switch on bit 2). Consumer: idle target/idle air chains and the fan decisions; also read by 0x2ebda (pool 0x2ec94)."),
]

RAM = [

    # address, alias, type, reader, evidence
    ("ffffbd72", "ac_wot_cut_active", "uint8", "0002e89c",
     "WOT cut flag, set by 0x2eb1c: 1 only on a rising edge of the throttle input 0xffffad44 through 60.06 (ROM 0x774d4) while the previous sample 0xffffbd78 is below it and counter 0xffffbd6c > 0x9c (ROM 0x774ac); released to 0 when the counter is above 0x9c without the edge, when the input is <= 45.045 (ROM 0x774d8), or when it is above 45.045 with counter > 0x5e (ROM 0x774ae) and the A/C switch 0xffffbdb8 == 1. Read at 0x2e91c (pool 0x2e994): forces ac_clutch_relay_drive 0xffffbd68 = 0 in 0x2e89c and blocks ac_clutch_on 0xffffbd69 in 0x2e9a4."),
    ("ffffbd73", "ac_load_cut_active", "uint8", "0002e89c",
     "Load cut flag, set by 0x2ebda from the part-throttle/rpm-drop flags 0xffffbd74/0xffffbd75 (pool words 0x2ec94/0x2ec96/0x2ec98/0x2ec9a/0x2ec9c/0x2ec9e/0x2eca0/0x2eca2/0x2eca4/0x2eca6/0x2eca8 for the inputs). Read at 0x2e928 (pool 0x2e998): forces ac_clutch_relay_drive 0xffffbd68 = 0 in 0x2e89c and blocks ac_clutch_on 0xffffbd69 in 0x2e9a4."),
    ("ffffbd76", "ac_overheat_toggle", "uint8", "0002e9a4",
     "Toggled by 0x2f04c (pool 0x2f108) each time counter 0xffffbd8a runs down from 0x138 (ROM 0x774be) while coolant 0xffffa98c >= 110.0 C (ROM 0x77500). Read at 0x2eae0 (pool 0x2eb80): must be 1 for ac_clutch_on 0xffffbd69 in 0x2e9a4. Exact toggle purpose not fully verified."),
    ("ffffbd6a", "ac_low_threshold_latch", "uint8", "0002f0c6",
     "Set by 0x2f0c6 (pool 0x2f0f4): 1 while 0xffffc6ac <= 1.94 (ROM 0x77508), 0 once it rises above 2.085 (ROM 0x7750c), previous value in between (hysteresis band - the flag is not set inside the band, so it is not a window). Also read by the fan high-speed decision 0x2f65c; physical signal behind 0xffffc6ac not fully verified."),
    ("ffffbd84", "ac_clutch_on_delay", "uint16", "0002e89c",
     "Saturating counter (rx8_add_u16_saturate 0x2460, pool 0x2e99c; incremented at 0x2e954/0x2e958, pool 0x2e988). ac_clutch_relay_drive 0xffffbd68 is set to 1 in 0x2e89c only when bd84 >= ROM u16 0x774a8 = 0xe (cmp/hs at 0x2e94a, pool 0x2e9a0); cleared to 0 when ac_clutch_on == 0."),
    ("ffffbd86", "ac_clutch_off_delay", "uint16", "0002e89c",
     "Saturating counter (pool 0x2e98c, helper 0x2460). In 0x2e89c the drive is forced off when bd86 >= ROM u16 0x774aa = 0x5 (cmp/hs at 0x2e900, pool 0x2e990) while ac_clutch_on 0xffffbd69 == 0; bd86 resets to 0 on the on path."),
    ("ffffbd94", "ac_rpm_above_min", "uint8", "0002e89c",
     "= 1 when engine_speed_rpm 0xffffb548 (pool 0x2e968) >= 600.0 (ROM 0x774c0, fcmp/gt at 0x2e8c2), hysteresis inner 400.0 = 600 + (-200.0, 0xc3480000 at pool 0x2e974) at 0x2e8cc; stored via pool 0x2e980. Off-condition in 0x2e89c: bd94 == 0 forces ac_clutch_relay_drive off."),
    ("ffffbd95", "ac_rpm_above_max", "uint8", "0002e89c",
     "= 1 when engine_speed_rpm 0xffffb548 >= 7800.0 (ROM 0x774c4, fcmp/gt at 0x2e8d8), hysteresis inner 7300.0 = 7800 - 500.0 (ROM 0x774c8) at 0x2e8e2; stored via pool 0x2e984. bd95 == 1 forces ac_clutch_relay_drive off in 0x2e89c."),
]

LOOKUP = []

# Entries the record already carried (split out of fuel_pump_control_labels.json
# when the subsystem got its own report); kept verbatim so this script is the
# sole generator of metadata/ac_compressor_clutch_labels.json.
PREEXISTING_FUNCTIONS = [
    ("0002e800", "ac_clutch_relay_drive_pj7", "high",
     "Writes PJDR_W 0xfffff76c bit 0x80 (PJ7, pkg pin 183) = (DAT_ffffbd68 == 1) via 0x4bbc. Corrects the earlier 'fuel-pump relay candidate' note in reviews/intake_solenoids/README.md: 0xffffbd68 is set by ref_calculateACClutchOn__ 0x2e89c (ac_clutch_on 0xffffbd69, rpm 0xffffb548 thresholds 600.0/7800.0 at ROM 0x774c0/0x774c4), i.e. the A/C compressor clutch. Harness candidate: A/C relay 5AA. Disasm: cell pool 0x2e884=0xbd68, PJDR pool 0x2e886=0xf76c, mask pool 0x2e888=0x0080, cmp/eq 0x1 at 0x2e812, helpers 0x2054/0x4bbc/0x2064 pools 0x2e88c/0x2e890/0x2e894, SR mask pool 0x2e882=0xe0."),
    ("0002e840", "ac_clutch_relay_drive_pj7_diag", "high",
     "Writes PJDR_W bit 0x80 (PJ7, pkg pin 183) = (FUN_0005c56c(DAT_ffffbd68) == 1) [diag actuator-override gate]. Called from the A/C task 0x2f122 via pool 0x2f180 (jsr at 0x2f152), not through the 0x2f11c thunk (that one targets 0x2e800); start-up 0x1102a only reaches 0x2e800. Disasm: diag gate pool 0x2e898=0x5c56c, cell pool 0x2e884, PJDR pool 0x2e886, mask pool 0x2e888, cmp/eq 0x1 at 0x2e85a, bit helper pool 0x2e890=0x4bbc."),
]

PREEXISTING_RAM = [
    ("ffffbd68", "ac_clutch_relay_drive", "uint8", "0002e800",
     "Set by ref_calculateACClutchOn__ 0x2e89c from ac_clutch_on 0xffffbd69 with rpm 0xffffb548 thresholds (pools 0x2e968=0xb548, 0x2e96a=0xbd68, 0x2e96c=0xbd69; floats 600.0/7800.0 at ROM 0x774c0/0x774c4). Drives PJ7 (pkg pin 183); harness candidate A/C relay 5AA - not the fuel pump."),
]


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
        row['_raw'] = raw
        rows.append(row)
    return rows


def write_rows(path, fields, rows):
    """Rewrite preserving original lines byte-exactly; only appended rows are new."""
    with path.open('w', newline='', encoding='utf-8', errors='surrogateescape') as f:
        f.write('\t'.join(fields) + '\n')
        for r in rows:
            if r.get('_raw') is not None:
                f.write(r['_raw'] + '\n')
            else:
                f.write('\t'.join(r.get(k, '') for k in fields) + '\n')


def main():
    index = {r['address'] for r in read_rows(b / 'decompiled/function_index.tsv',
                                             ['address', 'name', 'body_bytes', 'status', 'file'])}
    all_fn = PREEXISTING_FUNCTIONS + FUNCTIONS
    all_ram = PREEXISTING_RAM + RAM
    for a, alias, conf, ev in all_fn:
        assert a in index, 'function %s not in index' % a
    for a, alias, typ, reader, ev in all_ram:
        assert list((b / 'decompiled/functions').glob(reader + '_*')), 'reader %s has no function file' % reader

    added_fn = added_ram = added_lut = 0
    conflicts = []

    p = b / 'source_review/accepted_function_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'confidence', 'evidence'])
    existing = {r['address']: r for r in rows}
    for a, alias, conf, ev in all_fn:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('function %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'confidence': conf, 'evidence': ev, '_raw': None})
        added_fn += 1
    if not conflicts and added_fn:
        write_rows(p, ['address', 'alias', 'confidence', 'evidence'], rows)

    p = b / 'source_review/accepted_ram_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'type', 'reader', 'evidence'])
    existing = {r['address']: r for r in rows}
    for a, alias, typ, reader, ev in all_ram:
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
        'date': '2026-12-05',
        'pass': 'ac_compressor_clutch_subsystem_analysis',
        'basis': 'Neighbor of the fuel pump drive path mapped while tracing PEDR/PJDR port writes: PJ7 (pkg pin 183, harness candidate A/C relay 5AA) = ac_clutch_relay_drive 0xffffbd68, computed by ref_calculateACClutchOn__ 0x2e89c from ac_clutch_on 0xffffbd69 with rpm thresholds 600.0/7800.0 at ROM 0x774c0/0x774c4. Static analysis of the canonical export + disassembly + raw ROM bytes; dynamic drive check in tests/test_ac_compressor_clutch.py. Extended with the full gate chain (0x2f122 task, 0x2e9a4 on-gate, 0x2eb1c/0x2ebda/0x2f04c/0x2f0c6 condition calcs, 0x2f868 A/C switch reader) per docs/subsystem-logic/ac_compressor_clutch_report.md.',
        'source': 'reference ROM 60E15120_N3J1E (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 %s); split out of fuel_pump_control_labels.json per the report scope-discipline rule: these rows were mapped while tracing the fuel pump port banks but belong to their own subsystem' % ROM_SHA,
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in all_fn},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in all_ram},
        'rom_unchanged': True,
        'ghidra_database_updated': False,
        'pin_sources': 'Sh7055h.pdf (SH7055F HW manual ADE 602-155B): PJ7 = pkg pin 183, PJDR_W 0xfffff76c from symbols.tsv; harness terminals 5AA (A/C relay), 4W/4Z (refrigerant pressure switches) from docs/architecture/hardware/mazda-rx-8-pcm-pinout-series-1.md; chip-pin->terminal routing unresolved (board)',
    }
    (b / 'metadata/ac_compressor_clutch_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'ram_rows_added': added_ram,
        'lookup_rows_added': added_lut,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
