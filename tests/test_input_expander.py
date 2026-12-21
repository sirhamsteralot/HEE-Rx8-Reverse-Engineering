"""SCI0 input expander: static binary-level checks for the 60E15120_N3J1E report
(docs/subsystem-logic/input_expander_report.md).

Covers the transport 0x70ac/0x7188/0x71ea + helpers 0x4bbc/0x2460, the pollers
0x6744/0x6796 and their task records, the oil-pressure light/gauge/CAN chain
0x2bafc/0x2ba88/0x2bb74/0x2bb7c/0x28c52/0x28be4, the latch consumers
0x2f868/0x24b64/0x1722e/0x312f8/0x32094/0x3d7be, the labels JSON <-> accepted
TSV coverage + export integration of the new aliases, and the generator +
verifier idempotency (AGENTS.md rule 6d).

Run: python -m pytest tests/test_input_expander.py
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
                   "input_expander_labels.json")
SR = os.path.join(ROOT, "docs", "investigations", "60E15120_N3J1E",
                  "labeling", "source_review")

ROM = open(ROM_PATH, "rb").read()
ROM_SHA = "a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1"


def u16(a):
    return struct.unpack(">H", ROM[a:a + 2])[0]


def u32(a):
    return struct.unpack(">I", ROM[a:a + 4])[0]


def test_rom_hash_and_size():
    assert len(ROM) == 0x80000
    assert hashlib.sha256(ROM).hexdigest() == ROM_SHA


# --- 0x70ac sci0_gpio_expander_read: SCI0 setup + PH14/PH15 channel select ----

def test_expander_read_pools():
    assert u32(0x717C) == 0x00003920      # IRQ mask raise
    assert u16(0x715E) == 0x00B0          # mask level 0xb0
    assert u16(0x7160) == 0xF002          # SCR0
    assert u16(0x7162) == 0x0080          # SMR0 value (MP mode)
    assert u16(0x7164) == 0xF000          # SMR0
    assert u16(0x7166) == 0xF006          # SDCR0
    assert u16(0x7168) == 0xF001          # BRR0
    assert u16(0x716A) == 0x4000          # PH14 mask
    assert u32(0x7180) == 0x00008000      # PH15 mask
    assert u32(0x7170) == 0x00004BBC      # bit RMW helper 0x4bbc
    assert u16(0x716C) == 0xF72C          # PHDR_W 0xfffff72c
    assert u16(0x716E) == 0x00FF          # command byte 0xff
    assert u32(0x7184) == 0x00003934      # IRQ mask restore


def test_config_command_pools():
    assert u16(0x724C) == 0x00B0
    assert u32(0x7264) == 0x00003920
    assert u16(0x7258) == 0x4000 and u32(0x726C) == 0x00008000   # PH14=PH15=1
    assert u16(0x725A) == 0xF72C
    assert u32(0x7268) == 0x00004BBC
    assert u32(0x7270) == 0xFFFF9F35 and u32(0x7274) == 0xFFFF9F34  # config bytes
    assert u32(0x7278) == 0x00003934
    assert u32(0x727C) == 0x00004C14      # NOP delay


def test_exchange_pools_and_tend_wait():
    assert u16(0x725C) == 0xF764          # PGDR_W strobe
    assert u16(0x725E) == 0xF004          # SSR0
    assert u16(0x7260) == 0xF003          # TDR0
    assert u16(0x7262) == 0xF005          # RDR0
    assert u16(0x7222) == 0x2358          # tst r5,r3 (wait SSR0 bit6 0x40)


# --- 0x6744 poller pools + task records ----------------------------------------

def test_poller_pools():
    assert u16(0x684A) == 0xF74E          # PFDR_W
    assert u32(0x6850) == 0xFFFF9ED8 and u32(0x6854) == 0xFFFF9EC8
    assert u16(0x684C) == 0xF72C          # PHDR_W
    assert u32(0x6858) == 0xFFFF9EDA and u32(0x685C) == 0xFFFF9ECA
    assert u32(0x6860) == 0x000070AC      # expander read call
    assert u32(0x6864) == 0xFFFF9EDC and u32(0x6868) == 0xFFFF9ECC  # ch0
    assert u32(0x686C) == 0xFFFF9EDD and u32(0x6870) == 0xFFFF9ECD  # ch1
    assert u32(0x6874) == 0xFFFF9EDE and u32(0x6878) == 0xFFFF9ECE  # ch2
    assert u32(0x687C) == 0xFFFF9ED4 and u32(0x6880) == 0xFFFF9ED0  # scratch dwords


def test_task_records():
    assert u32(0x4AA0) == 0x04000400 and u32(0x4AA4) == 0xFFFF7490
    assert u32(0x4AA8) == 0x000060C8      # task[17] entry 0x60c8 -> 0x6744
    assert u32(0x4A10) == 0x04000200 and u32(0x4A18) == 0x0000648E  # task[8]


# --- oil pressure light / gauge / CAN ------------------------------------------

def test_oil_light_pools_and_threshold():
    assert u32(0x2BB68) == 0x000070AC     # 0x2bafc calls 0x70ac(1) live
    assert u16(0x2BB12) == 0xC880         # tst 0x80 (ch1 bit7)
    assert u32(0x2BB60) == 0xFFFFBC0E and u32(0x2BB64) == 0xFFFFBC10
    assert u32(0x2BB6C) == 0x000775B8 and u16(0x775B8) == 0x0010   # 16 samples
    assert u16(0x2BB5E) == 0xBC0C         # flag 0xffffbc0c
    assert u32(0x2BB70) == 0x00002460     # saturating add


def test_ch1_bit5_pools():
    assert u32(0x2BAF0) == 0x000070AC
    assert u16(0x2BA9E) == 0xC820         # tst 0x20
    assert u32(0x2BAE8) == 0xFFFFBC06 and u32(0x2BAEC) == 0xFFFFBC08
    assert u32(0x2BAF4) == 0x000775B4 and u16(0x775B4) == 0x0010
    assert u16(0x2BAE6) == 0xBC04


def test_oil_gauge_pools_and_thresholds():
    assert u32(0x2BC08) == 0x000070AC     # 0x2bb7c calls 0x70ac(2) live
    assert u16(0x2BB90) == 0x20D8         # tst r13(1),r0 (ch2 bit0)
    assert u16(0x2BC04) == 0xBC14
    assert u32(0x2BC0C) == 0xFFFFBC18 and u32(0x2BC10) == 0xFFFFBC16
    assert u16(0x2BC06) == 0xA428         # engine_running gate
    assert u32(0x2BC14) == 0x00007BC78 and u16(0x7BC78) == 0x0271  # 625
    assert u32(0x2BC18) == 0x00007BC7A and u16(0x7BC7A) == 0x0002  # 2


def test_can_status_pools():
    assert u32(0x28CAC) == 0xFFFFBAB0
    assert u16(0x28C8E) == 0xBC14 and u16(0x28C90) == 0xB6C8
    assert u32(0x28C9C) == 0xFFFFBAA4     # 0x28be4 frame buffer
    assert u32(0x28CB8) == 0x000099B0     # TX queue


# --- latch consumers -------------------------------------------------------------

def test_latch_consumer_pools():
    assert u32(0x2F88C) == 0xFFFF9ECD and u16(0x2F870) == 0xC804  # 0x2f868 bit2
    assert u16(0x2F888) == 0xBDB8
    assert u32(0x24C60) == 0xFFFF9ECD and u16(0x24C4A) == 0xB53B  # 0x24b64 bit0
    assert u32(0x172A0) == 0xFFFF9ECD and u16(0x17268) == 0xC802  # 0x1722e bit1
    assert u32(0x31338) == 0xFFFF9ECD and u16(0x31300) == 0xC808  # 0x312f8 bit3
    assert u32(0x31334) == 0xFFFFBF3D
    assert u32(0x320B8) == 0xFFFF9ECD and u16(0x3209C) == 0xC840  # 0x32094 bit6
    assert u16(0x320B4) == 0xBF9C
    assert u32(0x3D8DC) == 0xFFFF9ECE and u16(0x3D7C6) == 0xC804  # 0x3d7be ch2 bit2
    assert u16(0x3D8B8) == 0xC637


# --- helpers ---------------------------------------------------------------------

def test_helper_bodies():
    assert u32(0x2474) == 0x0000FFFF     # 0x2460 saturating bound
    assert ROM[0x4BBC:0x4BC2].hex() == "6341666d2668"  # 0x4bbc RMW prefix


# --- labels JSON <-> accepted TSV coverage + export integration ------------------

def read_tsv(path):
    with open(path, newline="", encoding="utf-8", errors="surrogateescape") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def test_labels_json_matches_tsvs():
    lab = json.load(open(LAB, encoding="utf-8"))
    fn = {r["address"]: r["alias"] for r in read_tsv(os.path.join(SR, "accepted_function_aliases.tsv"))}
    ram = {r["address"]: r["alias"] for r in read_tsv(os.path.join(SR, "accepted_ram_aliases.tsv"))}
    for a, rec in lab["function_aliases"].items():
        assert fn.get(a.lower().replace("0x", "")) == rec["alias"], a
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


# --- generator + verifier idempotency (AGENTS.md rule 6d) ------------------------

def test_generators_idempotent_on_committed_artifacts():
    lab_json = os.path.join(ROOT, "data", "labels", "60E15120_N3J1E",
                            "input_expander_labels.json")
    tsv_fn = os.path.join(SR, "accepted_function_aliases.tsv")
    tsv_ram = os.path.join(SR, "accepted_ram_aliases.tsv")
    log = os.path.join(ROOT, "docs", "investigations", "60E15120_N3J1E",
                       "reviews", "input_expander", "rawbin_reverify_log.txt")
    before = {p: open(p, "rb").read() for p in (lab_json, tsv_fn, tsv_ram, log)}
    pipe = os.path.join(ROOT, "utilities", "scripts", "rx8-pcm-pipeline")
    subprocess.run([sys.executable, os.path.join(pipe, "review_input_expander_labels.py")],
                   check=True, cwd=ROOT, capture_output=True)
    subprocess.run([sys.executable, os.path.join(pipe, "verify_input_expander_chain.py"),
                    "--write"], check=True, cwd=ROOT, capture_output=True)
    for p, old in before.items():
        new = open(p, "rb").read()
        if p.endswith("rawbin_reverify_log.txt"):
            assert new.replace(b"\r\n", b"\n") == old.replace(b"\r\n", b"\n"), p
        else:
            assert new == old, p
