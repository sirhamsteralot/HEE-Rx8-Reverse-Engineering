#!/usr/bin/env python3
"""Append reviewed SCI0 input-expander aliases to the curated TSVs (idempotent).

Runs after review_limiter_labels.py and before review_candidate_promotions.py
in scripts/rebuild.sh. Covers the SCI0 external input expander subsystem of
60E15120_N3J1E:

  * transport: 0x70ac sci0_gpio_expander_read (PHDR 0xfffff72c bits 14/15 =
    PH14/PH15 channel select via 0x4bbc, command byte 0xff, response = RDR0),
    0x7188 sci0_configure_sync_and_exchange_command (PH14=PH15=1, sends
    0xffff9f34|0xffff9f35), 0x71ea sci0_exchange_byte_wait_rdrf (PGDR_W
    0xfffff764 bit0 strobe), helpers 0x4bbc (16-bit RMW bit set/clear),
    0x2460 (saturating u16 add = debounce step), 0x3920/0x3934 (IRQ mask
    raise/restore),
  * pollers: 0x6744 vehicle_inputs_poll_pfdr_phdr (task[17] 0x60c8) latches
    PFDR/PHDR + expander ch0/1/2 into raw 0xffff9ed8/9eda/9edc/9edd/9ede and
    latches 0xffff9ec8/9eca/9ecc/9ecd/9ece, zeroes 0xffff9ed4/0xffff9ed0;
    0x6796 vehicle_inputs_sticky_update (task[8] 0x648e) 2-sample consensus,
  * consumers: oil pressure light 0x2bafc (direct 0x70ac(1), ch1 bit 0x80,
    debounce 16 calls ROM 0x775b8, counters 0xffffbc0e/0xffffbc10 ->
    0xffffbc0c), 0x2ba88 (ch1 bit 0x20 -> 0xffffbc04, ROM 0x775b4),
    oil pressure gauge 0x2bb7c (direct 0x70ac(2), ch2 bit 0, counters
    0xffffbc16/0xffffbc18 vs ROM 0x7bc78=625 / 0x7bc7a=2, engine_running gate
    0xffffa428 -> 0xffffbc14), 0x2bb74 (forces 0xffffbc14=1), CAN export
    0x28c52 ref_setOilPressureGaugeStatus (0xffffbc14 + 0xffffb6c8 ->
    0xffffbab0, packed into CAN 0x420 by 0x28be4), latch readers 0x2f868
    (ch1 bit2 -> 0xffffbdb8, active low), 0x24b64 (bit0 -> 0xffffb53b),
    0x1722e (bit1 -> diag block), 0x312f8 (bit3 -> 0xffffbf3d),
    0x32094 (bit6 -> 0xffffbf9c), 0x3d7be (ch2 bit2 -> 0xffffc637, direct),
  * gauge/light drive 0x2ae7c (reads 0xffffbc0c) / 0x2aa88 (0xffffbc04 +
    0xffffbc14).

Evidence: docs/investigations/60E15120_N3J1E/reviews/input_expander/
(README.md, REVIEW_NOTES.md, disasm_*.txt, rawbin_reverify_log.txt,
dyn_*.txt, cross_rom_check.txt, validation.json) — all pool words ROM-verified
against submodules/.../60E15120_N3J1E.bin (SHA-256 a7cd953c...). Also writes
metadata/input_expander_labels.json.
"""


from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'source_review_input_expander'


