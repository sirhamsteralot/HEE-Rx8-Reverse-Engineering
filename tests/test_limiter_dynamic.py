"""Limiter dynamic checks — 60E15120_N3J1E in the SH-2E emulator (harness.call).

Reproduces the static findings of docs/subsystem-logic/limiter_report.md by
calling ROM functions on the booted profile and reading RAM:

- 0xe2d4 fuel_cut_bitmask_build: per-flag bit polarity + c1d0==0 immo term
- 0xff04 fuel_cut_bitmask_get: returns 0xffffa430
- 0xedc4 fuel_cut_arbitration(param): request A -> both flags; request B
  rising edge -> bank select by param {6,18} vs {0,12}; held -> cleared
- 0xeefa rev_limit_state_update: rpm hysteresis flags a4ab/a4ac

Evidence log: docs/investigations/60E15120_N3J1E/reviews/limiter/dyn_limiter.txt
(dyn_e2d4.txt for the 0xe2d4 matrix).

Run: python -m pytest tests/test_limiter_dynamic.py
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


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


# every flag OR-ed into the bitmask by 0xe2d4, plus the request/mirror cells
CUT_CELLS = [0xFFFFA444, 0xFFFFA445, 0xFFFFA464, 0xFFFFA465, 0xFFFFA4A2,
             0xFFFFA4A3, 0xFFFFA4A4, 0xFFFFA4A5, 0xFFFFA964, 0xFFFFC99C,
             0xFFFFCC71, 0xFFFFBC86, 0xFFFFBC87, 0xFFFFCC72, 0xFFFFCC73,
             0xFFFFCA45, 0xFFFFCDBE, 0xFFFFCDBF, 0xFFFFCDC0, 0xFFFFCDC1]


@pytest.fixture(scope="module")
def booted():
    prof, bus, cpu = emu.build(PROFILE)
    emu.run(prof, bus, cpu, 300000)  # boot to the idle loop
    return prof, bus, cpu


def clear(bus, extra=None):
    ram = {a: (1, 0) for a in CUT_CELLS}
    ram[0xFFFFC1D0] = (1, 1)  # immo authorized
    ram.update(extra or {})
    return ram


def test_bitmask_build_polarity(booted):
    _, bus, cpu = booted
    # immo unauthorized (c1d0==0) cuts both banks
    harness.call(bus, cpu, 0xE2D4, ram=clear(bus, {0xFFFFC1D0: (1, 0)}))
    assert bus.read16(0xFFFFA430) == 0x0003
    # authorized, all clear -> no cut
    harness.call(bus, cpu, 0xE2D4, ram=clear(bus))
    assert bus.read16(0xFFFFA430) == 0x0000
    # single flags land on the right bank bit
    for cell, want in [(0xFFFFA444, 0x0001), (0xFFFFA445, 0x0002),
                       (0xFFFFA4A4, 0x0001), (0xFFFFA4A5, 0x0002),
                       (0xFFFFCC73, 0x0002), (0xFFFFC99C, 0x0003)]:
        harness.call(bus, cpu, 0xE2D4, ram=clear(bus, {cell: (1, 1)}))
        assert bus.read16(0xFFFFA430) == want, hex(cell)


def test_bitmask_accessor(booted):
    _, bus, cpu = booted
    r0, _, _ = harness.call(bus, cpu, 0xFF04,
                            ram=clear(bus, {0xFFFFA430: (2, 0x0003)}))
    assert r0 == 0x0003


def _arb(bus, cpu, param, **kw):
    ram = clear(bus)
    for k, v in kw.items():
        ram[0xFFFF0000 + int(k, 16)] = (1, v)
    harness.call(bus, cpu, 0xEDC4, r_args=(param,), ram=ram)
    return (bus.read8(0xFFFFA444), bus.read8(0xFFFFA445),
            bus.read16(0xFFFFA430), bus.read8(0xFFFFA4A2), bus.read8(0xFFFFA4A3))


def test_arbitration_request_a(booted):
    _, bus, cpu = booted
    a444, a445, a430, a4a2, a4a3 = _arb(bus, cpu, 0, a464=1)
    assert (a444, a445, a430, a4a2, a4a3) == (1, 1, 0x0003, 1, 0)


def test_arbitration_request_b_bank_select(booted):
    _, bus, cpu = booted
    # rising edge (prev mirror clear), param 6 -> bank A only
    assert _arb(bus, cpu, 6, a465=1, a4a3=0)[:3] == (1, 0, 0x0001)
    # rising edge, param 0 -> bank B only
    assert _arb(bus, cpu, 0, a465=1, a4a3=0)[:3] == (0, 1, 0x0002)
    # held request (prev mirror set) -> cleared
    assert _arb(bus, cpu, 6, a465=1, a4a3=1)[:3] == (0, 0, 0x0000)
    # no requests -> cleared
    assert _arb(bus, cpu, 12)[:3] == (0, 0, 0x0000)


def test_state_update_rpm_hysteresis(booted):
    _, bus, cpu = booted

    def revstate(rpm):
        harness.call(bus, cpu, 0xEEFA,
                     ram=clear(bus, {0xFFFFB548: (4, bits(f32(rpm)))}))
        return bus.read8(0xFFFFA4AB), bus.read8(0xFFFFA4AC)

    assert revstate(6000.0) == (1, 0)    # >= 5500 soft stage
    assert revstate(9500.0) == (1, 1)    # >= 9000 hard stage
    assert revstate(5000.0) == (0, 0)    # < 5300 clears the soft flag
