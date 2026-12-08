"""Limiter (rev limit / fuel cut / limp demand cap): static binary-level checks for the
60E15120_N3J1E limiter report (docs/subsystem-logic/limiter_report.md).

Covers the limit computation 0xe560, rev-limit state 0xeefa, the decision 0xe910,
the phase dispatch 0x20df0 (pool word 0x20ffc = 0xedc4), arbitration 0xedc4,
bitmask build 0xe2d4, accessor 0xff04, consumers 0xf960/0xf4d8/0xfb8c/0x8b4c,
the spark-cut chain 0x12938/0x128ac/0x129c0, decel cut 0x188a4/0x18aea/0x18cfe,
diag status 0x1de6c, limp cap 0x33040/0x33138 -> 0xffffc028, the callgraph edges,
and the labels JSON <-> accepted TSV coverage + export integration of the new aliases.

Run: python -m pytest tests/test_limiter.py
"""

import csv
import hashlib
import json
import os
import struct
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROM_PATH = os.path.join(
    ROOT, "submodules", "Mazda_RX8_PCM_ReverseEngineering",
    "Stock_ROMs", "60E15120_N3J1E.bin")
DEC = os.path.join(ROOT, "reverse-engineered", "decompiled", "60E15120_N3J1E")
LAB = os.path.join(ROOT, "data", "labels", "60E15120_N3J1E",
                   "limiter_labels.json")
SR = os.path.join(ROOT, "docs", "investigations", "60E15120_N3J1E",
                  "labeling", "source_review")

ROM = open(ROM_PATH, "rb").read()
ROM_SHA = "a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1"


def u16(a):
    return struct.unpack(">H", ROM[a:a + 2])[0]


def u32(a):
    return struct.unpack(">I", ROM[a:a + 4])[0]


def f32(a):
    return struct.unpack(">f", ROM[a:a + 4])[0]


def test_rom_hash_and_size():
    assert len(ROM) == 0x80000
    assert hashlib.sha256(ROM).hexdigest() == ROM_SHA


# --- 0x20df0 fuel_cut_phase_dispatch: pool word 0x20ffc = 0xedc4 (patcher site) --

def test_phase_dispatch_pools():
    assert u32(0x20FFC) == 0x0000EDC4      # jsr fuel_cut_arbitration via pool word
    assert u32(0x21000) == 0x0004737A
    assert u32(0x21004) == 0x0002CA10
    assert u32(0x21008) == 0x0000F4D8      # injection_event_scheduler
    assert u32(0x20FF8) == 0x00003920      # IRQ-mask helper
    assert u32(0x21020) == 0x0000EEFA      # 0x20e40 calls rev_limit_state_update


# --- 0xff04 fuel_cut_bitmask_get ------------------------------------------------

def test_bitmask_accessor():
    assert ROM[0xFF04:0xFF0A] == bytes.fromhex("937c000b6031")
    assert u16(0x10000) == 0xA430          # pool -> 0xffffa430


# --- 0xe2d4 fuel_cut_bitmask_build pools ----------------------------------------

def test_bitmask_build_pools():
    bank_a = [u16(a) for a in range(0xE3EE, 0xE408, 2)]
    assert bank_a == [0xA444, 0xA4A4, 0xA964, 0xC99C, 0xCC71, 0xBC86,
                      0xCC72, 0xCA45, 0xCDBE, 0xCDBF, 0xCDC0, 0xCDC1, 0xC1D0]
    # bank-B-specific flag pools (shared flags reuse the bank-A pool words)
    for a, w in [(0xE408, 0xA445), (0xE40A, 0xA4A5), (0xE40C, 0xBC87),
                 (0xE40E, 0xCC73), (0xE43A, 0xCDC1), (0xE43C, 0xC1D0)]:
        assert u16(a) == w, hex(a)
    assert u16(0xE438) == 0x2341           # mov.w r4,@r3 (store)
    assert u16(0xE43E) == 0xA430           # store pool -> 0xffffa430


# --- 0xedc4 fuel_cut_arbitration long pools + tail jmp ---------------------------

