#!/usr/bin/env python3
"""Append reviewed sensor-acquisition / ADC front-end aliases to the curated TSVs (idempotent).

Runs after review_power_management_labels.py and before annotate_source_review.py in
scripts/rebuild.sh. Covers the A/D front end of 60E15120_N3J1E: the one-shot 32-channel
sweep (0x6884, called from the sensor-poll task body 0x60c8), the staged per-bank scan
scheduler in task record 7 (0x6a4c with its harvest 0x6b94/0x6c4c/0x6cdc and start
routines 0x6d7c/0x6de2/0x6ec4), the external-trigger arm 0x6f16, the single-channel
bank-2 read 0x6fb0, the bank-1 end-of-conversion service 0x6b60, the group-stuck check
0x6a28, the per-sensor scaling chains and their range/rationality flags. Also writes
metadata/sensor_acquisition_labels.json.

Entry points that are deliberately NOT given a function alias (tracked in
`code_entry_points` of the label record instead): 0x6b5c and 0x6b90 are two-instruction
`rts; nop` end-of-conversion bodies, and 0x7290 / 0x7330 / 0x7398 / 0xb398 are the
8-18-byte heads of bodies whose remainder already carries an alias at the next address
(0x7298 iat_sensor_scaling_fault, 0x7338 ref_readECMVoltage__, 0x73a0
clt_sensor_scaling_fault, 0xb3aa), so aliasing the head would split one body over two
names.
"""

from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'source_review_sensor_acquisition'


