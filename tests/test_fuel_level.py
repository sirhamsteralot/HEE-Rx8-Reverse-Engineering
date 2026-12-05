#!/usr/bin/env python3
"""Tests for the fuel level subsystem label record and the raw-bin re-verification log.

Covers data/labels/60E15120_N3J1E/fuel_level_labels.json:

  * every function alias address exists in the decompiled function index;
  * the cited literal-pool words, ROM constants and DTC table entries match the
    raw ROM bytes (SHA-256 pinned) at the exact addresses named in the evidence
    strings (rule-7 binary-level verification);
  * the accepted source-review TSV rows mirror the JSON aliases;
  * the re-verification log regenerates unchanged
    (utilities/scripts/rx8-pcm-pipeline/verify_fuel_level_chain.py).

Dynamic emulator checks of the same chain live in tests/test_fuel_level_dynamic.py.

Run: python -m pytest tests/test_fuel_level.py
"""
import csv
import hashlib
import json
import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LBL = REPO / "data" / "labels" / "60E15120_N3J1E" / "fuel_level_labels.json"
ROM = (
    REPO / "submodules" / "Mazda_RX8_PCM_ReverseEngineering" / "Stock_ROMs"
    / "60E15120_N3J1E.bin"
)
FUNC_INDEX = REPO / "reverse-engineered" / "decompiled" / "60E15120_N3J1E" / "function_index.tsv"
SYMBOLS = REPO / "reverse-engineered" / "decompiled" / "60E15120_N3J1E" / "symbols.tsv"
FN_TSV = REPO / "docs" / "investigations" / "60E15120_N3J1E" / "labeling" / "source_review" / "accepted_function_aliases.tsv"
RAM_TSV = REPO / "docs" / "investigations" / "60E15120_N3J1E" / "labeling" / "source_review" / "accepted_ram_aliases.tsv"

ROM_SHA256 = "a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1"


