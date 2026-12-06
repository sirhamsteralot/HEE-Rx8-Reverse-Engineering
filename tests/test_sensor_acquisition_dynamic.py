"""Sensor acquisition / A/D front end: dynamic validation in the SH-2E emulator.

Executes the real ROM functions of 60E15120_N3J1E through `harness.call` with
scripted A/D channels and RAM state, and checks the behaviour the report
(docs/subsystem-logic/sensor_acquisition_report.md) describes:

- the blocking sweep 0x6884 latches all 32 channels into 0xffff9ee4 + 2*AN and
  seeds the scan-state cells;
- the three harvests (0x6b94 / 0x6c4c / 0x6cdc) copy their bank's group, every
  group (0x0C / 8 / 4 / 1) starting at the bank's first channel;
- the group-start routines (0x6d7c / 0x6de2 / 0x6ec4) write the ADCSR bytes for
  each group code, with the bank-1 ISR-mode variant adding 0x40;
- the pass scheduler 0x6a4c produces the 12/12/8, 12/8 and 4/4 patterns and sets
  ISR mode on the fourth 12-channel pass;
- the external-trigger arm 0x6f16 sets the trigger-mode bytes and both request
  bits; the single-channel bank-2 read 0x6fb0 returns the ADDR24 word and
  restores ADCSR2;
- the scaling chains and window checks produce the expected engineering values
  and fault codes at their bound words;
- the 0.2 V / 4.8 V window helper 0x3c55e writes its two flag bytes.

Run: python -m pytest tests/test_sensor_acquisition_dynamic.py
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


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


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


def test_sweep_latches_all_32_channels(booted, adc):
    _, bus, cpu = booted
    for n in range(32):
        adc.channels["AN%d" % n] = 0x1000 + n
    harness.call(bus, cpu, 0x6884, max_steps=200000)
    for n in range(32):
        assert bus.read16(RESULT_BASE + 2 * n) == 0x1000 + n, n


def test_sweep_seeds_the_scan_state_cells(booted, adc):
    _, bus, cpu = booted
    adc.channels["AN3"] = 0x4321
    for cell in (0xFFFF9F27, 0xFFFF9F28, 0xFFFF9F2A, 0xFFFF9F2D, 0xFFFF9F30,
                 0xFFFF9F2B, 0xFFFF9F2E, 0xFFFF9F31):
        bus.write8(cell, 0xAA)
    harness.call(bus, cpu, 0x6884, max_steps=200000)
    assert bus.read8(0xFFFF9F27) == 0x00      # external trigger not armed
    assert bus.read8(0xFFFF9F28) == 0xFF      # bump level 0xff (no pass branch matches)
    for cell in (0xFFFF9F2A, 0xFFFF9F2D, 0xFFFF9F30):
        assert bus.read8(cell) == 0x00        # group-stuck flags cleared
    assert bus.read8(0xFFFF9F2B) == 0xAA      # the sweep does not touch the group codes
    assert bus.read8(0xFFFF9F2E) == 0xAA and bus.read8(0xFFFF9F31) == 0xAA
    assert bus.read16(0xFFFF9EEA) == 0x4321   # MAF cell


def test_harvests_copy_their_bank_group(booted, adc):
    _, bus, cpu = booted
    for n in range(32):
        adc.channels["AN%d" % n] = 0x2000 + n
    bus.write8(0xFFFF9F2B, 0x0C)
    bus.write8(0xFFFF9F2E, 0x0C)
    bus.write8(0xFFFF9F31, 0x08)
    harness.call(bus, cpu, 0x6B94, max_steps=200000)
    harness.call(bus, cpu, 0x6C4C, max_steps=200000)
    harness.call(bus, cpu, 0x6CDC, max_steps=200000)
    for n in range(32):
        assert bus.read16(RESULT_BASE + 2 * n) == 0x2000 + n, n
    assert bus.read8(0xFFFF9F2A) == 0 and bus.read8(0xFFFF9F2D) == 0 \
        and bus.read8(0xFFFF9F30) == 0


HARVEST_GROUPS = [
    # (entry, group-code cell, first channel of the bank, bank channel count)
    (0x6B94, 0xFFFF9F2B, 0, 12),
    (0x6C4C, 0xFFFF9F2E, 12, 12),
    (0x6CDC, 0xFFFF9F31, 24, 8),
]


@pytest.mark.parametrize("entry, code_cell, first_an, bank_channels", HARVEST_GROUPS)
@pytest.mark.parametrize("code", [0x0C, 0x08, 0x04, 0x01])
def test_harvest_groups_start_at_the_bank_first_channel(booted, adc, entry, code_cell,
                                                        first_an, bank_channels, code):
    """A group code is a channel count, not an offset: every group the harvest
    copies starts at the bank's channel 0 (AN0 / AN12 / AN24)."""
    _, bus, cpu = booted
    if code == 0x0C and bank_channels < 12:
        pytest.skip("bank 2 has no 12-channel group")
    count = {0x0C: 12, 0x08: 8, 0x04: 4, 0x01: 1}[code]
    for n in range(32):
        adc.channels["AN%d" % n] = 0x3000 + n
        bus.write16(RESULT_BASE + 2 * n, 0xDEAD)
    bus.write8(code_cell, code)
    harness.call(bus, cpu, entry, max_steps=200000)
    for n in range(first_an, first_an + count):
        assert bus.read16(RESULT_BASE + 2 * n) == 0x3000 + n, (hex(code), n)
    for n in [x for x in range(32) if not first_an <= x < first_an + count]:
        assert bus.read16(RESULT_BASE + 2 * n) == 0xDEAD, (hex(code), n)


