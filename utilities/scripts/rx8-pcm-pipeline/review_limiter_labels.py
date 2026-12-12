#!/usr/bin/env python3
"""Append reviewed limiter (rev limit / fuel cut / limp cap) aliases to the curated TSVs (idempotent).

Runs after review_sensor_acquisition_labels.py and before review_candidate_promotions.py
in scripts/rebuild.sh. Covers the limiter subsystem of 60E15120_N3J1E:

  * limit computation 0xe560 (writes 0xffffa448/0xffffa44c from tbl 0x68f48/0x68f80/0x68fa8/0x68fc4),
  * rev-limit state 0xeefa (ref_ calculateRevLimiterFuelCut label at 0xeefe; rpm hysteresis
    0xffffa4ab/0xffffa4ac, rev_limit_state a4a4/a4a5/a4a8),
  * the decision 0xe910 (limit = a44c+a448 minus coolant margins from 3D tbls 0x68fe0/0x68ffc;
    sole writer of the cut requests 0xffffa464/0xffffa465),
  * arbitration/dispatch 0xedc4 (accepted), 0x20df0 (pool word 0x20ffc = 0xedc4, param in
    {0,6,12,18}), bitmask build 0xe2d4 (accepted), accessor 0xff04,
  * consumers: 0xf960 (per-channel apply, tables 0x4e27c/0x4e2c8/0x4e2ce, thunk 0x84c2 ->
    0x8b4c), 0xf4d8/0xfb8c (injection event scheduler + cut update), spark chain
    0x12938/0x128ac/0x129c0/0x12dec in/around ignition task 0x142a4,
  * decel-cut requests 0x188a4/0x18aea (a96a/a96c -> 0x18cfe a964),
  * diag status 0x1de6c (b0c8-b0cf),
  * limp / demand cap 0x33040/0x33138 (0xffffc028 = clamp(c034+c038, 25, 100), read by
    0x193c4).

Evidence: docs/investigations/60E15120_N3J1E/reviews/limiter/ (rev_limit_request_side.md,
consumers_limp.md, ram_map_request_side.md, tables_limiter.md, cross_rom_and_docs.md,
disasm_*.txt, refs_scan.txt, dyn_e2d4.txt) — all pool words ROM-verified against
submodules/.../60E15120_N3J1E.bin (SHA-256 a7cd953c...). Also writes
metadata/limiter_labels.json.
"""


from pathlib import Path
import csv, json, sys

from paths import b, base, rom_file, ROOT  # legacy-layout shim (paths.py)
BASIS = 'source_review_limiter'