@pytest.fixture(scope="module")
def record():
    return json.loads(LBL.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def rom():
    data = ROM.read_bytes()
    assert hashlib.sha256(data).hexdigest() == ROM_SHA256, "ROM hash changed"
    return data


@pytest.fixture(scope="module")
def func_addresses():
    with FUNC_INDEX.open(encoding="utf-8", errors="replace", newline="") as fh:
        return {int(r["address"], 16) for r in csv.DictReader(fh, delimiter="\t")}


def w16(rom, addr):
    return struct.unpack(">H", rom[addr:addr + 2])[0]


def w32(rom, addr):
    return struct.unpack(">I", rom[addr:addr + 4])[0]


def f32(rom, addr):
    return struct.unpack(">f", rom[addr:addr + 4])[0]


def test_function_aliases_exist_in_index(record, func_addresses):
    for addr in record["function_aliases"]:
        assert int(addr, 16) in func_addresses, f"0x{addr} not a function entry"


def test_can430_mailbox_descriptor(rom):
    # 0x4e23c: id 0x430, RX, mailbox 36 (HCAN1), DLC 7, buffer 0xffffbff8
    assert w32(rom, 0x4E23C) == 0x00000430
    assert rom[0x4E240] == 0x01 and rom[0x4E241] == 0x24 and rom[0x4E242] == 0x07
    assert w32(rom, 0x4E244) == 0xFFFFBFF8


def test_can430_unpack_activate_pools(rom):
    # 0x32d4e: buffer 0xffffbff8 -> shadow 0xffffc003..0xffffc009
    assert w32(rom, 0x32DE4) == 0xFFFFBFF8
    assert w32(rom, 0x32DE8) == 0xFFFFC003
    assert w32(rom, 0x32E00) == 0xFFFFC009
    # 0x32d7c: shadow -> active 0xffffc000..0xffffc002
    assert w16(rom, 0x32DCA) == 0xC000
    assert w16(rom, 0x32DCC) == 0xC001
    assert w16(rom, 0x32DCE) == 0xC002
    # freshness: counter 0xffffbfff, reload cal byte ROM[0x6c183] = 0x10
    assert w16(rom, 0x32DD0) == 0xBFFF
    assert w32(rom, 0x32E04) == 0x0006C183
    assert rom[0x6C183] == 0x10


def test_scaling_and_filter_constants(rom):
    # 0x4e60a: cf8c = c000 * 0.390625 via rx8_decode_u8_affine 0x2500
    assert f32(rom, 0x4E6FC) == 0.390625
    assert w16(rom, 0x4E6E8) == 0xC000
    assert w32(rom, 0x4E700) == 0x00002500
    assert w16(rom, 0x4E6E2) == 0xCF8C
    # 0x4e622: filter coef ROM[0x7d4f8] = 0.99219 (gain 0.00781), snap 1e-5,
    # E2RAM store helper 0x3dcd0 into cell 0xffff867c, gate bit 0x80 of 0xffffcfb5
    assert f32(rom, 0x7D4F8) == pytest.approx(0.99219, abs=1e-6)
    assert f32(rom, 0x4E70C) == pytest.approx(1e-5, abs=1e-11)
    assert w32(rom, 0x4E710) == 0x000023B0
    assert w16(rom, 0x4E65C) == 0xC880          # tst 0x80,r0
    assert w16(rom, 0x4E6E6) == 0x867C
    assert w32(rom, 0x4E6F8) == 0x0003DCD0
    assert w32(rom, 0x4E704) == 0x00011EDC      # ref_getKnownBooleanValue__


def test_window_flag_thresholds(rom):
    # 0x4e692: 15.0/85.0 with 0.3921 hysteresis on 0xffffcf94/0xffffcf95
    assert f32(rom, 0x7D6BC) == 15.0
    assert f32(rom, 0x7D6C0) == 85.0
    assert f32(rom, 0x7D6C8) == pytest.approx(0.3921, abs=1e-6)
    assert f32(rom, 0x7D6CC) == pytest.approx(0.3921, abs=1e-6)
    assert w16(rom, 0x4E6EE) == 0xCF94
    assert w16(rom, 0x4E6F0) == 0xCF95


def test_pid2f_fault_thresholds(rom):
    # 0x5a2f4: sender thresholds 0x80 at ROM 0x7ab7d/0x7ab83, fault value 0xff at 0x7deea
    assert rom[0x7AB7D] == 0x80 and rom[0x7AB83] == 0x80
    assert rom[0x7DEEA] == 0xFF
    assert w16(rom, 0x5A340) == 0xD287
    assert w16(rom, 0x5A342) == 0x00FF


def test_fault_monitor_constants(rom):
    # debounce primes 0x27 (39), pacing primes 0x1b/0x06, slew 0.0625
    assert rom[0x7AB7E] == 0x27 and rom[0x7AB84] == 0x27
    assert rom[0x7AB80] == 0x1B and rom[0x7AB7F] == 0x06 and rom[0x7AB81] == 0x02
    assert f32(rom, 0x7ABA0) == 0.0625
    # battery window 11.0/16.0, P0461 trigger 100000.0, compare -100.0, span 200.0
    assert f32(rom, 0x7AB94) == 11.0 and f32(rom, 0x7AB98) == 16.0
    assert f32(rom, 0x7AB8C) == 100000.0
    assert f32(rom, 0x7AB90) == -100.0
    assert f32(rom, 0x7AB9C) == 200.0
    assert w16(rom, 0x7AB8A) == 0x0320
    # full/empty range 100.0 / 0.1 hysteresis
    assert f32(rom, 0x7ABA4) == 100.0 and f32(rom, 0x7ABAC) == pytest.approx(0.1, abs=1e-7)


def test_dtc_id_slot_code_tables(rom):
    # id2slot @0x7df42, slot2code @0x7e560: P0461/P0462/P0463 and comm-lost 0xc155
    assert w16(rom, 0x7DF42 + 0x33 * 2) == 0x32
    assert w16(rom, 0x7DF42 + 0x34 * 2) == 0x33
    assert w16(rom, 0x7DF42 + 0x36 * 2) == 0x34
    assert w16(rom, 0x7DF42 + 0x81 * 2) == 0x77
    assert w16(rom, 0x7E560 + 0x32 * 2) == 0x0461
    assert w16(rom, 0x7E560 + 0x33 * 2) == 0x0462
    assert w16(rom, 0x7E560 + 0x34 * 2) == 0x0463
    assert w16(rom, 0x7E560 + 0x77 * 2) == 0xC155
    # set_fault immediates in 0x3bf3c/0x3bf68 delay slots
    assert w16(rom, 0x3BF4E) == 0xE433          # mov #0x33,r4 (P0461)
    assert w16(rom, 0x3BF7E) == 0xE434          # mov #0x34,r4 (P0462)
    assert w16(rom, 0x3BFA6) == 0xE436          # mov #0x36,r4 (P0463)
    assert w16(rom, 0x3BFCE) == 0xE435          # mov #0x35,r4 (P0462)
    assert w16(rom, 0x3BFF6) == 0xE437          # mov #0x37,r4 (P0463)


def test_tsv_rows_mirror_json(record):
    with FN_TSV.open(encoding="utf-8", errors="surrogateescape", newline="") as fh:
        fn_rows = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    with RAM_TSV.open(encoding="utf-8", errors="surrogateescape", newline="") as fh:
        ram_rows = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    for addr, e in record["function_aliases"].items():
        assert fn_rows.get("%08x" % int(addr, 16)) == e["alias"]
        assert e["evidence"].strip()
    for addr, e in record["ram_aliases"].items():
        assert ram_rows.get(addr) == e["alias"]
        assert e["evidence"].strip()


def test_symbols_tsv_covers_record_ram(record):
    with SYMBOLS.open(encoding="utf-8", errors="surrogateescape", newline="") as fh:
        sym_addrs = {r["address"].lower() for r in csv.DictReader(fh, delimiter="\t")}
    missing = [a for a in record["ram_aliases"] if a.lower() not in sym_addrs]
    assert not missing, f"RAM cells missing from symbols.tsv: {missing}"


def test_reverify_log_is_regenerable():
    import importlib.util
    path = REPO / "utilities" / "scripts" / "rx8-pcm-pipeline" / "verify_fuel_level_chain.py"
    spec = importlib.util.spec_from_file_location("verify_fuel_level_chain", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lines, passed, total = mod.run()
    assert passed == total, f"{total - passed} checks fail"
    committed = (REPO / "docs" / "investigations" / "60E15120_N3J1E" / "reviews"
                 / "fuel_level" / "rawbin_reverify_log.txt").read_text(encoding="utf-8")
    assert committed.replace("\r\n", "\n") == mod.render(lines, passed, total)