FUNCTIONS = [
    # address, alias, confidence, evidence
    ("00007188", "sci0_configure_sync_and_exchange_command", "high",
     "Same SCI0 setup as 0x70ac (pool 0x724c = 0x00b0 mask level; pool 0x724e = SCR0 0xf002, pool 0x7250 = 0x0080 MP bit, pool 0x7252 = SMR0 0xf000, pool 0x7254 = SDCR0 0xf006 = 0xf0, pool 0x7256 = BRR0 0xf001 = 4; PH select pools 0x7258 = 0x4000, 0x726c = 0x8000, PHDR pool 0x725a = 0xf72c, helper pool 0x7268 = 0x4bbc; config bytes pools 0x7270 = 0xffff9f35, 0x7274 = 0xffff9f34; IRQ pools 0x7264 = 0x3920, 0x7278 = 0x3934, delay pool 0x727c = 0x4c14; each ROM-verified), then 0x4bbc(PHDR 0xf72c, 0x4000, 1) and 0x4bbc(PHDR, 0x8000, 1) -> PH14=PH15=1 (pools 0x7256/0x7258/0x7262), r4 = byte@0xffff9f35 | byte@0xffff9f34, SCR0 |= 0x30, bsr 0x71ea -> sends that config byte. Callers 0xc7c6 (ref_setupCoilOutputs, 0xffff9f34 & 0xbf) and 0xca82 (update_serial_command_bits_3_to_5_and_send, &0xc7 | 0x20). Emulator: with 0xffff9f34=0x12, 0xffff9f35=0x40 the expander hook observed TDR0=0x52, PHDR=0xc180 (reviews/input_expander/dyn_expander_full.txt)."),
    ("00004bbc", "gpio_bit_set_clear_16", "high",
     "16-bit RMW helper: r3 = *r4; r6==0 ? r3 &= ~r5 : r3 |= r5; *r4 = r3 (0x4bbc-0x4bd0, ROM-verified). Used by 0x70ac/0x7188 for the PHDR 0xfffff72c channel select (masks 0x4000/0x8000 = PH14/PH15, pools 0x716a/0x7180) and by 0x71ea for the PGDR_W 0xfffff764 bit0 CS/latch strobe (pools 0x725c, r5=1 at 0x71fe/0x723a). Emulator: PHDR after 0x70ac(0/1/2) = 0x0180/0x4180/0x8180."),
    ("00002460", "saturating_add16", "high",
     "r0 = min(extu.w(r4)+extu.w(r5), 0xffff) (pool 0x2474 = 0x0000ffff, ROM-verified). Debounce counter step (r5=1) at all expander call sites 0x2bae/0x2bb26/0x2bb44/0x2bbe4/0x2bbf0 (pool 0x2460 in 0x2ba88/0x2bafc/0x2bb7c)."),
    ("0002bafc", "oil_pressure_light_debounce_update", "high",
     "Inherited ref_ label ref_writeOilPressureLight__. Calls 0x70ac(1) directly (pool 0x2bb68 = 0x70ac, r4=1 at 0x2bb0e), extu.b, tst 0x80 at 0x2bb12 (ch1 bit7 = oil pressure switch, active low, harness terminal 2E). Rise counter 0xffffbc0e / fall counter 0xffffbc10 (saturating +1 via 0x2460) vs threshold word ROM 0x775b8 = 0x0010 = 16 samples; bit7 clear sustained past the threshold sets 0xffffbc0c = 1, bit7 set sustained past it clears 0xffffbc0c (pools 0x2bb5e/0x2bb60/0x2bb64/0x2bb6c/0x2bb70). Emulator: bit7=0 x20 -> 0xffffbc0c=1, bit7=0x80 x20 -> 0 (dyn_expander_full.txt)."),
    ("0002ba88", "expander_ch1_bit5_debounce_update", "medium",
     "Calls 0x70ac(1) directly (pool 0x2baf0), tst 0x20 at 0x2ba9e (ch1 bit5). Counters 0xffffbc06/0xffffbc08 vs threshold ROM 0x775b4 = 0x0010 (16) -> flag 0xffffbc04 (active high). Emulator-verified polarity; vehicle-side meaning of bit5 unidentified (board routing D2)."),
    ("0002bb74", "oil_gauge_flag_force_set", "medium",
     "6-byte body at 0x2bb74: mov.b r3=1 -> 0xffffbc14 (pool 0x2bc04 = 0xbc14 sign-extends), rts r0=1. Called at 0x196e4 in FUN_00019640. Emulator: 0xffffbc14 = 1 after the call."),
    ("0002bb7c", "oil_pressure_gauge_debounce_update", "high",
     "Inherited ref_ label ref_writeOilPressureGauge__. Calls 0x70ac(2) directly (pool 0x2bc08, r4=2 at 0x2bb8c), tst 0x01 at 0x2bb90 (ch2 bit0). Gate: engine_running 0xffffa428 (pool 0x2bc06 = 0xa428 sign-extends) == 0 -> 0xffffbc14 forced 1 (delay slot 0x2bbae); else counters 0xffffbc16/0xffffbc18 vs ROM 0x7bc7a = 2 / 0x7bc78 = 0x0271 (625) drive 0xffffbc14. Emulator: engine off -> bc14=1; engine on, bit0 set -> 0xffffbc16 counts, bc14=0 (dyn_gauge_engine_running.txt, dyn_gauge_matrix.txt). Open: the r4==1 branches at 0x2bbb2/0x2bbd8 are unreachable (0x70ac leaves r4=0xff) - latent path, not fixed."),
    ("00028c52", "oil_pressure_gauge_can_status_update", "high",
     "Inherited ref_ label ref_setOilPressureGaugeStatus. Reads 0xffffbc14 (pool 0x28c8e) and 0xffffb6c8 (pool 0x28c90): byte at 0xffffbab0 (pool 0x28cac) = 1 if (bc14==0) OR (b6c8==1) else 0 (tst at 0x28c58, cmp/eq 1 at 0x28c64). Packed as byte +4 of the CAN 0x420 frame by ref_can420TXPack 0x28be4 (frame buffer 0xffffbaa4, queue via 0x99b0); refresh batch ref_updateCAN420Data 0x28c1c calls it at 0x28c2e. Emulator: (bc14,b6c8) = (1,1)->1, (0,1)->1, (1,0)->0."),
    ("00024b64", "expander_ch1_bit0_switch_read", "medium",
     "Reads ch1 latch 0xffff9ecd (pool 0x24c4a region), tst 0x1 at 0x24b6e, stores NOT bit0 to 0xffffb53b (also at 0x24b8c). Emulator: bit0=1 -> 0xffffb53b=0. Vehicle-side signal unidentified."),
    ("0001722e", "expander_ch1_bit1_diag_stage", "medium",
     "Reads ch1 latch 0xffff9ecd, tst 0x2 at 0x17268; folds the bit into a serial/diag data block staged from ROM 0xa8e8-0xa8f5/0xa914 to 0xffffa906/0xffffa8fa. Static only."),
    ("000312f8", "expander_ch1_bit3_switch_read", "medium",
     "Reads ch1 latch 0xffff9ecd, tst 0x8 at 0x31300, stores NOT bit3 to 0xffffbf3d (pool 0x31334; also 0x31318). Emulator: bit3=1 -> 0xffffbf3d=0."),
    ("00032094", "expander_ch1_bit6_switch_read", "medium",
     "Reads ch1 latch 0xffff9ecd, tst 0x40 at 0x3209c, stores NOT bit6 to 0xffffbf9c (pool 0x320b4). Emulator: bit6=1 -> 0xffffbf9c=0. Called from FUN_00019640 / FUN_00019ae8 batches."),
    ("0003d7be", "expander_ch2_bit2_switch_read", "medium",
     "Reads ch2 latch 0xffff9ece, tst 0x4 at 0x3d7c6, stores bit2 DIRECT (not inverted) to 0xffffc637 (pool 0x3d8b8). Emulator: bit2=1 -> 0xffffc637=1. Called from evap_pressure_frontend_batch 0x38e1c."),
    ("0002ae7c", "oil_light_gauge_drive_calc", "medium",
     "Reads debounced oil-light flag 0xffffbc0c (pool 0x2aeba) plus engine_running 0xffffa428 / key-on 0xffffaa68 / vss 0xffffbbb4, float-compares against ROM floats 0x75790/0x75794 -> writes drive value 0xffffbb9f (pool 0x2aed8). Called from FUN_0002a374 <- monitor_service_batch 0x11880 (task[12] chain)."),
    ("0002aa88", "oil_gauge_drive_calc", "medium",
     "Reads 0xffffbc04 (pool 0x2aaf2) and 0xffffbc14 (pool 0x2adde), float-compares against ROM floats 0x75768/0x75784/0x7577c/0x7578c -> gauge drive cells 0xffffbb9a/0xffffbb9b/0xffffbb88. Same batch chain as 0x2ae7c."),
]


