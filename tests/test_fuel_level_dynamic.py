#!/usr/bin/env python3
"""Dynamic (SH-2E emulator) verification of the fuel level subsystem against the
real ROM code of 60E15120_N3J1E.

Covers the chain labeled in data/labels/60E15120_N3J1E/fuel_level_labels.json:

  * 0x32d4e / 0x32d7c / 0x32d96: CAN 0x430 buffer 0xffffbff8.. -> shadow
    0xffffc003.. -> active fuel-level bytes 0xffffc000..0xffffc002, plus the
    freshness reload 0xffffbfff = cal byte ROM[0x6c183] = 0x10;
  * 0x4e60a: 0xffffcf8c = 0xffffc000 * 0.390625 (raw-to-percent);
  * 0x4e622: snap when 0xffffd1ad == 1, first-order filter otherwise, and the
    E2RAM store of 0xffffcf90 into cell 0xffff867c when the gate flags pass;
  * 0x4e692: window flags 0xffffcf94/0xffffcf95 from the E2RAM level cell
    (15 %/85 % with 0.3921 hysteresis);
  * 0x5a2f4: OBD PID 0x2F byte 0xffffd287 including the 0xff/0 fault fallbacks.

Run: python -m pytest tests/test_fuel_level_dynamic.py
"""
import os
import struct
import sys

import pytest

EMU = os.path.join(os.path.dirname(__file__), "..", "utilities", "scripts", "emu")
sys.path.insert(0, os.path.abspath(EMU))

import emu  # noqa: E402
import harness  # noqa: E402

PROFILE = os.path.join(EMU, "profiles", "60E15120_N3J1E.json")

# RAM cells (see fuel_level_labels.json)
BUF = 0xFFFFBFF8        # can430_rx_buffer (7 bytes)
C000 = 0xFFFFC000       # fuel_level_raw_u8
C001 = 0xFFFFC001       # candidate_fuel_sender_a_raw
C002 = 0xFFFFC002       # candidate_fuel_sender_b_raw
C003 = 0xFFFFC003       # can430_rx_shadow_byte0
BFFF = 0xFFFFBFFF       # can430_rx_freshness_counter
CF8C = 0xFFFFCF8C       # fuel_level_percent_raw
CF90 = 0xFFFFCF90       # fuel_level_percent_filtered
CF94 = 0xFFFFCF94       # fuel_level_ge15_flag
CF95 = 0xFFFFCF95       # fuel_level_ge85_flag
CF96 = 0xFFFFCF96       # fuel_level_known_latch
CFB5 = 0xFFFFCFB5       # E2RAM-write gate flags byte
D1AD = 0xFFFFD1AD       # diagnostic-mode flag (snap filter)
D287 = 0xFFFFD287       # OBD PID 0x2F byte
CELL = 0xFFFF867C       # fuel_level_e2ram_cell (checksummed float)
KNOWN = 0xFFFF8E7C      # ref_getKnownBooleanValue__ source flag


def bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def f32(bus, addr):
    return struct.unpack("<f", struct.pack("<I", bus.read32(addr)))[0]


def set_cell(bus, value):
    """Write a valid checksummed float into an E2RAM cell (layout per
    ref_readValue_float_DEFAULTVAL_ADDRESS 0x3dc22: w32 value, w16 checksum
    ~(lo+hi) at +4, backup at +6)."""
    b = bits(value)
    bus.write32(CELL, b)
    chk = (~((b & 0xFFFF) + (b >> 16))) & 0xFFFF
    bus.write16(CELL + 4, chk)
    bus.write16(CELL + 6, chk)


@pytest.fixture(scope="module")
def booted():
    prof, bus, cpu = emu.build(PROFILE)
    emu.run(prof, bus, cpu, 300000)  # boot to the idle loop
    return prof, bus, cpu


def test_can430_unpack_activate_freshness(booted):
    """0x32d4e copies the mailbox buffer to the shadow cells, 0x32d7c activates
    bytes 0-2, 0x32d96 reloads the freshness counter from cal byte 0x6c183."""
    _, bus, cpu = booted
    payload = [0x80, 0x40, 0xC0, 0x11, 0x22, 0x33, 0x44]
    for i, v in enumerate(payload):
        bus.write8(BUF + i, v)
    harness.call(bus, cpu, 0x32D4E)
    for i, v in enumerate(payload):
        assert bus.read8(C003 + i) == v, f"shadow byte {i}"
    harness.call(bus, cpu, 0x32D7C)
    assert bus.read8(C000) == 0x80
    assert bus.read8(C001) == 0x40
    assert bus.read8(C002) == 0xC0
    harness.call(bus, cpu, 0x32D96)
    assert bus.read8(BFFF) == 0x10