FUNCTIONS = [
    # address, alias, confidence, evidence
    ("00006a4c", "adc_scan_state_machine", "high",
     "Per-pass ADC scheduler of task record 7 (entry 0x63f0 reaches it through long pool 0x6518). Each pass: bsr 0x6b94 / 0x6c4c / 0x6cdc harvest the previous pass's bank0/bank1/bank2 groups; bump bytes 0xffff9ee2 / 9ee1 / 9ee0 selected by the 0xffff9f28 value read at entry; 0xffff9f24++ and 0xffff9f25 = 0; group codes for the next pass are pass&0xF == 0 -> 0xffff9f2b = 0xC, 0xffff9f2e = 0xC, 0xffff9f31 = 8, 0xffff9f26++ (0xffff9f25 = 1 and sub-counter reset once the 4th such pass ran), else pass&3 == 0 -> 0xC / 8 / 0, else 4 / 4 / 0; then bsr 0x6d7c (bank0), SR mask 0x90 + 0x6de2 (bank1), tail 0x6ec4 (bank2). State cells come from long pools 0x6aec = 0xffff9f29, 0x6afc = 0xffff9f25, 0x6b00 = 0xffff9f26. Emulator: entry 0xffff9f24 = 0x0f -> codes 0xC/0xC/8 with 0xffff9f28 = 2; 0x10/0x11/0x12 -> 4/4/0; 0x13 -> 0xC/8/0; 0xffff9f26 = 3 on an A pass -> 0xffff9f25 = 1."),
    ("00006a28", "adc_group_stuck_check", "high",
     "Returns 1 when any of the per-bank stuck bytes 0xffff9f2a / 0xffff9f2d / 0xffff9f30 is 1, else 0 (byte reads at +1 / +4 / +7 from the 0xffff9f29 base, long pool 0x6a30). Sole caller 0xa3ac (long pool 0xa4d4), which turns it into internal record code 0xDC through the 0xa438 ring. Every store to the three flags in the ROM writes 0 (0x6884 at 0x68d8-0x68de, 0x6b94, 0x6c4c, 0x6cdc), so the flag never rises in this build and the 0xDC record is unreachable. Emulator: (1,0,0) / (0,1,0) / (0,0,1) -> r0 = 1; all zero -> 0."),
    ("00006b60", "adc_bank1_eoc_pair_service", "high",
     "Bank-1 end-of-conversion body, reached only from vector 194: IVT slot 0x7ff58 = 0x2f50, trampoline calls 0x3238 (context save) and tail-jumps 0x5cfe, which clears ADF (ADCSR1 0xfffff838, word pool 0x5d50) and jumps through long pool 0x5d68 = 0x6b60. If 0xffff9f27 (external trigger armed) != 0 -> jsr 0xb1da (re-sample of the AN23/AN11 pair into 0xffffa1fc / 0xffffa200, sets 0xffffa202) and then 0xffff9f27 = 0; else if 0xffff9f25 (ISR mode) == 1 -> tail jmp 0xb0a6 (ADDR23 / ADDR11 samples into 0xffffa1fa / 0xffffa1fe); else return."),
    ("00006b94", "adc_bank0_result_harvest", "high",
     "Bank-0 harvest of the staged scan: returns at once when 0xffff9f2b == 0, otherwise copies the group's ADDR words into 0xffff9ee4 + 2*AN (code 0xC -> AN11..AN8, 8 -> AN7..AN4, 4 -> AN3..AN1, 1 -> AN0; source words 0x6c16-0x6c28, destination base long pool 0x6c48 = 0xffff9ee4), then clears 0xffff9f29 and 0xffff9f2a. Called from 0x6a4c (bsr at 0x6a54). Emulator: code 0xC with AN0..AN11 = 0x1000..0x100b landed in 0xffff9ee4..0xffff9efa."),
    ("00006c4c", "adc_bank1_result_harvest", "high",
     "Bank-1 harvest of the staged scan: group code from 0xffff9f2e, copies ADDR23..ADDR12 into 0xffff9ee4 + 2*AN (AN12 = 0xffff9efc .. AN23 = 0xffff9f12; source words 0x6d4e-0x6d60), then clears 0xffff9f2c and 0xffff9f2d. Destination base long pool 0x6d74 = 0xffff9ee4, state base 0x6d70 = 0xffff9f2c. Called from 0x6a4c (bsr at 0x6a58). Emulator: code 0xC with AN12..AN23 = 0x100c..0x1017 landed in 0xffff9efc..0xffff9f12."),
    ("00006d7c", "adc_bank0_scan_start", "high",
     "Bank-0 scan start of the staged scan, group code from 0xffff9f2b: clears ADST (ADCR0 0xfffff819 &= 0xdf), writes ADCSR0 0xfffff818 = 0x33 (code 0xC, 12 channels) / 0x23 (8) / 0x13 (4) / 0x10 (1) - immediates 0xe233 / 0xe323 / 0xe213 / 0xe310, ADCSR0 address word pool 0x6e72 = 0xf818 - then sets ADST again through (ADCR0 & 0x2f) | 0x20. Called from 0x6a4c (bsr at 0x6b1a). Emulator read-back: 0x33 / 0x23 / 0x13 / 0x10."),
    ("00006de2", "adc_bank1_scan_start", "high",
     "Bank-1 scan start, group code from 0xffff9f2e: ADCSR1 0xfffff838 = 0x33 / 0x23 / 0x13 / 0x50-variant set selected by 0xffff9f25 - normal 0x33 / 0x23 / 0x13 (immediates 0xe133 / 0xe223 / 0xe113), and with 0xffff9f25 == 1 the same ranges plus 0x40 (0x73 / 0x63 / 0x53 / 0x50, immediates 0xe173 / 0xe263 / 0xe153 / 0xe250), i.e. conversion-end interrupt enabled; ADCSR1 address pool 0x6e74 = 0xf838, code base long pool 0x6e7c = 0xffff9f2c, same ADCR1 bracket as bank0. Called from 0x6a4c under SR mask 0x90 (jsr 0x3920 ... ref_setSR 0x3934). Emulator read-back: 0x33/0x23/0x13/0x10 and 0x73/0x63/0x53/0x50."),
    ("00006ec4", "adc_bank2_scan_start", "high",
     "Bank-2 scan start, group code from 0xffff9f31: ADCSR2 0xfffff858 = 0x2b (code 8, all eight bank-2 channels) / 0x1b (4) / 0x18 (1) - immediates 0xe22b / 0xe31b / 0xe218, ADCSR2 address pool 0x6f9e = 0xf858, code base long pool 0x6fa8 = 0xffff9f2f, ADCR2 bracketed like the other banks. Tail-reached from 0x6a4c (bra at 0x6b4e). Emulator read-back: 0x2b / 0x1b / 0x18."),
    ("00006f16", "adc_external_trigger_arm", "high",
     "Arms a hardware-triggered conversion on banks 0 and 1; the argument selects the ADCSR0 value (0x0b when r4 == 0, 0x0a when r4 != 0 - tst r4,r4 at 0x6f16 with bf/s to the 0x0a path at 0x6f5a; immediates 0xe30b / 0xe20a) and ADCSR1 follows as 0x4b / 0x4a (0xe34b / 0xe24a). ADCR0 and ADCR1 get bit 7 (external-trigger enable) through (x & 0xaf) | 0x80, and the trigger bytes 0xfffff72e (the only occurrence of that literal in the ROM, pool 0x6fa2) and 0xfffff76e (= 0xfffff72e + 0x40) are ORed with 0x80; the pass then sets 0xffff9f27 = 1 so the bank-1 end-of-conversion body runs 0xb1da. Caller 0xb0a6 (long pool 0xb170). Emulator: arm(0) -> ADCSR0 0x0b, ADCSR1 0x4b, ADCR0/ADCR1 0x80, both trigger bytes 0x80, 0xffff9f27 = 1; arm(1) -> 0x0a / 0x4a."),
    ("0000b3aa", "plate_tp_range_check_and_scaling", "high",
     "Throttle-plate ADC front end for TP1/TP2 (entered at 0xb398, an 18-byte head that latches 0xffffa222/0xffffa224): checks ADDR18/ADDR19 (0xffff9f08 / 0xffff9f0a) against the two-entry windows based at 0x6f3dc/0x6f3e0, counts out-of-band samples in 0xffffa226/0xffffa227, and produces the scaled volts 0xffffa218 (TP1 = 0.0 + raw * 25.0 * 5/65536, constants 0x6f3ec = 0.0 / 0x6f3e4 = 25.0) and 0xffffa21c (TP2 = -31.25 + raw * 31.25 * 5/65536, 0x6f3f0 = -31.25 / 0x6f3e8 = 31.25) with range faults 0xffffa220/0xffffa221."),
]


