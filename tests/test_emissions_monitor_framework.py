#!/usr/bin/env python3
"""Tests for the emissions monitor framework label record and its raw-bin verification.

Covers data/labels/60E15120_N3J1E/emissions_monitor_labels.json:

  * every function alias address exists in the decompiled function index and
    carries the folded-back name;
  * every RAM alias address carries its folded name in symbols.tsv, and both
    monoliths carry the folded function/RAM names;
  * the accepted source-review TSV rows mirror the JSON aliases;
  * the cited literal-pool words, instruction words, DTC id/slot/code words,
    float constants and table descriptors match the raw ROM bytes
    (SHA-256 pinned) — rule-7 binary-level verification, same anchors as
    verify_emissions_monitor_chain.py;
  * the DTC ids in the jsr delay slots at the set-fault sites (P0420/P2096/
    P2097/P0441-P0456/P0443);
  * regeneration tests (rule 6d): re-running the label generator and the
    verifier leaves the committed artifacts byte-identical.

Run: python -m pytest tests/test_emissions_monitor_framework.py
"""

import csv
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LBL = REPO / "data" / "labels" / "60E15120_N3J1E" / "emissions_monitor_labels.json"
ROM = (
    REPO / "submodules" / "Mazda_RX8_PCM_ReverseEngineering" / "Stock_ROMs"
    / "60E15120_N3J1E.bin"
)
FUNC_INDEX = REPO / "reverse-engineered" / "decompiled" / "60E15120_N3J1E" / "function_index.tsv"
SYMBOLS = REPO / "reverse-engineered" / "decompiled" / "60E15120_N3J1E" / "symbols.tsv"
MONOLITH = REPO / "reverse-engineered" / "decompiled" / "60E15120_N3J1E" / "firmware_decompiled.c"
NAMED_MONOLITH = (REPO / "reverse-engineered" / "decompiled" / "60E15120_N3J1E"
                  / "named" / "firmware_named.c")
FN_TSV = REPO / "docs" / "investigations" / "60E15120_N3J1E" / "labeling" / "source_review" / "accepted_function_aliases.tsv"
RAM_TSV = REPO / "docs" / "investigations" / "60E15120_N3J1E" / "labeling" / "source_review" / "accepted_ram_aliases.tsv"
PIPELINE = REPO / "utilities" / "scripts" / "rx8-pcm-pipeline"

ROM_SHA256 = "a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1"


