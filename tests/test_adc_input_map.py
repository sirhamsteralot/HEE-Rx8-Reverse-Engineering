"""A/D input map + PCM board-temperature channel: static binary-level checks for
the input-map sections of docs/subsystem-logic/sensor_acquisition_report.md
(60E15120_N3J1E).

Covers the sweep/harvest latch destinations, the board-temp chain 0x3ebbc ->
0xffffc6ac (incl. the UDS PID 0x1782 dispatch record 0x5f3f4 and handler
0x57098 pools), and the newly traced channel consumers AN8 0x268dc,
AN12 0xad40, AN26 0xd13c/0x1ad3c, AN27 0x2be18, AN9 0x4e802 — plus the labels
JSON <-> accepted TSV coverage + export integration and the generator +
verifier idempotency (AGENTS.md rule 6d).

Run: python -m pytest tests/test_adc_input_map.py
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
                   "adc_input_map_labels.json")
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


# --- sweep / harvest latch destinations ----------------------------------------

def test_sweep_and_harvest_pools():
    assert u32(0x6A1C) == 0xFFFF9EE4      # sweep dest base = AN0 cell
    assert u16(0x6D60) == 0xF820          # bank-2 harvest source base 0xfffff820
    assert u32(0x6D74) == 0xFFFF9EE4      # bank-2 harvest dest base


# --- 0x3ebbc pcm_board_temp_adc_to_volts (AN25 -> 0xffffc6ac) -------------------

def test_boardtemp_function_body_and_pools():
    assert ROM[0x3EBBC:0x3EBD4].hex() == "4f22f58dc705f408d405d306430b644192024f26000bf20a"
    assert abs(f32(0x3EBD8) - 5.0 / 65536.0) < 1e-12 and u32(0x3EBD8) == 0x38A00000
    assert u32(0x3EBDC) == 0xFFFF9F16      # AN25 cell
    assert u32(0x3EBE0) == 0x000024C0      # rx8_decode_u16_affine
    assert u16(0x3EBD4) == 0xC6AC          # -> 0xffffc6ac


# --- UDS PID 0x1782 dispatch record + handler -----------------------------------

def test_pid1782_dispatch_record_and_handler_pools():
    assert ROM[0x5F3F4:0x5F400].hex() == "17820200fffc000000057098"
    assert u16(0x57174) == 0xC6AC          # reads f32 0xffffc6ac
    assert u32(0x57184) == 0x38A00000      # re-encode step 5/65536
    assert u32(0x57188) == 0x00002490      # rx8_encode_u16_affine_saturate


# --- newly traced channel consumers ----------------------------------------------

def test_an8_consumer_pools():
    assert u32(0x26924) == 0xFFFF9EF4
    assert u32(0x26928) == 0x39A00000      # f32 20/65536
    assert u16(0x26918) == 0xB650 and u16(0x2691A) == 0xB654


def test_an12_consumer_pools():
    assert u32(0xAE88) == 0xFFFF9EFC
    assert u32(0xAE7C) == 0xFFFFA1E0


def test_an26_consumer_pools():
    assert u32(0xD1B0) == 0xFFFF9F18       # 0xd13c baro kPa
    assert u32(0x1AD78) == 0xFFFF9F18      # 0x1ad3c volts
    assert u16(0x1AD70) == 0xAD10          # -> 0xffffad10 sole writer


def test_an27_and_an9_consumer_pools():
    assert u32(0x2BEEC) == 0xFFFF9F1A and u16(0x2BEDC) == 0xBC30
    assert u32(0x4E890) == 0xFFFF9EF6


# --- labels JSON <-> accepted TSV coverage + export integration -------------------

def read_tsv(path):
    with open(path, newline="", encoding="utf-8", errors="surrogateescape") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def test_labels_json_matches_tsvs():
    lab = json.load(open(LAB, encoding="utf-8"))
    fn = {r["address"]: r["alias"] for r in read_tsv(os.path.join(SR, "accepted_function_aliases.tsv"))}
    ram = {r["address"]: r["alias"] for r in read_tsv(os.path.join(SR, "accepted_ram_aliases.tsv"))}
    for a, rec in lab["function_aliases"].items():
        assert fn.get(a) == rec["alias"], a
    for a, rec in lab["ram_aliases"].items():
        assert ram.get(a) == rec["alias"], a


def test_aliases_integrated_in_export():
    idx = {r["address"]: r["name"] for r in read_tsv(os.path.join(DEC, "function_index.tsv"))}
    lab = json.load(open(LAB, encoding="utf-8"))
    for a, rec in lab["function_aliases"].items():
        name = idx[a]
        assert name == rec["alias"] or name == "candidate_" + rec["alias"], (a, name)
    syms = {}
    for line in open(os.path.join(DEC, "symbols.tsv"), encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2:
            syms[p[0]] = p[1]
    for a, rec in lab["ram_aliases"].items():
        # the export renders RAM aliases as <alias>_<address>
        assert syms.get(a) == rec["alias"] + "_" + a, (a, syms.get(a))


# --- generator + verifier idempotency (AGENTS.md rule 6d) -------------------------

def test_generators_idempotent_on_committed_artifacts():
    lab_json = os.path.join(ROOT, "data", "labels", "60E15120_N3J1E",
                            "adc_input_map_labels.json")
    tsv_fn = os.path.join(SR, "accepted_function_aliases.tsv")
    tsv_ram = os.path.join(SR, "accepted_ram_aliases.tsv")
    log = os.path.join(ROOT, "docs", "investigations", "60E15120_N3J1E",
                       "reviews", "adc_input_map", "rawbin_reverify_log.txt")
    before = {p: open(p, "rb").read() for p in (lab_json, tsv_fn, tsv_ram, log)}
    pipe = os.path.join(ROOT, "utilities", "scripts", "rx8-pcm-pipeline")
    subprocess.run([sys.executable, os.path.join(pipe, "review_adc_input_map_labels.py")],
                   check=True, cwd=ROOT, capture_output=True)
    subprocess.run([sys.executable, os.path.join(pipe, "verify_adc_input_map_chain.py"),
                    "--write"], check=True, cwd=ROOT, capture_output=True)
    for p, old in before.items():
        new = open(p, "rb").read()
        if p.endswith("rawbin_reverify_log.txt"):
            assert new.replace(b"\r\n", b"\n") == old.replace(b"\r\n", b"\n"), p
        else:
            assert new == old, p