RAM = [
    # address, alias, type, reader, evidence
    ("ffff9f00", "adc_an14_battery_raw", "uint16", "00007330",
     "ADDR14 result word (0xfffff824) latched by the acquisition front end; 0x7330 / 0x7338 blit it through 0xffff9f6c into 0xffff9f68 = raw / 65536 * 20.0 V (long pools 0x738c = 65536.0, 0x6c14c = 20.0). Emulator: 0x8000 -> 10.0 V."),
    ("ffff9f0e", "adc_an21_knock_reference_raw", "uint16", "0000c290",
     "ADDR21 result word (0xfffff832); the knock front end compares it against the window words 0x6c17c/0x6c17e in 0xc290 to derive the knock sensor fault."),
    ("ffff9f1c", "adc_an28_ect_raw", "uint16", "00006cdc",
     "ADDR28 result word (0xfffff848); the bank-2 harvest 0x6cdc writes it, 0x73a0 converts it through tbl 0x6977c into coolant_temperature_ffff9f70 with range fault 0xffff9f74 (< 0x9ff -> 2, >= 0xfd00 -> 1)."),
    ("ffff9f1e", "adc_an29_iat_raw", "uint16", "00006cdc",
     "ADDR29 result word (0xfffff84a); the bank-2 harvest 0x6cdc writes it, 0x7298 converts it through tbl 0x69824 into intake_air_temperature_ffff9f60 with range fault 0xffff9f64 (< 0x51e -> 2, >= 0xf6c9 -> 1)."),
    ("ffff9f24", "adc_scan_pass_counter", "uint8", "00006a4c",
     "Free-running pass counter of the staged scan; only its low bits are used (pass & 0xF selects the 12-channel superframe pass, pass & 3 the 8-channel pass). Never initialised by the firmware."),
    ("ffff9f25", "adc_bank1_isr_mode", "uint8", "00006de2",
     "Cleared at the top of every pass by 0x6a4c and set once per fourth 12-channel pass; when 1, 0x6de2 adds 0x40 to ADCSR1 (conversion-end interrupt enabled) so the bank-1 end-of-conversion body 0x6b60 runs the AN23/AN11 pair sampler 0xb0a6."),
    ("ffff9f26", "adc_superframe_subcount", "uint8", "00006a4c",
     "Counts the 12-channel superframe passes; at the fourth one 0x6a4c sets 0xffff9f25 and resets this counter."),
    ("ffff9f27", "adc_external_trigger_armed", "uint8", "00006b60",
     "Set to 1 by 0x6f16 when a hardware-triggered conversion is armed, cleared by 0x6a4c before starting bank 1 and by 0x6b60 after the bank-1 end-of-conversion ran 0xb1da; selects which pair sampler the interrupt body runs."),
    ("ffff9f28", "adc_bank_bump_level", "uint8", "00006a4c",
     "Bump level of the previous pass (0 = bank0 only, 1 = bank0+bank1, 2 = all three banks, written by 0x6a4c from the pass pattern); 0x6884 resets it to 0xff, which no pass branch matches."),
    ("ffff9f2a", "adc_group0_stuck_flag", "uint8", "00006a28",
     "Bank-0 group-stuck flag tested by 0x6a28; cleared by 0x6884 and by every bank-0 harvest (0x6b94), and written 1 nowhere in the ROM."),
    ("ffff9f2b", "adc_bank0_group_code", "uint8", "00006d7c",
     "Bank-0 group code written by 0x6a4c (0xC / 8 / 4 / 0) and consumed by the harvest 0x6b94 and the scan start 0x6d7c; 0x6884 clears it."),
    ("ffff9f2d", "adc_group1_stuck_flag", "uint8", "00006a28",
     "Bank-1 group-stuck flag tested by 0x6a28, cleared by the bank-1 harvest 0x6c4c; written 1 nowhere in the ROM."),
    ("ffff9f2e", "adc_bank1_group_code", "uint8", "00006de2",
     "Bank-1 group code written by 0x6a4c (0xC / 8 / 4 / 0) and consumed by the harvest 0x6c4c and the scan start 0x6de2."),
    ("ffff9f30", "adc_group2_stuck_flag", "uint8", "00006a28",
     "Bank-2 group-stuck flag tested by 0x6a28, cleared by the bank-2 harvest 0x6cdc; written 1 nowhere in the ROM."),
    ("ffff9f31", "adc_bank2_group_code", "uint8", "00006cdc",
     "Bank-2 group code written by 0x6a4c (8 on the 12-channel pass, 0 otherwise) and consumed by the harvest 0x6cdc and the scan start 0x6ec4."),
    ("ffff9f66", "adc_iat_blend", "uint16", "00007298",
     "IAT blend cell: 0x7290 stores the AN29 word here, then blends raw against the previous value with weight 0x100 (rx8_blend_s32_u16_weight_over_256) before 0x7298 converts and range-checks it."),
    ("ffff9f68", "adc_battery_volts", "float", "00007338",
     "Battery voltage = 0xffff9f6c / 65536.0 * 20.0 (long pools 0x738c, 0x6c14c); written by 0x7330 and 0x7338. Emulator: AN14 0x8000 -> 10.0 V."),
    ("ffff9f6c", "adc_battery_blend", "uint16", "00007338",
     "Battery blend cell: 0x7330 stores the AN14 word here and blends it toward 0xffff9f00 with weight 0x100; 0x7338 blends it again before scaling."),
    ("ffff9f76", "adc_clt_blend", "uint16", "000073a0",
     "Coolant blend cell: 0x7398 stores the AN28 word here and blends it with weight 0x100 before 0x73a0 converts and range-checks it."),
    ("ffffc5d2", "adc_volts_below_window_flag", "uint8", "0003c55e",
     "Set to 1 when the float argument of 0x3c55e is below 0.2 V (long pool 0x7ab68), else 0 - the low half of the 5 V ratiometric sanity window. Callers 0x3c2ac and 0x3c3c4 debounce it into 0xffffc5d4 and report through ref_getFaultStatus__ 0x66a00 with slot 0xc (P0107)."),
    ("ffffc5d3", "adc_volts_above_window_flag", "uint8", "0003c55e",
     "Set to 1 when the float argument of 0x3c55e is above 4.8 V (long pool 0x7ab6c), else 0; debounced by the callers into 0xffffc5d5 and reported through slot 0xd (P0108)."),
]


