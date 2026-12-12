"""A/D input map dynamic checks — 60E15120_N3J1E in the SH-2E emulator (harness.call).

Reproduces the input-map sections of docs/subsystem-logic/sensor_acquisition_report.md
(§2.10/§2.11) on the booted profile:

- 0x6884 sweep latches all 32 scripted ADDRn channels into 0xffff9ee4+2n
- 0x3ebbc pcm_board_temp_adc_to_volts: AN25 raw -> f32 0xffffc6ac bit-exact
  (also via the real ADDR25 register + sweep), 0x268dc/0x1ad3c/0x2be18/0xd13c
  consumer outputs
- PID 0x1782 through the ROM's own dispatcher 0x5774c: response 62 17 82 <u16>
  = AN25 raw round-trip; NRC 7f 22 31 with permission mask 0

Evidence log: docs/investigations/60E15120_N3J1E/reviews/adc_input_map/dyn_sweep_and_scaling.txt

Run: python -m pytest tests/test_adc_input_map_dynamic.py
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
RESULT_BASE = 0xFFFF9EE4
MODE22_RING = 0xFFFFD962


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def fbits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def read_f32(bus, addr):
    return struct.unpack(">f", bus.read32(addr).to_bytes(4, "big"))[0]


@pytest.fixture(scope="module")
def booted():
    prof, bus, cpu = emu.build(PROFILE)
    emu.run(prof, bus, cpu, 300000)      # boot to the idle loop
    assert cpu.pc == 0x3DAC, f"boot did not park in idle loop: pc=0x{cpu.pc:08x}"
    return prof, bus, cpu


@pytest.fixture()
def adc(booted):
    _, bus, _ = booted
    return next(p for _, _, p in bus.peripherals if type(p).__name__ == "ADC")


def mode22(booted, pid, allow=0xFFFF):
    _, bus, cpu = booted
    harness.call(bus, cpu, 0x68B10, r_args=(0, 0x22), max_steps=10000)
    bus.write8(0xFFFFDDEC, 0)
    bus.write16(0xFFFFD95C, 0)
    bus.write16(0xFFFFD1EA, pid)
    bus.write8(0xFFFFD1E8, 0)
    bus.write16(0xFFFFD3B4, allow)
    r0, _, _ = harness.call(bus, cpu, 0x5774C, max_steps=200000)
    n = max(r0 - 3, 0)
    return r0, bytes(bus.read8(MODE22_RING + i) for i in range(3 + n))


def test_sweep_latches_all_32_channels(booted, adc):
    _, bus, cpu = booted
    for n in range(32):
        adc.channels["AN%d" % n] = 0x0400 + 0x11 * n
    harness.call(bus, cpu, 0x6884, max_steps=200000)
    for n in range(32):
        assert bus.read16(RESULT_BASE + 2 * n) == 0x0400 + 0x11 * n, n


def test_boardtemp_scaling_bit_exact(booted):
    _, bus, cpu = booted
    for raw, volts, bits in ((0x0000, 0.0, 0x00000000),
                             (0x1234, 0.355529785, 0x3EB60800),
                             (0x8000, 2.5, 0x40200000),
                             (0xFFFF, 4.99992371, 0x409FFF60)):
        bus.write16(0xFFFF9F16, raw)                 # AN25 cell
        harness.call(bus, cpu, 0x3EBBC, max_steps=10000)
        assert bus.read32(0xFFFFC6AC) == bits, (hex(raw), hex(bus.read32(0xFFFFC6AC)))
        assert abs(read_f32(bus, 0xFFFFC6AC) - volts) < 1e-6


def test_boardtemp_via_addr25_and_sweep(booted, adc):
    _, bus, cpu = booted
    for raw, volts in ((0x0000, 0.0), (0x8000, 2.5), (0xFFFF, 4.99992371)):
        adc.channels["AN25"] = raw
        harness.call(bus, cpu, 0x6884, max_steps=200000)   # sweep latches AN25 cell
        assert bus.read16(0xFFFF9F16) == raw
        harness.call(bus, cpu, 0x3EBBC, max_steps=10000)
        assert abs(read_f32(bus, 0xFFFFC6AC) - volts) < 1e-6


def test_newly_traced_consumer_outputs(booted):
    _, bus, cpu = booted
    bus.write16(0xFFFF9EF4, 0x8000)                  # AN8
    harness.call(bus, cpu, 0x268DC, max_steps=20000)
    assert abs(read_f32(bus, 0xFFFFB650) - 10.0) < 1e-6
    assert abs(read_f32(bus, 0xFFFFB654) - 10.0) < 1e-6
    bus.write16(0xFFFF9F18, 0x8000)                  # AN26
    harness.call(bus, cpu, 0x1AD3C, max_steps=20000)
    assert abs(read_f32(bus, 0xFFFFAD10) - 2.5) < 1e-6
    harness.call(bus, cpu, 0xD13C, max_steps=20000)
    assert abs(read_f32(bus, 0xFFFFA3DC) - 63.3307) < 1e-3
    assert bus.read8(0xFFFFA3E0) == 0
    bus.write16(0xFFFF9F1A, 0x4000)                  # AN27
    harness.call(bus, cpu, 0x2BE18, max_steps=20000)
    assert abs(read_f32(bus, 0xFFFFBC30) - 1.25) < 1e-6


def test_pid1782_roundtrip(booted):
    _, bus, cpu = booted
    for raw, want in ((0x0000, b"\x62\x17\x82\x00\x00"),
                      (0x8000, b"\x62\x17\x82\x80\x00"),
                      (0xFFFF, b"\x62\x17\x82\xff\xff")):
        bus.write16(0xFFFF9F16, raw)
        harness.call(bus, cpu, 0x3EBBC, max_steps=10000)
        r0, resp = mode22(booted, 0x1782)
        assert r0 == 5 and resp == want, (hex(raw), r0, resp.hex())


def test_pid1782_permission_mask(booted):
    _, bus, cpu = booted
    bus.write16(0xFFFF9F16, 0x8000)
    harness.call(bus, cpu, 0x3EBBC, max_steps=10000)
    r0, resp = mode22(booted, 0x1782, allow=0)
    assert resp == b"\x7f\x22\x31", resp.hex()      # NRC 0x31