RAM = [
    # address, alias, type, reader, evidence
    ("ffff9ecc", "vehicle_inputs_expander_ch0_latch", "uint8", "00006744",
     "Written by 0x6744 (pool 0x6868) from 0x70ac(0) and sticky-updated by 0x6796; raw copy 0xffff9edc (pool 0x6864). No consumer outside the pollers in this ROM (pool scan, reviews/input_expander/REVIEW_NOTES.md §3)."),
    ("ffff9ecd", "vehicle_inputs_expander_ch1_latch", "uint8", "00006744",
     "Written by 0x6744 (pool 0x6870) from 0x70ac(1); raw copy 0xffff9edd (pool 0x686c). Consumers: 0x2f868 bit2 -> 0xffffbdb8 (active low A/C), 0x24b64 bit0, 0x1722e bit1, 0x312f8 bit3, 0x32094 bit6 (pools 0x2f88c, 0x24c4a, 0x31334, 0x320b4)."),
    ("ffff9ece", "vehicle_inputs_expander_ch2_latch", "uint8", "00006744",
     "Written by 0x6744 (pool 0x6878) from 0x70ac(2); raw copy 0xffff9ede (pool 0x6874). Consumer: 0x3d7be bit2 -> 0xffffc637 (direct)."),
    ("ffff9edc", "vehicle_inputs_expander_ch0_prev", "uint8", "00006796",
     "Raw previous sample for the ch0 sticky update (pool 0x6864 in 0x6744, 0x67d4 region in 0x6796)."),
    ("ffff9edd", "vehicle_inputs_expander_ch1_prev", "uint8", "00006796",
     "Raw previous sample for the ch1 sticky update (pool 0x686c / 0x67f4 region)."),
    ("ffff9ede", "vehicle_inputs_expander_ch2_prev", "uint8", "00006796",
     "Raw previous sample for the ch2 sticky update (pool 0x6874 / 0x6810 region)."),
    ("ffff9ed4", "candidate_vehicle_inputs_scratch_dword_a", "uint32", "00006744",
     "Zeroed as a dword by 0x6744 (pool 0x687c); read in the 0x6796 tail (0x6824). Purpose unknown - candidate."),
    ("ffff9ed0", "candidate_vehicle_inputs_scratch_dword_b", "uint32", "00006744",
     "Zeroed as a dword by 0x6744 (pool 0x6880); read in the 0x6796 tail (0x6828). Purpose unknown - candidate."),
    ("ffffbc0c", "candidate_oil_pressure_low_debounced", "uint8", "0002ae7c",
     "Debounced oil-pressure-switch flag written by 0x2bafc (pools 0x2bb28-0x2bb48): ch1 bit7 (0x70ac(1), pool 0x2bb68) active low, 16-call debounce vs ROM 0x775b8 = 0x10, counters 0xffffbc0e/0xffffbc10. Read by 0x2ae7c. Emulator-verified (bit7 clear x20 -> 1)."),
    ("ffffbc0e", "candidate_oil_light_rise_counter", "uint16", "0002bafc",
     "Rise counter for 0xffffbc0c (pool 0x2bb60), saturating +1 via 0x2460 at 0x2bb30, compared >= ROM 0x775b8 = 16 at 0x2bb22."),
    ("ffffbc10", "candidate_oil_light_fall_counter", "uint16", "0002bafc",
     "Fall counter for 0xffffbc0c (pool 0x2bb64), saturating +1 via 0x2460 at 0x2bb4c, compared >= 16 at 0x2bb3e."),
    ("ffffbc04", "candidate_expander_ch1_bit5_debounced", "uint8", "0002aa88",
     "Debounced ch1 bit5 flag written by 0x2ba88 (threshold ROM 0x775b4 = 16, counters 0xffffbc06/0xffffbc08), active high; read by 0x2aa88. Vehicle-side meaning unidentified."),
    ("ffffbc06", "candidate_expander_ch1_bit5_counter_a", "uint16", "0002ba88",
     "Counter for 0xffffbc04 (pool 0x2baf6 region in 0x2ba88)."),
    ("ffffbc08", "candidate_expander_ch1_bit5_counter_b", "uint16", "0002ba88",
     "Counter for 0xffffbc04 (pool 0x2bafa region in 0x2ba88)."),
    ("ffffbc14", "candidate_oil_pressure_gauge_flag", "uint8", "00028c52",
     "Oil-pressure gauge flag: written by 0x2bb7c (ch2 bit0 via 0x70ac(2), engine_running 0xffffa428 gate, counters 0xffffbc16/0xffffbc18 vs ROM 0x7bc7a=2 / 0x7bc78=625) and forced to 1 by 0x2bb74; read by 0x28c52 and 0x2aa88."),
    ("ffffbc16", "candidate_oil_gauge_counter_a", "uint16", "0002bb7c",
     "Gauge counter (pool 0x2bc10 = 0xffffbc16 in 0x2bb7c), compared vs ROM 0x7bc7a = 2 at 0x2bbce."),
    ("ffffbc18", "candidate_oil_gauge_counter_b", "uint16", "0002bb7c",
     "Gauge counter (pool 0x2bc0c = 0xffffbc18 in 0x2bb7c), compared vs ROM 0x7bc78 = 0x0271 (625) at 0x2bbbe."),
    ("ffffbab0", "can420_oil_pressure_status_byte", "uint8", "00028be4",
     "CAN 0x420 frame byte +4: written by 0x28c52 (pool 0x28cac) = (0xffffbc14==0) || (0xffffb6c8==1); packed into the frame buffer 0xffffbaa4 by ref_can420TXPack 0x28be4 and queued via 0x99b0. Emulator-verified truth table."),
    ("ffff9f34", "candidate_expander_command_byte_a", "uint8", "00007188",
     "Expander config/command bits maintained by 0xc7c6 (ref_setupCoilOutputs, &0xbf) and 0xca82 (update_serial_command_bits_3_to_5_and_send, &0xc7|0x20); OR'd with 0xffff9f35 and sent by 0x7188 with PH14=PH15=1. Emulator: 0x12|0x40 -> TDR0=0x52."),
    ("ffff9f35", "candidate_expander_command_byte_b", "uint8", "00007188",
     "Second half of the 0x7188 config byte (OR'd with 0xffff9f34)."),
]