FUNCTIONS = [
    # address, alias, confidence, evidence
    ("0000e560", "rev_limit_base_calc", "high",
     "Sole writer of the limit cells 0xffffa448 = a458+a46c and 0xffffa44c = a454+a45c (0xe560 decompile). a468 = lookup_2d(decode_u16_affine(8.0,0,engine_running_timer 0xffffa424), tbl 0x68f48); a458 = a468 + modifiers (+5000 if 0xffffcca1, +10000 if dsc_mode_c 0xffffb2d0, +1500 if 0xffffa7b8); a46c = 2D tbl 0x68f80 (neutral) or 3D tbl 0x68fa8 (in gear, coolant 0xffffa98c x gear byte a461); a45c = 3D tbl 0x68fc4 clamped >= 200. Called from 0x211fe (fueling_condition_flags_task); the limit is consumed by 0xe910 as a44c+a448."),
    ("0000e910", "rev_limit_fuel_cut_decision", "high",
     "946 B. limit = 0xffffa44c + 0xffffa448 (pools 0xea26/0xea1e); coolant margins a484/a488 from 3D tbls 0x68fe0/0x68ffc (coolant 0xffffa98c x gear a461) subtracted; hysteresis flags a49a-a4a0; sole writer of the cut requests fuel_cut_request_b 0xffffa465 (pools 0xec66/0xedb2) and fuel_cut_request_a 0xffffa464 (pool 0xedae); a465 cleared when fuel_cut_allowed a964 || dsc_torque_limit_active b2cf || 0xffffcc71; counters a490-a498 saturate. Called from 0x2114a (<- dbw_task9_batch 0x1150e)."),
    ("0000eefa", "rev_limit_state_update", "high",
     "Entry 0xeefa; the inherited ref_ label calculateRevLimiterFuelCut sits at 0xeefe (2nd prologue instruction) - both addresses tied. rpm hysteresis: a4ab = rpm >= 5500.0 (clear < 5300.0; floats ROM 0x6c744/0x6c748), a4ac = rpm >= 9000.0 (clear < 8800.0; ROM 0x6c74c/0x6c750); pools 0xef56/0xef58/0xef5a = b548/a4ab/a4ac. Writes rev_limit_state_a/b/c 0xffffa4a4/a4a5/a4a8 (pools 0xef44/0xef46/0xef62; a4a8 saturate+1, compare thresholds 275/450 at ROM 0x6c736/0x6c738) gated on a4a6/a4aa/b53a. Called from fueling_main_task 0x20e40 at 0x20e78 via pool 0x21020 = 0x0000eefa (ROM w32-verified)."),
    ("00020df0", "fuel_cut_phase_dispatch", "high",
     "80 B. Raises the interrupt mask (pool 0x20ff8 = 0x3920); only for phase param in {0,6,12,18} (tests at 0x20e00-0x20e1a) calls fuel_cut_arbitration 0xedc4 via POOL WORD 0x20ffc = 0x0000edc4 (ROM w32-verified) with r4=param, then 0x4737a (pool 0x21000), 0x2ca10 (pool 0x21004), 0xf4d8 (pool 0x21008); restores SR via 0x3934. Sole caller 0x11b7e at 0x11b8e (ref_task1_ 0x65f6 chain). This pool word is the limiter-patcher repoint site."),
    ("0000f960", "fuel_cut_channel_apply", "high",
     "146 B; replaces the inherited ref_ hypothesis ref_somethingFuelCutRelated (body now fully traced). mask = fuel_cut_bitmask_get() at 0xf976; if (mask & u16[PTR_DAT_0004e27c + 2*param]) != 0 the injector pulse writes are skipped (early return); else for i in 0..2 with DAT_0004e2ce[3*param+i]==1 calls thunk 0x84c2 (4-byte body a343 0009 = bra 0x8b4c, ROM-verified) -> 0x8b4c injector_pulse_program with channel id DAT_0004e2c8[3*param+i] and r5 = int(fr4/0.25) (float ROM 0xfa90 = 0.25); then sets 0xffffa56c = 1 via tail 0xfa06. Callers 0xf91e (<- 0x21106 <- 0x11c78) and 0x21124 (<- 0x11c84)."),
    ("0000ff04", "fuel_cut_bitmask_get", "high",
     "6-byte accessor: mov.w @(0x10000,pc),r3 (pool 0x10000 = 0xa430, ROM-verified); rts; mov.w @r3,r0 (delay slot) - returns 0xffffa430. Sole reader of the bitmask besides the store in 0xe2d4; callers 0xf658 (0xf4d8) and 0xf976 (0xf960)."),
    ("0000f4d8", "injection_event_scheduler", "high",
     "718 B. At 0xf658 calls 0xff04 and caches a430 into 0xffffa56e; on change calls 0xfb8c (0xf670) to rebuild per-event cut state; per-event cut byte at 0xffffa4b4 + i*0x58 + 1 = (u16[PTR_DAT_0004e27c + 2*event[0xc]] & a56e) != 0 (0xf6b8 region); pulse computation/scheduling (fn-ptr table PTR_FUN_0004e2a8) runs only when the cut byte == 0. Called every phase from 0x20df0 (pool 0x21008)."),
    ("0000fb8c", "injection_event_cut_update", "high",
     "324 B. Walks the injection event structs at 0xffffa4b4 (stride 0x58); when the per-event cut byte disagrees with a430 & PTR_DAT_0004e27c[event[0xc]] and the event angle is already past, calls injector_channel_disable 0x85e4 (clears the per-injector enable at 0xffffa017 and the channel TIER bit) or releases the event. Called from 0xf4d8 at 0xf670."),
    ("00008b4c", "injector_pulse_program", "high",
     "440 B. Per-channel ATU-II injector pulse scheduler (DCNT8A/TIER8/TSR8/DSTR, channel arrays 0xffffa010/a014/a018, latency 0xffffa094); reached via thunk 0x84c2 from 0xf960 (fuel_cut_channel_apply) and used across the fueling chain for pulse writes."),
    ("00012938", "spark_cut_latch_update", "high",
     "Reads fuel_cut_flag_a/b a444/a445 (pools 0x12a16/0x12a18, ROM-verified) and rpm b548 (pool 0x12a1a); computes spark_cut_latch a68a = 1 iff (b534==1 || ca4c==1) && aa62==1 && a fuel-cut flag released on this call (prev mirrors a69f/a6a0 stored at 0x129b6-0x129be) && rpm >= 2000.0 (ROM 0x72314) && rpm drop since last call <= 40.0 (ROM 0x72310). Called from ignition_timing_main_task 0x142a4 at 0x1430e (pool 0x144e4)."),
    ("000128ac", "spark_cut_enable_calc", "high",
     "Computes spark_cut_active a689 = (0xffffad18 != 0 && a684 != 0 && a68a == 1); a684 is a countdown set to 0xfa (ROM word 0x72308) while vehicle speed 0xffffbbb4 > 0. Called from 0x1447a at 0x14484 (pool 0x145b8 region)."),
    ("000129c0", "per_rotor_timing_cut", "high",
     "472 B. Forces the per-rotor timing terms 0xffffa67c/a680 to 0 when b53a==1 || a69c!=0 || a689==1 || rpm <= a7ac+10, and directly when a444==1 && a445==1; tail clamps max(x,0) via 0x23e4 (0x12be8-0x12bfa). Called from 0x1447a at 0x14496; a67c/a680 are scaled into a66c/a670 by timing_trim_scale_calc 0x12e60 and subtracted at 0x125bc/0x125f6."),
    ("00012dec", "fuel_cut_trim_countdown", "medium",
     "Reads the diag cut flags b0cc (any of a444/a445) / b0cd (both) produced by 0x1de6c and runs the a688 countdown feeding the a698 trim-scale lookup of 0x12e60. Called from 0x142a4 at 0x14316 (pool 0x144e8)."),
    ("00033040", "limp_home_monitor", "high",
     "Limp latch c030: threshold c02c = 500.0 default or tbl 0x793e0/0x793e4/0x793e8 selected by mode 0xffffbff3 in {1,5,6} and 0xffffbfe4; c042 = (bfa0 >= c02c); latch cleared when c042==0 || b53a==1 || (c030==1 && a9b4 < c028); reads throttle_demand_limiter c028 at 0x330e4. Runs in dbw_control_batch 0x22f86."),
    ("00033138", "limp_demand_cap_calc", "high",
     "Writes DAT_ffffc028 = clamp(c034+c038, 25.0, 100.0) at 0x3317c/0x3324c (25% = limp-home floor). Read by throttle_percent_and_demand_calc 0x193c4 at 0x1949c as the outer demand cap (a9bc = min(min(max(a9b4, cruise bcf8), c028), a914==1 ? 13.5 : 100)) and by 0x33040 at 0x330e4. Runs in 0x22f86."),
    ("000188a4", "decel_cut_request_a_calc", "high",
     "Hysteresis flags a978 (vss >= 3), a979 (coolant >= 105), a97a (rpm >= 5000), a97b (rpm >= 1000); writes decel_cut_request_a 0xffffa96a. Called from fueling_slow_task 0x21246."),
    ("00018aea", "decel_cut_request_b_calc", "high",
     "Hysteresis flags a980 (rpm >= 8500 / < 8400), a981 (3000/2900), a982/a983 (1300/1200); writes decel_cut_request_b 0xffffa96c. Called from 0x21434 (<- dtc_fault_service_batch 0x118d0)."),
    ("0001de6c", "fuel_cut_status_flags", "medium",
     "Computes the diagnostic cut-status flags b0c8-b0cf from a444/a445, a4a4/a4a5, a964, c99c, cc71, ca45, cdbe-cdc1 (+bc83/cc70): b0cc = any of a444/a445, b0cd = both, b0ce/b0cf = any/both of a4a4/a4a5; then rebuilds the shared bitmask via jmp 0xe2d4 at 0x1e058 (r4=1). Called from 0x2114a; readers include 0x12dec, misfire monitor 0x26d70, catalyst monitor 0x43b2c and the CAN/UDS path."),
]