def test_group_start_routines_write_the_scan_bytes(booted):
    _, bus, cpu = booted
    expected = {0x0C: 0x33, 0x08: 0x23, 0x04: 0x13, 0x01: 0x10}
    for code, want in expected.items():
        bus.write8(0xFFFF9F2B, code)
        bus.write8(0xFFFFF818, 0)
        bus.write8(0xFFFFF819, 0)
        harness.call(bus, cpu, 0x6D7C, max_steps=50000)
        assert bus.read8(0xFFFFF818) & 0x7F == want, (hex(code), bus.read8(0xFFFFF818))
        assert bus.read8(0xFFFFF819) & 0x20      # ADST left set
    for code, want in expected.items():
        bus.write8(0xFFFF9F2E, code)
        bus.write8(0xFFFF9F25, 0)
        bus.write8(0xFFFFF838, 0)
        harness.call(bus, cpu, 0x6DE2, max_steps=50000)
        assert bus.read8(0xFFFFF838) & 0x7F == want
    isr = {0x0C: 0x73, 0x08: 0x63, 0x04: 0x53, 0x01: 0x50}
    for code, want in isr.items():
        bus.write8(0xFFFF9F2E, code)
        bus.write8(0xFFFF9F25, 1)
        bus.write8(0xFFFFF838, 0)
        harness.call(bus, cpu, 0x6DE2, max_steps=50000)
        assert bus.read8(0xFFFFF838) & 0x7F == want, (hex(code), bus.read8(0xFFFFF838))
    for code, want in ((0x08, 0x2B), (0x04, 0x1B), (0x01, 0x18)):
        bus.write8(0xFFFF9F31, code)
        bus.write8(0xFFFFF858, 0)
        harness.call(bus, cpu, 0x6EC4, max_steps=50000)
        assert bus.read8(0xFFFFF858) & 0x7F == want, (hex(code), bus.read8(0xFFFFF858))


def test_pass_pattern_and_isr_mode(booted):
    _, bus, cpu = booted
    cases = {
        0x0F: (0x0C, 0x0C, 0x08, 2),     # 16th pass: 12 + 12 + 8
        0x10: (0x04, 0x04, 0x00, 0),     # plain pass: 4 + 4
        0x13: (0x0C, 0x08, 0x00, 1),     # 4th pass: 12 + 8
    }
    for start, (b0, b1, b2, bump) in cases.items():
        bus.write8(0xFFFF9F24, start)
        bus.write8(0xFFFF9F25, 0)
        bus.write8(0xFFFF9F26, 0)
        harness.call(bus, cpu, 0x6A4C, max_steps=200000)
        assert bus.read8(0xFFFF9F24) == (start + 1) & 0xFF
        assert bus.read8(0xFFFF9F2B) == b0, hex(start)
        assert bus.read8(0xFFFF9F2E) == b1, hex(start)
        assert bus.read8(0xFFFF9F31) == b2, hex(start)
        assert bus.read8(0xFFFF9F28) == bump, hex(start)
    # the fourth 12-channel pass switches the next bank-1 group into ISR mode
    bus.write8(0xFFFF9F24, 0x0F)
    bus.write8(0xFFFF9F26, 3)
    bus.write8(0xFFFF9F25, 0)
    harness.call(bus, cpu, 0x6A4C, max_steps=200000)
    assert bus.read8(0xFFFF9F25) == 1
    assert bus.read8(0xFFFF9F26) == 0


