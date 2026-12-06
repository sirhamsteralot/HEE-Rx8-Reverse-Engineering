"""Sensor acquisition / A/D front end: static binary-level checks for the
60E15120_N3J1E subsystem report (docs/subsystem-logic/sensor_acquisition_report.md).

Covers the A/D register block (three banks, result words), the blocking sweep
0x6884 and its state-cell seeds, the staged scan state machine 0x6a4c with its
harvest (0x6b94 / 0x6c4c / 0x6cdc) and start routines (0x6d7c / 0x6de2 / 0x6ec4),
the three end-of-conversion vectors (190/194/196) and their bodies, the
external-trigger arm 0x6f16, the single-channel bank-2 read 0x6fb0, the
per-sensor scaling constants and window bounds, the callgraph edges, and the
labels JSON <-> accepted TSV coverage plus export integration of the aliases.

Run: python -m pytest tests/test_sensor_acquisition.py
"""

import csv
import hashlib
import json
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROM_PATH = os.path.join(
    ROOT, "submodules", "Mazda_RX8_PCM_ReverseEngineering",
    "Stock_ROMs", "60E15120_N3J1E.bin")
DEC = os.path.join(ROOT, "reverse-engineered", "decompiled", "60E15120_N3J1E")
LAB = os.path.join(ROOT, "data", "labels", "60E15120_N3J1E",
                   "sensor_acquisition_labels.json")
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