def test_arbitration_pools():
    assert u16(0xEE4A) == 0xA444           # fuel_cut_flag_a
    assert u16(0xEE4C) == 0xA445           # fuel_cut_flag_b
    assert u32(0xEE50) == 0xFFFFA464       # fuel_cut_request_a
    assert u32(0xEE54) == 0xFFFFA465       # fuel_cut_request_b
    assert u32(0xEE58) == 0xFFFFA4A3       # prev mirror B
    assert u32(0xEE5C) == 0xFFFFA4A2       # prev mirror A
    assert u32(0xEE60) == 0x0000E2D4       # tail jmp fuel_cut_bitmask_build


# --- 0xe910 rev_limit_fuel_cut_decision pools ------------------------------------

def test_decision_pools():
    assert u16(0xEA1E) == 0xA448           # rev_limit_base_dynamic
    assert u16(0xEA26) == 0xA44C           # rev_limit_base_static
    assert u16(0xEA14) == 0xB548           # engine_speed_rpm
    assert u16(0xEA1A) == 0xA98C           # coolant (3D x-axis)
    assert u16(0xEC66) == 0xA465           # request B store
    assert u16(0xEDAE) == 0xA464           # request A store
    assert u16(0xEDB2) == 0xA465


# --- 0xeefa rev_limit_state_update pools + constants ------------------------------

def test_state_update_pools_and_constants():
    assert u16(0xEF44) == 0xA4A4
    assert u16(0xEF46) == 0xA4A5
    assert u16(0xEF56) == 0xB548
    assert u16(0xEF58) == 0xA4AB           # rpm_above_5500_flag
    assert u16(0xEF5A) == 0xA4AC           # rpm_above_9000_flag
    assert u16(0xEF62) == 0xA4A8
    assert f32(0x6C744) == 5500.0 and f32(0x6C748) == 200.0
    assert f32(0x6C74C) == 9000.0 and f32(0x6C750) == 200.0
    assert u16(0x6C736) == 275 and u16(0x6C738) == 450


# --- 0x12938 spark_cut_latch_update pools + constants -----------------------------

def test_spark_cut_latch_pools():
    assert u16(0x12A16) == 0xA444
    assert u16(0x12A18) == 0xA445
    assert u16(0x12A1A) == 0xB548
    assert f32(0x72310) == 40.0 and f32(0x72314) == 2000.0
    assert u16(0x72308) == 0x00FA


# --- 0xf960 fuel_cut_channel_apply: thunk, tables, divisor ------------------------

def test_channel_apply_tables():
    assert ROM[0x84C2:0x84C6] == bytes.fromhex("a3430009")   # bra 0x8b4c
    assert f32(0xFA90) == 0.25
    assert [u16(a) for a in range(0x4E27C, 0x4E29E, 2)] == \
        [1 << i for i in range(16)] + [0]
    assert ROM[0x4E2C8:0x4E2CE] == bytes.fromhex("000102030405")


# --- callgraph edges --------------------------------------------------------------