RAM = [
    # address, alias, type, reader, evidence
    ("ffffa430", "fuel_cut_bank_bitmask", "uint16", "0000ff04",
     "Stored by mov.w at 0xe438 (pool 0xe43e = 0xa430, ROM-verified). bit0 = bank-A cut, bit1 = bank-B cut. Bank A = OR(a444, a4a4, a964, c99c, cc71, bc86, cc72, ca45, cdbe, cdbf, cdc0, cdc1) OR c1d0==0 (immo unauthorized); bank B = same with a445/a4a5/bc87/cc73 (pools 0xe3ee-0xe43c, ROM-verified). Polarity emulator-verified: bit set = cut (reviews/limiter/dyn_e2d4.txt)."),
    ("ffffa448", "rev_limit_base_dynamic", "float", "0000e910",
     "Written only by rev_limit_base_calc 0xe560 (a458+a46c); read by 0xe910 (pool 0xea1e) as part of limit = a44c+a448."),
    ("ffffa44c", "rev_limit_base_static", "float", "0000e910",
     "Written only by 0xe560 (a454+a45c, a454 = 300.0 not cranking / 500.0 cranking, a45c = 3D tbl 0x68fc4 clamped >= 200); read by 0xe910 (pool 0xea26)."),
    ("ffffa484", "rev_limit_coolant_margin_a", "float", "0000e910",
     "3D tbl 0x68fe0 (x coolant 0xffffa98c, y gear a461) loaded at 0xe9a4-0xe9c0; subtracted from the limit (warm-up derate, up to 300 rpm cold/low gear; data 0x6c61c)."),
    ("ffffa488", "rev_limit_coolant_margin_b", "float", "0000e910",
     "3D tbl 0x68ffc (same axes); second margin subtracted from the limit (data 0x6c6d4; identical cells to 0x6c61c in this ROM)."),
    ("ffffa4ab", "rpm_above_5500_flag", "uint8", "0000eefa",
     "Pool 0xef58; set when rpm >= 5500.0 (float ROM 0x6c744), cleared below 5300.0 (0x6c748 = 200.0) - soft rev-limit hysteresis."),
    ("ffffa4ac", "rpm_above_9000_flag", "uint8", "0000eefa",
     "Pool 0xef5a; set when rpm >= 9000.0 (float ROM 0x6c74c), cleared below 8800.0 (0x6c750 = 200.0) - hard rev-limit hysteresis."),
    ("ffffa56e", "fuel_cut_bitmask_mirror", "uint16", "0000f4d8",
     "Cached copy of a430 written at 0xf658 in 0xf4d8; change triggers the 0xfb8c cut-state rebuild."),
    ("ffffa56c", "fuel_cut_applied_flag", "uint8", "0000f960",
     "Set to 1 via the 0xfa06 tail at the end of 0xf960 after the per-channel cut/pulse apply."),
    ("ffffa67c", "rotor_a_timing_term", "float", "000129c0",
     "Per-rotor timing accumulator forced to 0 by 0x129c0 on spark cut (a689==1 or a444&&a445); scaled into a66c by timing_trim_scale_calc 0x12e60, subtracted at 0x125bc."),
    ("ffffa680", "rotor_b_timing_term", "float", "000129c0",
     "Second per-rotor timing accumulator, same handling as a67c; scaled into a670, subtracted at 0x125f6."),
    ("ffffa68a", "spark_cut_latch", "uint8", "000128ac",
     "Computed by 0x12938 from the a444/a445 release edge at rpm >= 2000 with rpm drop <= 40 (consts ROM 0x72310/0x72314)."),
    ("ffffa689", "spark_cut_active", "uint8", "000129c0",
     "Computed by 0x128ac = (ad18 != 0 && a684 != 0 && a68a == 1); gates the a67c/a680 zeroing in 0x129c0."),
    ("ffffc028", "throttle_demand_limiter", "float", "000193c4",
     "Written only by limp_demand_cap_calc 0x33138 (stores at 0x3317c/0x3324c): c028 = clamp(c034+c038, 25.0, 100.0) - the limp-home demand floor is 25%. Read by 0x193c4 at 0x1949c as the outer cap of throttle demand a9bc and by 0x33040 at 0x330e4."),
    ("ffffa461", "current_gear_byte", "uint8", "0000e910",
     "Written by 0xe560: AT -> current_gear 0xffffbc3d, MT -> 1 (bc41 set) or 2; decodes the y axis (gear 1..6) of the 3D margin tables 0x68fe0/0x68ffc/0x68fa8."),
]


