#!/usr/bin/env python3
"""Append reviewed A/D input-map aliases to the curated TSVs (idempotent).

Runs after review_input_expander_labels.py and before
review_candidate_promotions.py in scripts/rebuild.sh. Covers the converter-input
census and the PCM board-temperature channel of 60E15120_N3J1E that close the
gaps left by the sensor-acquisition pass:

  * newly traced channel consumers: AN8 0x268dc (raw x 20/65536 ->
    0xffffb650/b654, charging/overvoltage DTC timers), AN12 0xad40 (front
    wideband O2/lambda raw process -> 0xffffa1e0/a1d0/a1cc, tbl 0x697ec),
    AN26 0xd13c (baro kPa = V x 25.325 + 0.0182 -> 0xffffa3dc, fault
    0xffffa3e0) + 0x1ad3c (AN26 volts -> 0xffffad10, the previously
    writerless cell of the 0.2/4.8 V sanity check), AN27 0x2be18
    (cruise-switch volts -> 0xffffbc30), AN11/AN23 pair services 0xb0a6/0xb1da
    reading ADDR11/ADDR23,
  * board-temperature channel: 0x3ebbc ref_pcmBoardTempADCtoVolts scales AN25
    (cell 0xffff9f16) with 5/65536 into f32 0xffffc6ac; consumed as volts by
    idle-target/alternator/A-C/fan logic (thresholds 1.374-2.085 V, no degC
    conversion); UDS PID 0x1782 (dispatch record 0x5f3f4 -> handler 0x57098)
    returns the AN25 raw code round-tripped through the volts cell,
  * the per-channel result cells of the census (array base 0xffff9ee4 +
    AN8/AN12/AN25/AN26/AN27 cells).

Evidence: docs/investigations/60E15120_N3J1E/reviews/adc_input_map/
(channel_census.md, REVIEW_NOTES.md, disasm_*.txt, rawbin_reverify_log.txt,
dyn_*.txt, validation.json) — pool words ROM-verified against
submodules/.../60E15120_N3J1E.bin (SHA-256 a7cd953c...). Also writes
metadata/adc_input_map_labels.json.
"""


from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'source_review_adc_input_map'