LOOKUP = [
    # original (export identifier), alias, evidence
]


CODE_ENTRY_POINTS = {
    "0x000070ac": {
        "alias": "sci0_gpio_expander_read",
        "evidence": "Entry of the expander channel read; inherited ref_ label ref_getFromGPIO_ is a misnomer (accepted alias sci0_gpio_expander_read already in the TSV). Channel select PH14/PH15 = PHDR bits 0x4000/0x8000 (pools 0x716a/0x7180), NOT PH13/PH14; command byte 0xff (pool 0x716e)."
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
        'pass': 'input_expander_labeling',
        'basis': BASIS,
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1) + emulator harness calls with a scripted SCI0 expander hook (reviews/input_expander/dyn_*.txt). Report: docs/subsystem-logic/input_expander_report.md. Evidence: docs/investigations/60E15120_N3J1E/reviews/input_expander/.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in FUNCTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in RAM},
        'lookup_aliases': {o: {'alias': al, 'evidence': ev} for o, al, ev in LOOKUP},
        'code_entry_points': CODE_ENTRY_POINTS,
        'rom_unchanged': True,
        'ghidra_database_updated': False,
        'notes': 'SCI0 input expander subsystem: transport 0x70ac/0x7188/0x71ea + helpers 0x4bbc/0x2460/0x3920/0x3934 (channel select PH14/PH15 = PHDR bits 0x4000/0x8000, NOT PH13/PH14); pollers 0x6744 (task[17] 0x60c8) / 0x6796 (task[8] 0x648e) latching raw 0xffff9ed8/9eda/9edc/edd/ede + latches 0xffff9ec8/9eca/9ecc/9ecd/9ece; oil pressure light 0x2bafc (ch1 bit7, 16-call debounce -> 0xffffbc0c), 0x2ba88 (ch1 bit5 -> 0xffffbc04), gauge 0x2bb7c (ch2 bit0 -> 0xffffbc14, engine-running gated) + 0x2bb74, CAN 0x420 export 0x28c52 -> 0xffffbab0 via 0x28be4; latch consumers 0x2f868/0x24b64/0x1722e/0x312f8/0x32094/0x3d7be; drive 0x2ae7c/0x2aa88. Cross-ROM: byte-identical bodies in all 10 stock ROMs (6 at same addresses, 4 relocated +0x24; reviews/input_expander/cross_rom_check.txt). Harness terminal 2E = oil pressure switch (pinout doc); package-pin hop is board routing (D2).',
    }
    (b / 'metadata/input_expander_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'ram_rows_added': added_ram,
        'lookup_rows_added': added_lut,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