LOOKUP = [
    # original (export identifier), alias, evidence
    ("PTR_DAT_0004e27c", "tbl_injector_channel_bitmask_0004e27c",
     "16 u16 cells 0x0001,0x0002,...,0x8000 + 0x0000 terminator at ROM 0x4e27c-0x4e29c (verified); per-channel cut bitmask (1<<ch), indexed by channel/stage; refs 0xf6b8/0xf990/0xfbc8/0xf994 in 0xf4d8/0xf960."),
    ("DAT_0004e2c8", "tbl_injector_channel_select_0004e2c8",
     "3 channel-id bytes per phase (stride 3*param): ch0 = 00 01 02, ch1 = 03 04 05, ... (ROM 0x4e2c8.., verified); passed to 0x8b4c via thunk 0x84c2; refs 0xf3d0/0xf466/0xf9a8."),
    ("DAT_0004e2ce", "tbl_injector_channel_enable_0004e2ce",
     "Matching per-entry enable bytes (byte == 1 -> program the pulse for that channel); refs 0xf3d0/0xf466/0xf9b6-0xf9c2."),
]


CODE_ENTRY_POINTS = {
    "0x00020ffc": {
        "alias": "fuel_cut_arbitration_call_pool_word",
        "evidence": "u32 at ROM 0x20ffc = 0x0000edc4 (byte-verified): the call target pool word used by 0x20df0 to jsr fuel_cut_arbitration for phase param in {0,6,12,18}. This is the repoint site of the upstream limiter-behavior patcher (reviews/limiter/README.md)."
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
        'pass': 'limiter_labeling',
        'basis': BASIS,
        'source': 'Static analysis of reverse-engineered/decompiled/60E15120_N3J1E + reverse-engineered/disassembly/60E15120_N3J1E/firmware_disassembly.asm + raw ROM bytes (submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin, SHA-256 a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1) + emulator harness calls (reviews/limiter/dyn_e2d4.txt). Report: docs/subsystem-logic/limiter_report.md. Evidence: docs/investigations/60E15120_N3J1E/reviews/limiter/.',
        'function_aliases': {a: {'alias': al, 'confidence': c, 'evidence': ev} for a, al, c, ev in FUNCTIONS},
        'ram_aliases': {a: {'alias': al, 'type': t, 'reader': r, 'evidence': ev} for a, al, t, r, ev in RAM},
        'lookup_aliases': {o: {'alias': al, 'evidence': ev} for o, al, ev in LOOKUP},
        'code_entry_points': CODE_ENTRY_POINTS,
        'rom_unchanged': True,
        'ghidra_database_updated': False,
        'notes': 'Limiter subsystem: rev limit (limit base 0xe560, state 0xeefa, decision 0xe910, requests a464/a465), fuel-cut arbitration 0xedc4 + bitmask 0xe2d4 -> a430, consumers (fuel: 0xf960/0xf4d8/0xfb8c/0x8b4c; spark: 0x12938/0x128ac/0x129c0), decel-cut requests 0x188a4/0x18aea -> 0x18cfe, diag status 0x1de6c, limp demand cap 0x33040/0x33138 -> 0xffffc028. Cross-ROM: same limiter body in 8/10 stock ROMs (relocated), different body in the 60E32000 pair; bitmask builder shared corpus-wide (reviews/limiter/cross_rom_and_docs.md).',
    }
    (b / 'metadata/limiter_labels.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')

    print(json.dumps({
        'function_rows_added': added_fn,
        'ram_rows_added': added_ram,
        'lookup_rows_added': added_lut,
        'function_rows_total': val['function_annotations'],
        'ram_rows_total': val['ram_aliases'],
    }, indent=2))


if __name__ == '__main__':
    main()