FUNCTIONS = [
    # address, alias, confidence, evidence
    ("000268dc", "an8_volts_scaling", "medium",
     "Reads AN8 cell 0xffff9ef4 (pool 0x26924), scales raw x 20/65536 (f32 pool 0x26928 = 0x39a00000 via rx8_decode_u16_affine 0x24c0) and stores f32 to 0xffffb650 (pool 0x26918) and 0xffffb654 (pool 0x2691a); also touches 0xffffb58c (pool 0x2691c) and calls 0x74d34 (pool 0x26930). Consumers: charging/overvoltage DTC timers 0x257b4/0x2590a/0x25a3c/0x2635c; PID 0x16e9 reads 0xffffb654 (handler 0x56fe6). Emulator sweep verified. Resolves the sensor report's unconsumed-AN8 gap; vehicle-side 'generator output #2' meaning is terminal 2T (candidate, D2)."),
    ("0000ad40", "an12_lambda_raw_process", "medium",
     "Reads AN12 cell 0xffff9efc (pool 0xae88), clamps vs 0xffffa1f8 +/- 0x41 -> 0xffffa1e0 (pool 0xae7c) = raw x (-0.625) x 5/65536 + 1.75, filters (k=0.3439) -> 0xffffa1d0, scales via tbl_ 0x697ec -> 0xffffa1cc (pool 0xae80 = 0xffffa207 region); called from 0xacfc via pool 0x6520 at 0x6406; gated by the AN11/AN23 correlation ratio >= 15233.0. PID 0x1153 / 0x0034. Resolves the unconsumed-AN12 gap; front wideband O2, terminals 2B/2C (candidate, D2)."),
    ("0000d13c", "an26_baro_kpa_calc", "medium",
     "Reads AN26 cell 0xffff9f18 (pool 0xd1b0), converts to kPa 0xffffa3dc = V x 25.325 + 0.0182 (pools 0xd1b4 = 0xffffa3e2, 0xd1bc = 0x2510, data 0x6c170) and fault flag 0xffffa3e0, window check -> 0xffffad14 (0xd144). Matches the baro chain of load_fueling_report. PID 0x16b3 / 0x0033. Terminals 5S/4K (candidate, D2)."),
    ("0001ad3c", "an26_volts_to_ad10", "high",
     "Reads AN26 cell 0xffff9f18 (pool 0x1ad78), scales raw x 5/65536 (via 0x24c0, f32 0x38a00000) and stores f32 volts to 0xffffad10 (pool 0x1ad70) — the sole writer of 0xffffad10, the input of the 0.2/4.8 V sanity check (P0107/P0108) whose writer the sensor report could not locate. Readers 0x3c2bc/0x3c3d4/0x556da/0x56fb0; PID 0x16b3 (handler 0x56faa). Called at 0x1968a (FUN_00019640) and 0x19d70 (FUN_00019d24)."),
    ("0002be18", "cruise_switch_volts_read", "high",
     "Inherited ref_ label ref_calculateCruiseControlSwitchVolt. Reads AN27 cell 0xffff9f1a (pool 0x2beec), scales raw x 5/65536 (via 0x24c0, pool 0x2bef4) -> f32 0xffffbc30 (pool 0x2bedc); fault path 0x8664 (pool 0x2bede), switch-code chain 0x3dc70 (pool 0x2bef8); read by 0x2be28/0x2be50 and 0x2e2cc; PID 0xa216 (handler 0x5705c). Terminal 5V cruise control switch (D2)."),
    ("0003ebbc", "pcm_board_temp_adc_to_volts", "high",
     "Inherited ref_ label ref_pcmBoardTempADCtoVolts. 24-byte body (ROM-verified): pool 0x3ebd8 = f32 0x38a00000 (5/65536) -> fr4; pool 0x3ebdc = 0xffff9f16 (AN25 cell); jsr rx8_decode_u16_affine 0x24c0 (pool 0x3ebe0) with mov.w @r4,r4 in the delay slot -> fr0 = raw x 5/65536; pool 0x3ebd4 = w16 0xc6ac sign-extends to 0xffffc6ac; fmov.s fr0,@r2 in the rts delay slot. Sole writer of 0xffffc6ac. Emulator bit-exact: 0x0000->0.0, 0x8000->2.5, 0xffff->4.99992371. Callers 0x19720 (FUN_00019640, pool 0x198c8) and 0x19d7c (FUN_00019d24, pool 0x19e94, under dtc_fault_service_batch 0x118d0 <- task[13] 0x65b2)."),
    ("0000b0a6", "an11_an23_pair_read_alt", "medium",
     "Reads ADDR23H_B 0xfffff836 (pool 0xb13c) -> 0xffffa1fa (existing adc_an23_sample_a) and ADDR11H_B 0xfffff816 -> 0xffffa1fe (existing adc_an11_sample_a); the O2-correlation pair service alternate path (0xb1da is the primary). Ratio chain 0xaee8 -> 0xffffa1d4/a1d8, flags 0xffffa1dc/dd, DTC P0131/P0132/P0133."),
    ("0000b1da", "an11_an23_pair_read", "medium",
     "Reads ADDR11H_B 0xfffff816 (pool 0xb212 region) -> 0xffffa200 (adc_an11_sample_b) and ADDR23H_B 0xfffff836 -> 0xffffa1fc (adc_an23_sample_b); primary O2-correlation pair service gating the AN12 lambda chain."),
]


RAM = [
    # address, alias, type, reader, evidence
    ("ffff9ee4", "adc_result_array_base", "uint16", "00006884",
     "Base of the 32-channel result array (ANn -> 0xffff9ee4 + 2n, cells 0xffff9ee4..0xffff9f22), latched by the sweep 0x6884 (dest base pool 0x6a1c) and the harvests 0x6b94/0x6c4c/0x6cdc; also used as base+offset by consumers (pools 0x6a1c, 0x6c48, 0x6d74, 0x9604, 0xb4b8, 0x1b11c, 0x35968)."),
    ("ffff9ef4", "adc_an8_raw", "uint16", "000268dc",
     "AN8 result cell (ADDR8H_B 0xfffff810); consumed by 0x268dc an8_volts_scaling -> 0xffffb650/b654. Previously listed as unconsumed in the sensor report - corrected."),
    ("ffff9efc", "adc_an12_raw", "uint16", "0000ad40",
     "AN12 result cell (ADDR12H_B 0xfffff820); consumed by 0xad40 an12_lambda_raw_process. Previously listed as unconsumed - corrected."),
    ("ffff9f16", "adc_an25_raw", "uint16", "0003ebbc",
     "AN25 result cell (ADDR25H_B 0xfffff842); consumed by 0x3ebbc pcm_board_temp_adc_to_volts -> f32 0xffffc6ac; UDS PID 0x1782 round-trips this raw code."),
    ("ffff9f18", "adc_an26_raw", "uint16", "0000d13c",
     "AN26 result cell (ADDR26H_B 0xfffff844); consumed by 0xd13c an26_baro_kpa_calc and 0x1ad3c an26_volts_to_ad10. Previously listed as unconsumed - corrected."),
    ("ffff9f1a", "adc_an27_raw", "uint16", "0002be18",
     "AN27 result cell (ADDR27H_B 0xfffff846); consumed by 0x2be18 cruise_switch_volts_read -> 0xffffbc30. Previously listed as unconsumed - corrected."),
    ("ffffb650", "an8_volts_a", "float", "000268dc",
     "f32 volts from AN8 written by 0x268dc (pool 0x26918); second copy at 0xffffb654 (existing inferred_ram_b654)."),
    ("ffffa1e0", "an12_lambda_raw_clamped", "float", "0000ad40",
     "Clamped/scaled AN12 raw -> 0xffffa1e0 (pool 0xae7c) in 0xad40; intermediate 0xffffa1d0 (filtered), final 0xffffa1cc (tbl_ 0x697ec)."),
    ("ffffa3dc", "baro_pressure_kpa", "float", "0000d13c",
     "Baro pressure kPa = V x 25.325 + 0.0182 from AN26, written by 0xd13c; fault flag 0xffffa3e0, window cell 0xffffad14."),
    ("ffffcfa0", "ftp_tank_pressure_volts", "float", "0004e802",
     "Tank-pressure (FTP) volts from AN9 (cell 0xffff9ef6), written by 0x4e802 ftp_adc_to_volts (pool 0x4e890); counts at 0xffffcfa4; read by 0x4f444."),
]