def _callgraph():
    with open(os.path.join(DEC, "callgraph.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        return {(r["caller"], r["callee"]) for r in csv.DictReader(fh, delimiter="\t")}


def test_callgraph_limiter_edges():
    cg = _callgraph()
    assert ("00020df0", "0000edc4") in cg          # fuel_cut_phase_dispatch -> arbitration
    assert ("00020df0", "0000f4d8") in cg          # -> injection_event_scheduler
    assert ("00020df0", "0002ca10") in cg
    assert ("00020df0", "0004737a") in cg
    assert ("00011b7e", "00020df0") in cg
    assert ("0000edc4", "0000e2d4") in cg          # tail call to bitmask build
    assert ("00020e40", "0000eefa") in cg          # fueling_main_task -> state update
    assert ("000142a4", "00012938") in cg          # ignition task -> spark_cut_latch
    assert ("000142a4", "00012dec") in cg
    assert ("000142a4", "00012e60") in cg
    assert ("0001447a", "000128ac") in cg
    assert ("0001447a", "000129c0") in cg
    assert ("0000f4d8", "0000fb8c") in cg          # event scheduler -> cut update
    assert ("0000f4d8", "0000ff04") in cg          # -> bitmask accessor
    assert ("0000f960", "0000ff04") in cg
    assert ("0000f960", "000084c2") in cg          # thunk -> injector_pulse_program
    assert ("00021246", "00018cfe") in cg          # fueling_slow_task -> rpm_condition
    assert ("00021434", "00018aea") in cg          # -> decel_cut_request_b_calc


# --- labels JSON <-> TSV coverage and export integration --------------------------

def test_labels_json_matches_tsv():
    rec = json.load(open(LAB, encoding="utf-8"))
    with open(os.path.join(SR, "accepted_function_aliases.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        fn_tsv = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    with open(os.path.join(SR, "accepted_ram_aliases.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        ram_tsv = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    with open(os.path.join(SR, "accepted_lookup_aliases.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        lut_tsv = {(r["original"], r["alias"]) for r in csv.DictReader(fh, delimiter="\t")}
    for addr, e in rec["function_aliases"].items():
        assert fn_tsv.get(addr) == e["alias"], (addr, e["alias"], fn_tsv.get(addr))
        assert e["evidence"].strip()
    for addr, e in rec["ram_aliases"].items():
        assert ram_tsv.get(addr) == e["alias"], addr
        assert e["evidence"].strip()
    for orig, e in rec["lookup_aliases"].items():
        assert (orig, e["alias"]) in lut_tsv, orig


def test_export_integration():
    with open(os.path.join(DEC, "function_index.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        idx = {r["address"]: r["name"] for r in csv.DictReader(fh, delimiter="\t")}
    expect = {
        "0000e560": "rev_limit_base_calc",
        "0000e910": "rev_limit_fuel_cut_decision",
        "0000eefa": "rev_limit_state_update",
        "00020df0": "fuel_cut_phase_dispatch",
        "0000ff04": "fuel_cut_bitmask_get",
        "0000f960": "fuel_cut_channel_apply",
        "0000f4d8": "injection_event_scheduler",
        "0000fb8c": "injection_event_cut_update",
        "00008b4c": "injector_pulse_program",
        "00012938": "spark_cut_latch_update",
        "000128ac": "spark_cut_enable_calc",
        "000129c0": "per_rotor_timing_cut",
        "000188a4": "decel_cut_request_a_calc",
        "00018aea": "decel_cut_request_b_calc",
        "00033040": "limp_home_monitor",
        "00033138": "limp_demand_cap_calc",
    }
    for a, n in expect.items():
        assert idx[a] == n, (a, idx.get(a), n)
    with open(os.path.join(DEC, "symbols.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        syms = {r["address"]: r["name"] for r in csv.DictReader(fh, delimiter="\t")}
    for a, n in [("ffffa430", "fuel_cut_bank_bitmask_ffffa430"),
                 ("ffffa448", "rev_limit_base_dynamic_ffffa448"),
                 ("ffffa44c", "rev_limit_base_static_ffffa44c"),
                 ("ffffc028", "throttle_demand_limiter_ffffc028"),
                 ("ffffa4ab", "rpm_above_5500_flag_ffffa4ab"),
                 ("ffffa4ac", "rpm_above_9000_flag_ffffa4ac")]:
        assert syms[a] == n, (a, syms.get(a), n)


# --- generator idempotency (AGENTS.md rule 6d) -------------------------------------

def test_generators_idempotent_on_committed_artifacts():
    """Re-running the label pass and the raw-bin verifier must not change the
    committed artifacts (rawbin log compared CRLF-normalized: the verifier
    writes CRLF, git stores LF under text=auto)."""
    lab_json = os.path.join(ROOT, "data", "labels", "60E15120_N3J1E",
                            "limiter_labels.json")
    tsv_fn = os.path.join(SR, "accepted_function_aliases.tsv")
    tsv_ram = os.path.join(SR, "accepted_ram_aliases.tsv")
    tsv_lut = os.path.join(SR, "accepted_lookup_aliases.tsv")
    log = os.path.join(ROOT, "docs", "investigations", "60E15120_N3J1E",
                       "reviews", "limiter", "rawbin_reverify_log.txt")
    before = {p: open(p, "rb").read() for p in (lab_json, tsv_fn, tsv_ram, tsv_lut, log)}
    pipe = os.path.join(ROOT, "utilities", "scripts", "rx8-pcm-pipeline")
    subprocess.run([sys.executable, os.path.join(pipe, "review_limiter_labels.py")],
                   check=True, cwd=ROOT, capture_output=True)
    subprocess.run([sys.executable, os.path.join(pipe, "verify_limiter_chain.py"),
                    "--write"], check=True, cwd=ROOT, capture_output=True)
    for p, old in before.items():
        new = open(p, "rb").read()
        if p.endswith("rawbin_reverify_log.txt"):
            assert new.replace(b"\r\n", b"\n") == old.replace(b"\r\n", b"\n"), p
        else:
            assert new == old, p