CODE_ENTRY_POINTS = [
    {"address": "00006b5c", "role": "bank-0 end-of-conversion body (vector 190, IVT slot 0x7ff48 -> 0x2f38 -> 0x5ce2 -> jmp 0x6b5c): two instructions, rts; nop"},
    {"address": "00006b90", "role": "bank-2 end-of-conversion body (vector 196, IVT slot 0x7ff60 -> 0x2f68 -> 0x5d0a -> jmp 0x6b90): two instructions, rts; nop"},
    {"address": "00007290", "role": "8-byte head of the IAT scaling body whose remainder is aliased 0x7298 iat_sensor_scaling_fault (stores 0xffff9f66 blend, then falls through)"},
    {"address": "00007330", "role": "8-byte head of the battery scaling body whose remainder is aliased 0x7338 ref_readECMVoltage__"},
    {"address": "00007398", "role": "8-byte head of the coolant scaling body whose remainder is aliased 0x73a0 clt_sensor_scaling_fault"},
    {"address": "0000b398", "role": "18-byte head of the throttle-plate front end whose remainder is aliased 0xb3aa (latches 0xffffa222/0xffffa224)"},
]


def read_rows(path):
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
    index = {r['address'] for r in read_rows(b / 'decompiled/function_index.tsv')}
    for a, alias, conf, ev in FUNCTIONS:
        assert a in index, 'function %s not in index' % a
    for a, alias, typ, reader, ev in RAM:
        assert list((b / 'decompiled/functions').glob(reader + '_*')), 'reader %s has no function file' % reader

    added_fn = added_ram = corrected = 0
    conflicts = []

    p = b / 'source_review/accepted_function_aliases.tsv'
    rows = read_rows(p)
    existing = {r['address']: r for r in rows}
    for a, alias, conf, ev in FUNCTIONS:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('function %s: have %s, want %s' % (a, existing[a]['alias'], alias))
                continue
            if existing[a]['confidence'] != conf or existing[a]['evidence'] != ev:
                existing[a]['confidence'] = conf
                existing[a]['evidence'] = ev
                existing[a]['_corrected'] = True
                existing[a]['_raw'] = None
                corrected += 1
            continue
        rows.append({'address': a, 'alias': alias, 'confidence': conf, 'evidence': ev, '_raw': None})
        added_fn += 1
    if not conflicts and (added_fn or corrected):
        write_rows(p, ['address', 'alias', 'confidence', 'evidence'], rows)

    p = b / 'source_review/accepted_ram_aliases.tsv'
    rows = read_rows(p)
    existing = {r['address']: r for r in rows}
    for a, alias, typ, reader, ev in RAM:
        if a in existing:
            if existing[a]['alias'] != alias:
                conflicts.append('ram %s: have %s, want %s' % (a, existing[a]['alias'], alias))
            continue
        rows.append({'address': a, 'alias': alias, 'type': typ, 'reader': reader,
                     'evidence': ev, '_raw': None})
        added_ram += 1
    if not conflicts and added_ram:
        write_rows(p, ['address', 'alias', 'type', 'reader', 'evidence'], rows)

    if conflicts:
        for c in conflicts:
            print('CONFLICT:', c, file=sys.stderr)
        raise SystemExit('alias conflicts; resolve before rerunning')

    vp = b / 'source_review/validation.json'
    val = json.loads(vp.read_text()) if vp.exists() else {
        'date': '', 'function_annotations': 0, 'ram_aliases': 0,
        'ghidra_database_updated': False, 'sources': []}
    val['function_annotations'] = len(read_rows(b / 'source_review/accepted_function_aliases.tsv'))
    val['ram_aliases'] = len(read_rows(b / 'source_review/accepted_ram_aliases.tsv'))
    if BASIS not in val.get('sources', []):
        val.setdefault('sources', []).append(BASIS)
    vp.write_text(json.dumps(val, indent=2) + '\n', encoding='utf-8', errors='surrogateescape')

    record = {
        'date': '',
        'pass': 'sensor_acquisition_labeling',
        'basis': BASIS,
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1) + Sh7055h.pdf (A/D converter chapter) + dynamic runs in utilities/scripts/emu. Report: docs/subsystem-logic/sensor_acquisition_report.md.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev}
                             for a, al, c, ev in FUNCTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev}
                        for a, al, t, r, ev in RAM},
        'code_entry_points': CODE_ENTRY_POINTS,
        'rom_unchanged': True,
        'ghidra_database_updated': False,
        'peripheral_sources': 'ADCSR0/ADCR0 0xfffff818/0xfffff819, ADCSR1/ADCR1 0xfffff838/0xfffff839, ADCSR2/ADCR2 0xfffff858/0xfffff859, ADDR0H..ADDR31H 0xfffff800+2n (banks: AN0-11, AN12-23, AN24-31), trigger bytes 0xfffff72e / 0xfffff76e - all from symbols.tsv; the sensor-to-channel assignment is firmware dataflow, connector-terminal routing is board-level and not traced here.',
        'notes': 'Result words are latched as full 16-bit values: every ADDRn copy in 0x6884 and in the harvest routines is a mov.w, so the 10-bit conversion code arrives left-justified in H:L.',
    }
    (b / 'metadata/sensor_acquisition_labels.json').write_text(json.dumps(record, indent=2) + '\n',
                                                               encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'ram_rows_added': added_ram,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