LOOKUP = [
    # original (export identifier), alias, evidence
]


CODE_ENTRY_POINTS = {
    "0x00005f3f4": {
        "alias": "diag22_pid1782_dispatch_record",
        "evidence": "12-byte Mode-22 dispatch record at ROM 0x5f3f4 = 17 82 02 00 ff fc 00 00 00 05 70 98 (byte-verified): pid 0x1782, response_len 2, availability_mask 0xfffc, handler 0x57098 (diag22_pid1782_ram_c6ac_raw)."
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
    """Rewrite preserving original lines byte-exactly; only appended rows are new."""
    with path.open('w', newline='', encoding='utf-8', errors='surrogateescape') as f:
        f.write('\t'.join(fields) + '\n')
        for r in rows:
            raw = r.get('_raw')
            if raw is not None:
                f.write(raw + '\n')
            else:
                f.write('\t'.join(r.get(k, '') for k in fields) + '\n')


def main():
    index = {r['address'] for r in read_rows(b / 'decompiled/function_index.tsv',
                                             ['address', 'name', 'body_bytes', 'status', 'file'])}
    for a, alias, conf, ev in FUNCTIONS:
        assert a in index, 'function %s not in index' % a
    for a, alias, typ, reader, ev in RAM:
        assert list((b / 'decompiled/functions').glob(reader + '_*')), 'reader %s has no function file' % reader

    added_fn = added_ram = added_lut = 0
    conflicts = []

    p = b / 'source_review/accepted_function_aliases.tsv'
    rows = read_rows(p, ['address', 'alias', 'confidence', 'evidence'])
    existing = {r['address']: r for r in rows}
    for a, alias, conf, ev in FUNCTIONS:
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
        'pass': 'adc_input_map_labeling',
        'basis': BASIS,
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1) + emulator harness calls (reviews/adc_input_map/dyn_*.txt). Report: docs/subsystem-logic/sensor_acquisition_report.md (input-map census + board-temperature sections). Evidence: docs/investigations/60E15120_N3J1E/reviews/adc_input_map/.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in FUNCTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in RAM},
        'lookup_aliases': {o: {'alias': al, 'evidence': ev} for o, al, ev in LOOKUP},
        'code_entry_points': CODE_ENTRY_POINTS,
        'rom_unchanged': True,
        'ghidra_database_updated': False,
        'notes': 'A/D input map: newly traced consumers AN8 0x268dc (volts -> b650/b654), AN12 0xad40 (lambda raw -> a1e0/a1d0/a1cc, tbl 0x697ec), AN26 0xd13c (baro kPa -> a3dc) + 0x1ad3c (volts -> ad10, the previously writerless 0.2/4.8 V check input), AN27 0x2be18 (cruise volts -> bc30), AN11/AN23 pair services 0xb0a6/0xb1da (ADDR reads); board-temp channel AN25 0x3ebbc -> f32 0xffffc6ac (5/65536, emulator bit-exact), consumed as volts (1.374-2.085 V thresholds, no degC conversion), UDS PID 0x1782 dispatch record 0x5f3f4 -> handler 0x57098 returns the AN25 raw round-trip. Corrections: the sensor report unconsumed list loses AN8/AN12/AN26/AN27 (true unconsumed cells: AN0-2, AN13, AN15-17, AN20, AN22, AN30, AN31); AN11/AN23/AN24 are consumed via ADDR registers only. Cross-ROM: the 24-byte 0x3ebbc body + 0xffff9f16 pool literal are byte-identical in all 10 stock ROMs.',
    }
    (b / 'metadata/adc_input_map_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'ram_rows_added': added_ram,
        'lookup_rows_added': added_lut,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