def test_external_trigger_arm(booted):
    _, bus, cpu = booted
    for arg, csr0, csr1 in ((0, 0x0B, 0x4B), (1, 0x0A, 0x4A)):
        for cell in (0xFFFFF818, 0xFFFFF838, 0xFFFFF819, 0xFFFFF839,
                     0xFFFFF72E, 0xFFFFF76E, 0xFFFF9F27):
            bus.write8(cell, 0)
        harness.call(bus, cpu, 0x6F16, r_args=(arg,), max_steps=50000)
        assert bus.read8(0xFFFFF818) == csr0
        assert bus.read8(0xFFFFF838) == csr1
        assert bus.read8(0xFFFFF819) & 0x80      # ADCR0 external-trigger enable
        assert bus.read8(0xFFFFF839) & 0x80      # ADCR1 external-trigger enable
        assert bus.read8(0xFFFFF72E) & 0x80
        assert bus.read8(0xFFFFF76E) & 0x80
        assert bus.read8(0xFFFF9F27) == 1


def test_single_channel_bank2_read(booted, adc):
    _, bus, cpu = booted
    adc.channels["AN24"] = 0xBEEF
    bus.write8(0xFFFFF858, 0x2B)
    r0, _, _ = harness.call(bus, cpu, 0x6FB0, max_steps=200000)
    assert r0 == 0xBEEF
    assert bus.read8(0xFFFFF858) & 0x7F == 0x2B   # ADCSR2 restored (saved value | 0x80)


def test_battery_scaling(booted):
    _, bus, cpu = booted
    bus.write16(0xFFFF9F00, 0x8000)              # AN14 mid-scale
    bus.write16(0xFFFF9F6C, 0)
    harness.call(bus, cpu, 0x7338, max_steps=200000)
    assert read_f32(bus, 0xFFFF9F68) == pytest.approx(10.0, rel=1e-6)
    bus.write32(0xFFFF9F68, 0)
    bus.write16(0xFFFF9F6C, 0)
    harness.call(bus, cpu, 0x7330, max_steps=200000)
    assert read_f32(bus, 0xFFFF9F68) == pytest.approx(10.0, rel=1e-6)


def test_temperature_scaling_and_bounds(booted):
    _, bus, cpu = booted
    # coolant: < 0x9ff -> 2, >= 0xfd00 -> 1, in band 0
    for raw, fault in ((0x09FE, 2), (0x09FF, 0), (0x1333, 0), (0xFCFF, 0), (0xFD00, 1)):
        bus.write16(0xFFFF9F1C, raw)
        bus.write16(0xFFFF9F76, 0)
        harness.call(bus, cpu, 0x73A0, max_steps=200000)
        assert bus.read8(0xFFFF9F74) == fault, (hex(raw), bus.read8(0xFFFF9F74))
    bus.write16(0xFFFF9F1C, 0xFC00)
    bus.write16(0xFFFF9F76, 0)
    harness.call(bus, cpu, 0x73A0, max_steps=200000)
    assert read_f32(bus, 0xFFFF9F70) == pytest.approx(-40.0, rel=1e-6)
    # intake air
    for raw, fault in ((0x051D, 2), (0x051E, 0), (0xF6C8, 0), (0xF6C9, 1)):
        bus.write16(0xFFFF9F1E, raw)
        bus.write16(0xFFFF9F66, 0)
        harness.call(bus, cpu, 0x7298, max_steps=200000)
        assert bus.read8(0xFFFF9F64) == fault, (hex(raw), bus.read8(0xFFFF9F64))


def test_maf_window_status(booted):
    _, bus, cpu = booted
    for raw, status in ((0x0ABF, 2), (0x0AC0, 0), (0x3000, 0), (0xFAE1, 0), (0xFAE2, 1)):
        bus.write16(0xFFFF9EEA, raw)
        harness.call(bus, cpu, 0x7438, max_steps=200000)
        assert bus.read8(0xFFFF9F7C) == status, (hex(raw), bus.read8(0xFFFF9F7C))


