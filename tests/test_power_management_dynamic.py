"""Dynamic (emulator) verification of the power-management / watchdog / main-relay
findings for docs/subsystem-logic/power_management_report.md (60E15120_N3J1E).

Executes the real ROM code in the SH-2E emulator and checks:

- boot logs PB15 external-watchdog heartbeat toggles (GPIO heartbeat events) as
  the boot path services TCSR OVF via 0x31c (0x11a/0x5b0/0x6c8)
- service_wdt_overflow_and_toggle_pb15 0x31c: with TCSR OVF set it returns the
  TCSR byte, clears OVF via the keyed 0xa53c write and toggles PBDR bit 0x8000;
  with OVF clear it does nothing
- service_wdt_overflow_toggle_pb15_and_count 0x11cc: increments the u16 OVF
  event counter at 0xffffdfa0 (saturating at 0xffff) and returns it
- immo_diag_bit_clear 0x11c4 clears the counter
- wdt_disable 0x5024 stops the timer (TCSR TME=0, read back 0x18); wdt_keyed_reset
  0x572 and its warm-path duplicate 0x1364 re-key TCSR to 0x3c (interval mode,
  TME=1, CKS=4)
- external_wdt_heartbeat_pulse 0xa850 pulses PB15 high then low (two heartbeat
  events, bit ends low)
- wdt_iti_fatal_trap_vec_0xe0 0x5ec8 (IVT vec 224, slot 0x7ffd0) branches into
  the fatal trap 0x5348 with r4 = 0xe0

The emulator models the WDT as flag-only (TCNT wrap sets TCSR OVF; the firmware
polls and services it itself), matching the real SH7055 with the ITI masked
(IPRL bits 7-4 = 0).

Run: python -m pytest tests/test_power_management_dynamic.py
"""

import os
import sys

import pytest

EMU = os.path.join(os.path.dirname(__file__), "..", "utilities", "scripts", "emu")
sys.path.insert(0, os.path.abspath(EMU))

import emu  # noqa: E402
import harness  # noqa: E402

PROFILE = os.path.join(EMU, "profiles", "60E15120_N3J1E.json")

TCSR = 0xFFFFEC10
PBDR_W = 0xFFFFF738
OVF_COUNTER = 0xFFFFDFA0


def _gpio(bus):
    return next(p for _, _, p in bus.peripherals if type(p).__name__ == "GPIO")


def _wdt(bus):
    return next(p for _, _, p in bus.peripherals if type(p).__name__ == "WDT")


@pytest.fixture(scope="module")
def booted():
    prof, bus, cpu = emu.build(PROFILE)
    emu.run(prof, bus, cpu, 300000)  # boot to the idle loop
    assert cpu.pc == 0x3DAC, f"boot did not park in idle loop: pc=0x{cpu.pc:08x}"
    return prof, bus, cpu


def test_boot_logs_pb15_heartbeats(booted):
    _, bus, _ = booted
    hb = _gpio(bus).heartbeats
    assert len(hb) > 0, "no PB15 heartbeat toggles logged during boot"
    vals = [v for _, v in hb]
    assert 0 in vals and 1 in vals, vals[:8]  # PB15 toggled both ways during boot


def test_service_0x31c_clears_ovf_and_toggles_pb15(booted):
    _, bus, cpu = booted
    wdt = _wdt(bus)
    wdt.tcsr |= 0x80                      # force OVF
    before = len(_gpio(bus).heartbeats)
    pbdr_before = bus.read16(PBDR_W)
    r0, _, _ = harness.call(bus, cpu, 0x31C)
    assert r0 & 0x80, "0x31c returns the TCSR byte with OVF still set"
    assert wdt.tcsr & 0x80 == 0, "keyed 0xa53c write must clear OVF"
    assert len(_gpio(bus).heartbeats) == before + 1, "PB15 must toggle once"
    assert bus.read16(PBDR_W) ^ pbdr_before == 0x8000


def test_service_0x31c_noop_without_ovf(booted):
    _, bus, cpu = booted
    wdt = _wdt(bus)
    wdt.tcsr &= 0x7F                      # OVF clear
    before = len(_gpio(bus).heartbeats)
    pbdr_before = bus.read16(PBDR_W)
    harness.call(bus, cpu, 0x31C)
    assert len(_gpio(bus).heartbeats) == before, "no toggle without OVF"
    assert bus.read16(PBDR_W) == pbdr_before


def test_service_0x11cc_counts_ovf_events(booted):
    _, bus, cpu = booted
    wdt = _wdt(bus)
    wdt.tcsr |= 0x80
    r0, _, _ = harness.call(bus, cpu, 0x11CC, ram={OVF_COUNTER: (2, 5)})
    assert bus.read16(OVF_COUNTER) == 6
    assert r0 & 0xFFFF == 6, "returns the counter"
    # no OVF -> counter unchanged (ram= rewrites it to 0x42 for this call), still returned
    wdt.tcsr &= 0x7F
    r0, _, _ = harness.call(bus, cpu, 0x11CC, ram={OVF_COUNTER: (2, 0x42)})
    assert bus.read16(OVF_COUNTER) == 0x42 and r0 & 0xFFFF == 0x42
    # saturation at 0xffff
    wdt.tcsr |= 0x80
    harness.call(bus, cpu, 0x11CC, ram={OVF_COUNTER: (2, 0xFFFF)})
    assert bus.read16(OVF_COUNTER) == 0xFFFF


def test_immo_diag_bit_clear_0x11c4(booted):
    _, bus, cpu = booted
    harness.call(bus, cpu, 0x11C4, ram={OVF_COUNTER: (2, 0x1234)})
    assert bus.read16(OVF_COUNTER) == 0


def test_wdt_disable_and_rekey(booted):
    _, bus, cpu = booted
    wdt = _wdt(bus)
    harness.call(bus, cpu, 0x5024)        # wdt_disable
    assert bus.read8(TCSR) == 0x18, "0xa518 keyed write: TME=0 (timer stopped)"
    harness.call(bus, cpu, 0x572)         # wdt_keyed_reset
    assert bus.read8(TCSR) == 0x3C, "0xa53c: WT/IT=0 interval mode, TME=1, CKS=4"
    assert wdt.tcsr & 0x20, "TME bit set"
    harness.call(bus, cpu, 0x1364)        # warm-path duplicate
    assert bus.read8(TCSR) == 0x3C


def test_external_wdt_heartbeat_pulse_0xa850(booted):
    _, bus, cpu = booted
    bus.write16(PBDR_W, bus.read16(PBDR_W) & 0x7FFF)   # start with PB15 low
    before = len(_gpio(bus).heartbeats)
    harness.call(bus, cpu, 0xA850)
    hb = _gpio(bus).heartbeats
    assert len(hb) == before + 2, "pulse = set then clear (two toggles)"
    assert hb[-2][1] == 1 and hb[-1][1] == 0
    assert bus.read16(PBDR_W) & 0x8000 == 0, "PB15 ends low after the pulse"


def test_wdt_iti_trap_reaches_fatal_trap(booted):
    _, bus, cpu = booted
    harness.call(bus, cpu, 0x5EC8, stop_at=(0x5348,), max_steps=100)
    assert cpu.pc == 0x5348, "0x5ec8 (vec 224 WDT ITI) must branch to fatal_interrupt_trap"
    assert cpu.r[4] == 0xE0, "vector number 224 (0xe0) passed in r4"