def body_words(addr):
    """Instruction words inside a function's body, per function_index.tsv."""
    with open(os.path.join(DEC, "function_index.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        index = {int(r["address"], 16): int(r["body_bytes"])
                 for r in csv.DictReader(fh, delimiter="\t")}
    size = index[addr]
    return {u16(addr + off) for off in range(0, size, 2)}


def test_rom_hash_and_size():
    assert len(ROM) == 0x80000
    assert hashlib.sha256(ROM).hexdigest() == ROM_SHA


# --- register block ----------------------------------------------------------

def test_banked_result_and_control_addresses():
    # banked result offsets: ADDRn at 2n / 0x20+2(n-12) / 0x40+2(n-24)
    assert u16(0x6C28) == 0xF800           # 0x6b94 copy pool: ADDR0H (AN0)
    assert u16(0x6C16) == 0xF816           # 0x6b94 copy pool: ADDR11H (AN11)
    assert u16(0x6D4E) == 0xF836           # 0x6c4c copy pool: ADDR23H (AN23)
    assert u16(0x6D62) == 0xF84E           # 0x6cdc copy pool: ADDR31H (AN31)
    assert u16(0x6D66) == 0xF848           # 0x6cdc copy pool: ADDR28H (coolant)
    assert u16(0x6D6C) == 0xF840           # 0x6cdc copy pool: ADDR24H (AN24)


# --- path A: blocking full sweep 0x6884 -------------------------------------

def test_sweep_scan_bytes_and_state_seeds():
    words = body_words(0x6884)
    assert 0xE733 in words                # mov #0x33,r7 (bank0, reused for bank1)
    assert 0xE22B in words                # mov #0x2b,r7 (bank2)
    assert 0xC9DF in words                # and #0xdf -> clear ADST
    assert 0xCB20 in words                # or #0x20 -> set ADST
    assert u16(0x6A06) == 0x0080          # ADF poll mask
    assert u32(0x6A1C) == 0xFFFF9EE4      # destination base
    assert u16(0x6A04) == 0x00FF          # seeds the bump cell with 0xff
    assert u32(0x6A18) == 0xFFFF9F29      # group-stuck flag base


# --- end-of-conversion vectors ----------------------------------------------

def test_eoc_vectors_and_trampolines():
    assert u32(0xD2C0) == 0x7FC50         # VBR
    assert u32(0x7FF48) == 0x2F38         # vec 190 (offset 0x2f8) bank0 EOC
    assert u32(0x7FF58) == 0x2F50         # vec 194 (offset 0x308) bank1 EOC
    assert u32(0x7FF60) == 0x2F68         # vec 196 (offset 0x310) bank2 EOC
    assert u32(0x2F4C) == 0x3238 and u32(0x2F48) == 0x5CE2
    assert u32(0x2F64) == 0x3238 and u32(0x2F60) == 0x5CFE
    assert u32(0x2F7C) == 0x3238 and u32(0x2F78) == 0x5D0A


def test_eoc_bodies_clear_their_own_adcsr():
    # 9333 6030 c97f d21d 422b 2300  -> r3 = 0xf818 (ADCSR0), clear bit 7, jmp pool
    assert ROM[0x5CE2:0x5CEA] == bytes.fromhex("93336030c97fd21d")
    assert u16(0x5D4C) == 0xF818
    assert ROM[0x5CFE:0x5D06] == bytes.fromhex("93276030c97fd218")
    assert u16(0x5D50) == 0xF838
    assert ROM[0x5D0A:0x5D12] == bytes.fromhex("93226030c97fd216")
    assert u16(0x5D52) == 0xF858
    assert u32(0x5D60) == 0x6B5C          # bank0 tail: rts; nop
    assert u32(0x5D68) == 0x6B60          # bank1 tail: pair service
    assert u32(0x5D6C) == 0x6B90          # bank2 tail: rts; nop
    assert ROM[0x6B5C:0x6B60] == bytes.fromhex("000b0009")
    assert ROM[0x6B90:0x6B94] == bytes.fromhex("000b0009")


# --- path B: staged scan ----------------------------------------------------

def test_state_machine_pools():
    assert u32(0x6AEC) == 0xFFFF9F29
    assert u32(0x6AFC) == 0xFFFF9F25
    assert u32(0x6B00) == 0xFFFF9F26
    assert u32(0x6C48) == 0xFFFF9EE4
    assert u32(0x6D70) == 0xFFFF9F2C
    assert u32(0x6D74) == 0xFFFF9EE4
    assert u32(0x6D78) == 0xFFFF9F2F
    assert u32(0x6E78) == 0xFFFF9F29
    assert u32(0x6E7C) == 0xFFFF9F2C
    assert u32(0x6FA8) == 0xFFFF9F2F


def test_group_start_immediates():
    bank0 = body_words(0x6D7C)
    for w in (0xE233, 0xE323, 0xE213, 0xE310):     # 0x33 / 0x23 / 0x13 / 0x10
        assert w in bank0, hex(w)
    bank1 = body_words(0x6DE2)
    for w in (0xE133, 0xE223, 0xE113,             # normal 0x33 / 0x23 / 0x13
              0xE173, 0xE263, 0xE153, 0xE250):    # ISR mode 0x73 / 0x63 / 0x53 / 0x50
        assert w in bank1, hex(w)
    bank2 = body_words(0x6EC4)
    for w in (0xE22B, 0xE31B, 0xE218):             # 0x2b / 0x1b / 0x18
        assert w in bank2, hex(w)
    assert u16(0x6E72) == 0xF818 and u16(0x6E74) == 0xF838 and u16(0x6F9E) == 0xF858


def test_external_trigger_arm_body():
    words = body_words(0x6F16)
    for w in (0xE30B, 0xE20A, 0xE34B, 0xE24A, 0xCB80):
        assert w in words, hex(w)
    assert u16(0x6FA0) == 0xF818          # ADCSR0
    assert u16(0x6FA2) == 0xF72E          # trigger byte (the only 0xf72e literal in the ROM)
    assert u16(0x6FA4) == 0xF839          # ADCR1


def test_trigger_literal_is_unique_in_rom():
    hits = [a for a in range(0, len(ROM) - 1, 2) if u16(a) == 0xF72E]
    assert hits == [0x6FA2], [hex(h) for h in hits]


# --- per-sensor scaling and window constants --------------------------------

def test_scaling_constants():
    assert f32(0x7490) == 7.62939453125e-05         # 5/65536 (MAF)
    assert u32(0x7494) == 0x69788 and u32(0x749C) == 0xFFFF9F78
    assert f32(0x9610) == 7.62939453125e-05         # pedal
    assert round(f32(0x6EEB8), 3) == 6.341 and round(f32(0x6EEC4), 3) == 3.488
    assert f32(0x18F20) == 7.62939453125e-05        # coolant volts
    assert f32(0x1BF04) == 7.62939453125e-05        # intake-air volts
    assert f32(0x738C) == 65536.0 and f32(0x6C14C) == 20.0
    assert f32(0x6F3E4) == 25.0 and f32(0x6F3E8) == 31.25
    assert f32(0x6F3EC) == 0.0 and f32(0x6F3F0) == -31.25
    assert f32(0x4E894) == 0.0048828125             # 5/1024 (tank pressure)


def test_window_bounds():
    assert u16(0x6C102) == 0xFAE1 and u16(0x6C104) == 0x0AC0     # MAF
    assert u16(0x6EEB0) == 0xF5C3 and u16(0x6EEB4) == 0x11EC     # pedal
    assert u16(0x6C146) == 0xF6C8 and u16(0x6C148) == 0x051E     # IAT
    assert u16(0x6C152) == 0xFCFF and u16(0x6C154) == 0x09FF     # coolant
    assert u16(0x6C17C) == 0x3EF9 and u16(0x6C17E) == 0xC831     # knock reference
    assert u16(0x7DD94) == 0xC28F and u16(0x7DD96) == 0x5C29     # pair range
    assert round(f32(0x7DD98), 3) == 0.005 and round(f32(0x7DD9C), 3) == -0.005
    assert f32(0x6C10C) == 200.0 and f32(0x6C138) == 16.25 and f32(0x6C108) == 0.25
    assert f32(0x7AB68) == 0.2 or round(f32(0x7AB68), 2) == 0.2
    assert round(f32(0x7AB6C), 1) == 4.8
    assert ROM[0x7AB64] == 13 and ROM[0x6C144] == 3   # debounce reloads


# --- callgraph edges --------------------------------------------------------

def test_callgraph_edges():
    with open(os.path.join(DEC, "callgraph.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        edges = {(r["caller"], r["callee"]) for r in csv.DictReader(fh, delimiter="\t")}
    for caller, callee in (
            ("000060c8", "00006884"),     # sweep from the sensor-poll task body
            ("00006a4c", "00006b94"),     # bank-0 harvest
            ("00006a4c", "00006c4c"),     # bank-1 harvest
            ("00006a4c", "00006cdc"),     # bank-2 harvest
            ("00006a4c", "00006d7c"),     # bank-0 start
            ("00006a4c", "00006de2"),     # bank-1 start
            ("00006a4c", "00006ec4"),     # bank-2 start (tail call)
            ("0000c276", "00006fb0"),     # single-channel bank-2 read
    ):
        assert (caller, callee) in edges, (caller, callee)


# --- label record <-> TSV coverage and export integration -------------------

def test_label_record_matches_tsvs():
    rec = json.load(open(LAB, encoding="utf-8"))
    with open(os.path.join(SR, "accepted_function_aliases.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        fn_tsv = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    with open(os.path.join(SR, "accepted_ram_aliases.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        ram_tsv = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    assert len(rec["function_aliases"]) == 10
    assert len(rec["ram_aliases"]) == 21
    for addr, e in rec["function_aliases"].items():
        assert fn_tsv.get(addr) == e["alias"], (addr, e["alias"], fn_tsv.get(addr))
        assert e["evidence"].strip()
    for addr, e in rec["ram_aliases"].items():
        assert ram_tsv.get(addr) == e["alias"], (addr, e["alias"], ram_tsv.get(addr))
        assert e["evidence"].strip()


def test_export_integration():
    with open(os.path.join(DEC, "function_index.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        idx = {r["address"]: r["name"] for r in csv.DictReader(fh, delimiter="\t")}
    expect = {
        "00006a4c": "adc_scan_state_machine",
        "00006a28": "adc_group_stuck_check",
        "00006b60": "adc_bank1_eoc_pair_service",
        "00006b94": "adc_bank0_result_harvest",
        "00006c4c": "adc_bank1_result_harvest",
        "00006d7c": "adc_bank0_scan_start",
        "00006de2": "adc_bank1_scan_start",
        "00006ec4": "adc_bank2_scan_start",
        "00006f16": "adc_external_trigger_arm",
        "0000b3aa": "plate_tp_range_check_and_scaling",
    }
    for a, n in expect.items():
        assert idx[a] == n, (a, idx.get(a), n)
    with open(os.path.join(DEC, "symbols.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        syms = {r["address"]: r["name"] for r in csv.DictReader(fh, delimiter="\t")}
    assert syms["ffff9f24"] == "adc_scan_pass_counter_ffff9f24"
    assert syms["ffff9f31"] == "adc_bank2_group_code_ffff9f31"
    assert syms["ffff9f00"] == "adc_an14_battery_raw_ffff9f00"


# --- generator idempotency (AGENTS.md rule 6d) ------------------------------

def test_generators_idempotent_on_committed_artifacts():
    """Re-running the label pass and the raw-bin verifier must not change the
    committed artifacts (the log is compared CRLF-normalized: the verifier
    writes CRLF, git stores LF under text=auto)."""
    import subprocess
    tsv_fn = os.path.join(SR, "accepted_function_aliases.tsv")
    tsv_ram = os.path.join(SR, "accepted_ram_aliases.tsv")
    log = os.path.join(ROOT, "docs", "investigations", "60E15120_N3J1E",
                       "reviews", "sensor_acquisition", "rawbin_reverify_log.txt")
    before = {p: open(p, "rb").read() for p in (LAB, tsv_fn, tsv_ram, log)}
    pipe = os.path.join(ROOT, "utilities", "scripts", "rx8-pcm-pipeline")
    subprocess.run([sys.executable, os.path.join(pipe, "review_sensor_acquisition_labels.py")],
                   check=True, cwd=ROOT, capture_output=True)
    subprocess.run([sys.executable, os.path.join(pipe, "verify_sensor_acquisition_chain.py"),
                    "--write"], check=True, cwd=ROOT, capture_output=True)
    for p, old in before.items():
        new = open(p, "rb").read()
        if p.endswith("rawbin_reverify_log.txt"):
            assert new.replace(b"\r\n", b"\n") == old.replace(b"\r\n", b"\n"), p
        else:
            assert new == old, p