def test_raw_to_percent_scaling(booted):
    """0x4e60a: 0xffffcf8c = 0xffffc000 * 0.390625."""
    _, bus, cpu = booted
    harness.call(bus, cpu, 0x4E60A, ram={C000: (1, 128)})
    assert f32(bus, CF8C) == pytest.approx(50.0, abs=1e-6)
    harness.call(bus, cpu, 0x4E60A, ram={C000: (1, 0xFF)})
    assert f32(bus, CF8C) == pytest.approx(0xFF * 0.390625, abs=1e-6)


def test_pid2f_byte_normal_and_fault_fallbacks(booted):
    """0x5a2f4: d287 = c000*0xff>>8 normally; 0xff when c000==0xff and a sender
    byte is >= 0x80; 0 when c000==0xff and a sender byte is < 0x80."""
    _, bus, cpu = booted
    harness.call(bus, cpu, 0x5A2F4, ram={C000: (1, 128), C001: (1, 0x40), C002: (1, 0x40)})
    assert bus.read8(D287) == (128 * 0xFF) >> 8
    harness.call(bus, cpu, 0x5A2F4, ram={C000: (1, 0xFF), C001: (1, 0x90), C002: (1, 0x40)})
    assert bus.read8(D287) == 0xFF
    harness.call(bus, cpu, 0x5A2F4, ram={C000: (1, 0xFF), C001: (1, 0x10), C002: (1, 0x40)})
    assert bus.read8(D287) == 0


def test_filter_snap_and_step_and_e2ram_store(booted):
    """0x4e622: snap cf90 = cf8c when 0xffffd1ad == 1; otherwise a small
    first-order step; with the gate flags set the filtered value is stored into
    the E2RAM cell 0xffff867c."""
    _, bus, cpu = booted
    # snap path
    harness.call(bus, cpu, 0x4E622, ram={D1AD: (1, 1), CF8C: (4, bits(80.0)), CF90: (4, bits(0.0))})
    assert f32(bus, CF90) == pytest.approx(80.0, abs=1e-6)
    # filter path: one pass moves cf90 from 0 toward 100 by the small gain
    harness.call(bus, cpu, 0x4E622, ram={D1AD: (1, 0), CF8C: (4, bits(100.0)), CF90: (4, bits(0.0))})
    step = f32(bus, CF90)
    assert 0.0 < step < 5.0, f"filter step {step}"
    # E2RAM store gate: (0xffffcfb5 & 0x80) == 0, known-bool 0xffff8e7c == 1,
    # latch 0xffffcf96 == 1 -> cell 0xffff867c receives cf90
    harness.call(bus, cpu, 0x4E622,
                 ram={D1AD: (1, 1), CF8C: (4, bits(42.5)), CF90: (4, bits(0.0)),
                      CFB5: (1, 0x00), KNOWN: (1, 1), CF96: (1, 1)})
    assert f32(bus, CF90) == pytest.approx(42.5, abs=1e-6)
    assert f32(bus, CELL) == pytest.approx(42.5, abs=1e-6), "E2RAM cell not written"


def test_window_flags_from_e2ram_cell(booted):
    """0x4e692: cf94 = 1 above 15 % (cleared below 14.608), cf95 = 1 above
    85 % (cleared below 84.608), read from the E2RAM level cell."""
    _, bus, cpu = booted
    set_cell(bus, 50.0)
    harness.call(bus, cpu, 0x4E692)
    assert bus.read8(CF94) == 1 and bus.read8(CF95) == 0
    set_cell(bus, 90.0)
    harness.call(bus, cpu, 0x4E692)
    assert bus.read8(CF94) == 1 and bus.read8(CF95) == 1
    set_cell(bus, 10.0)
    harness.call(bus, cpu, 0x4E692)
    assert bus.read8(CF94) == 0 and bus.read8(CF95) == 0