def test_pedal_out_of_band_counter_and_cells(booted):
    """0x94f0: the two result cells at 0xffffa112/0xffffa114 are 16-bit words that
    carry the current AN4/AN5 raw on every call (seeded at entry, re-stored by the
    counter-gated path); the out-of-band counter 0xffffa116+a is a byte per
    channel, incremented while the sample is outside [0x11ec, 0xf5c3], saturating
    at 0xff, and cleared by an in-band sample."""
    _, bus, cpu = booted
    bus.write16(0xFFFFA112, 0x1234)
    bus.write16(0xFFFFA114, 0x5678)
    bus.write8(0xFFFFA116, 0)
    bus.write8(0xFFFFA117, 0)
    bus.write16(0xFFFF9EEE, 0x8000)              # APP2 stays in band
    for call, raw in enumerate((0x1000, 0x1000, 0x1000, 0x1000)):
        bus.write16(0xFFFF9EEC, raw)
        harness.call(bus, cpu, 0x94F0, max_steps=200000)
        assert bus.read16(0xFFFFA112) == raw, call          # word cell, current sample
        assert bus.read16(0xFFFFA114) == 0x8000, call
        assert bus.read8(0xFFFFA116) == call + 1, call      # byte counter per channel
        assert bus.read8(0xFFFFA117) == 0, call
        assert bus.read8(0xFFFFA110) == 2 and bus.read8(0xFFFFA111) == 0, call
    bus.write16(0xFFFF9EEC, 0x8000)
    harness.call(bus, cpu, 0x94F0, max_steps=200000)
    assert bus.read8(0xFFFFA116) == 0 and bus.read8(0xFFFFA110) == 0
    # the counter saturates at 0xff instead of wrapping
    bus.write16(0xFFFF9EEC, 0x1000)
    bus.write8(0xFFFFA116, 0xFF)
    harness.call(bus, cpu, 0x94F0, max_steps=200000)
    assert bus.read8(0xFFFFA116) == 0xFF


def test_pedal_window_and_volts(booted):
    _, bus, cpu = booted
    for raw, flag in ((0x11EB, 2), (0x11EC, 0), (0x8000, 0), (0xF5C3, 0), (0xF5C4, 1)):
        bus.write16(0xFFFF9EEC, raw)
        bus.write16(0xFFFF9EEE, raw)
        bus.write8(0xFFFFA116, 0)
        bus.write8(0xFFFFA117, 0)
        harness.call(bus, cpu, 0x94F0, max_steps=200000)
        assert bus.read8(0xFFFFA110) == flag, (hex(raw), bus.read8(0xFFFFA110))
        assert bus.read8(0xFFFFA111) == flag
    # APP1 = raw * 6.341 * 5/65536 (offset 0), APP2 = 3.488 + the same ramp
    bus.write16(0xFFFF9EEC, 0x8000)
    bus.write16(0xFFFF9EEE, 0x8000)
    bus.write8(0xFFFFA116, 0)
    bus.write8(0xFFFFA117, 0)
    harness.call(bus, cpu, 0x94F0, max_steps=200000)
    ramp = f32(0x8000 * f32(6.341) * f32(5 / 65536))
    assert read_f32(bus, 0xFFFFA108) == pytest.approx(ramp, rel=2e-5)
    assert read_f32(bus, 0xFFFFA10C) == pytest.approx(f32(3.488) + ramp, rel=2e-5)


def test_volts_window_helper(booted):
    _, bus, cpu = booted
    for volts, low, high in ((0.1, 1, 0), (0.2, 0, 0), (2.5, 0, 0), (4.8, 0, 0), (4.9, 0, 1)):
        bus.write8(0xFFFFC5D2, 0xEE)
        bus.write8(0xFFFFC5D3, 0xEE)
        harness.call(bus, cpu, 0x3C55E, fr_args=(volts,), max_steps=50000)
        assert bus.read8(0xFFFFC5D2) == low, volts
        assert bus.read8(0xFFFFC5D3) == high, volts


def test_group_stuck_check(booted):
    _, bus, cpu = booted
    for flags in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)):
        bus.write8(0xFFFF9F2A, flags[0])
        bus.write8(0xFFFF9F2D, flags[1])
        bus.write8(0xFFFF9F30, flags[2])
        r0, _, _ = harness.call(bus, cpu, 0x6A28, max_steps=50000)
        assert r0 == (1 if any(flags) else 0), flags