@pytest.fixture(scope="module")
def record():
    return json.loads(LBL.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def rom():
    data = ROM.read_bytes()
    assert hashlib.sha256(data).hexdigest() == ROM_SHA256, "ROM hash changed"
    return data


def _read_tsv(path):
    with path.open(newline="", encoding="utf-8", errors="surrogateescape") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def test_function_aliases_in_index_with_folded_name(record):
    index = {r["address"]: r["name"] for r in _read_tsv(FUNC_INDEX)}
    for addr, entry in record["function_aliases"].items():
        assert addr in index, "function %s not in index" % addr
        want = ("candidate_" if entry["confidence"] == "medium" else "") + entry["alias"]
        assert index[addr] == want, "%s: index has %s, want %s" % (addr, index[addr], want)


def test_ram_aliases_in_symbols(record):
    # symbols.tsv keeps the address suffix on RAM names (name or name_<addr>)
    syms = {r["address"]: r["name"] for r in _read_tsv(SYMBOLS)}
    for addr, entry in record["ram_aliases"].items():
        assert addr in syms, "RAM 0x%s not in symbols.tsv" % addr
        accepted = {entry["alias"], entry["alias"] + "_" + addr}
        assert syms[addr] in accepted, "0x%s: symbols.tsv has %s, want %s" % (
            addr, syms[addr], entry["alias"])


def test_monoliths_carry_folded_names(record):
    """The fold-back must reach both monoliths, not only the per-function files."""
    needles = ["catalyst_efficiency_evaluate", "evap_dtc_dispatch",
               "readiness_supported_byte_update", "purge_pwm_duty_write"]
    needles += [
        record["ram_aliases"][a]["alias"]
        for a in ("ffffd288", "ffff8fd8", "ffffcacc", "ffff9ef6")
    ]
    for path in (MONOLITH, NAMED_MONOLITH):
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        missing = [n for n in needles if n not in text]
        assert not missing, "%s lacks %s" % (path.name, missing)


def test_tsv_mirrors_json(record):
    fn_rows = {r["address"]: r for r in _read_tsv(FN_TSV)}
    ram_rows = {r["address"]: r for r in _read_tsv(RAM_TSV)}
    for addr, entry in record["function_aliases"].items():
        assert addr in fn_rows and fn_rows[addr]["alias"] == entry["alias"], addr
        assert fn_rows[addr]["evidence"], addr
    for addr, entry in record["ram_aliases"].items():
        assert addr in ram_rows and ram_rows[addr]["alias"] == entry["alias"], addr
        assert ram_rows[addr]["evidence"], addr


# (address, expected word) — anchors re-read from the raw ROM; the full set of
# 142 checks lives in verify_emissions_monitor_chain.py / rawbin_reverify_log.txt.
POOL_ANCHORS = [
    (0x66B8, 0x000117AC),   # task[11] -> slow_task_batch_main
    (0x66D8, 0x000118D0),   # task[13] -> dtc_fault_service_batch
    (0x119F0, 0x000390FC),  # 0x117ac -> slow_monitor_eval_batch
    (0x39480, 0x00043E64),  # 0x390fc -> catalyst_efficiency_evaluate
    (0x54E34, 0x0005EA08),  # PID jump table base
    (0x553A8, 0x0005FA74),  # PID01 byte0 count func
    (0x553AC, 0x0003DB54),  # cell reader
    (0x5538E, 0x8FD8),      # MIL cell 0xffff8fd8 (w16)
    (0x55390, 0x0080),      # MIL bit
    (0x55392, 0xD288),      # readiness byte B (w16)
    (0x55394, 0xD289),      # readiness byte C (w16)
    (0x55396, 0x8FC4), (0x55398, 0x8FD0), (0x5539A, 0x8FC0),
    (0x5539C, 0x8FC8), (0x5539E, 0x8FDE),   # byte-D cells (w16)
    (0x3DF84, 0xC63C),      # checksum error flag (w16)
    (0x3DD98, 0x00003920), (0x3DD9C, 0x0003DE68), (0x3DDA0, 0x00003934),
    (0x5A12A, 0xD288), (0x5A12C, 0xCD0C), (0x5A12E, 0xD289),
    (0x57FC, 0xF4C4),       # GR4B low half (w16)
    (0x4990 + 11 * 16 + 8, 0x00006584),  # task[11] entry
    (0x4990 + 13 * 16 + 8, 0x000065B2),  # task[13] entry
    (0x4990 + 8 * 16 + 8, 0x0000648E),   # task[8] entry
]


def test_pool_anchors_match_rom(rom):
    for addr, want in POOL_ANCHORS:
        got16 = struct.unpack(">H", rom[addr:addr + 2])[0]
        got32 = struct.unpack(">I", rom[addr:addr + 4])[0]
        assert got32 == want or got16 == want, "0x%x: got %#x/%#010x want %#x" % (addr, got16, got32, want)


# jsr delay slots carrying the DTC id in r4 (mov #imm,r4 = 0xe4xx)
INSTRUCTION_ANCHORS = [
    (0x4434C, 0xE42C), (0x4439E, 0xE42C),   # P0420 id 0x2c (0x43e64)
    (0x4A864, 0xE459), (0x4A8B4, 0xE459),   # P2096 id 0x59 (0x4a84e)
    (0x4A8C6, 0xE45A), (0x4A8DC, 0xE45A),   # P2097 id 0x5a (0x4a84e)
    (0x3B160, 0xE42F), (0x3B1D8, 0xE42F),   # P0443 id 0x2f (0x3b1b2)
    (0x51814, 0xE42D), (0x51968, 0xE42D),   # P0441 id 0x2d
    (0x50536, 0xE42E), (0x50974, 0xE42E),   # P0442 id 0x2e
    (0x52460, 0xE430),                      # P0446 id 0x30
    (0x502BC, 0xE431), (0x50A84, 0xE431),   # P0455 id 0x31
    (0x51270, 0xE432), (0x5129A, 0xE432),   # P0456 id 0x32
]


def test_dtc_id_delay_slots_match_rom(rom):
    for addr, want in INSTRUCTION_ANCHORS:
        got = struct.unpack(">H", rom[addr:addr + 2])[0]
        assert got == want, "0x%x: got %#06x want %#06x" % (addr, got, want)


# internal id -> slot -> OBD code, re-read from the ROM tables
DTC_MAP = [
    (0x2C, 0x2B, 0x0420),  # P0420 catalyst
    (0x2D, 0x2C, 0x0441),  # P0441 purge flow
    (0x2E, 0x2D, 0x0442),  # P0442 small leak
    (0x2F, 0x2E, 0x0443),  # P0443 purge circuit
    (0x30, 0x2F, 0x0446),  # P0446 vent
    (0x31, 0x30, 0x0455),  # P0455 large leak
    (0x32, 0x31, 0x0456),  # P0456 very small leak
    (0x59, 0x53, 0x2096),  # P2096 post-cat lean
    (0x5A, 0x54, 0x2097),  # P2097 post-cat rich
]


def test_dtc_id_slot_code_tables(rom):
    for dtc_id, slot, code in DTC_MAP:
        assert struct.unpack(">H", rom[0x7DF42 + 2 * dtc_id:0x7DF44 + 2 * dtc_id])[0] == slot
        assert struct.unpack(">H", rom[0x7E560 + 2 * slot:0x7E562 + 2 * slot])[0] == code


def test_float_and_descriptor_anchors(rom):
    def f32(a):
        return struct.unpack(">f", rom[a:a + 4])[0]
    assert f32(0x7BC90) == 70.0        # catalyst coolant gate (0x43c08)
    assert f32(0x7BC94) == 400.0       # cat temp low
    assert f32(0x7BC98) == 1200.0      # cat temp high
    assert abs(f32(0x7BC9C) - 0.0996) < 1e-4   # lambda error bound
    assert f32(0x7BCB0) == 0.25        # catalyst filter k
    assert abs(f32(0x7CA60) - -0.034) < 1e-4   # trim lean threshold
    assert f32(0x25194) == 65536.0     # PWM scale (0x25120)
    assert struct.unpack(">H", rom[0x7BC8C:0x7BC8E])[0] == 938  # catalyst window
    # catalyst ratio threshold table 0x6b978: 2D n=5 f32, data all 1.0
    n, typ, _r, ax, da = struct.unpack(">HBBII", rom[0x6B978:0x6B984])
    assert (n, typ, ax, da) == (5, 0, 0x7BD04, 0x7BD18)
    assert all(f32(0x7BD18 + 4 * i) == 1.0 for i in range(5))
    # purge target table 0x6a1fc: 3D 16x15 u16
    nx, ny, ax, ay, da, t = struct.unpack(">HHIIIB", rom[0x6A1FC:0x6A20D])
    assert (nx, ny, t) == (16, 15, 8)


def test_generators_idempotent_on_committed_artifacts():
    """Rule 6d: re-running the label pass and the verifier must leave the
    committed artifacts byte-identical."""
    watched = [
        LBL,
        FN_TSV,
        RAM_TSV,
        REPO / "docs" / "investigations" / "60E15120_N3J1E" / "labeling" / "source_review" / "validation.json",
        REPO / "docs" / "investigations" / "60E15120_N3J1E" / "reviews" / "emissions_monitor_framework" / "rawbin_reverify_log.txt",
    ]
    before = {p: p.read_bytes() for p in watched}
    subprocess.run([sys.executable, str(PIPELINE / "review_emissions_monitor_labels.py")],
                   cwd=REPO, capture_output=True, check=True)
    subprocess.run([sys.executable, str(PIPELINE / "verify_emissions_monitor_chain.py"), "--write"],
                   cwd=REPO, capture_output=True, check=True)
    for path, data in before.items():
        assert path.read_bytes() == data, f"{path.name}: generator not idempotent"
