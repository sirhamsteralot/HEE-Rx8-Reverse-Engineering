"""Input expander dynamic checks — 60E15120_N3J1E in the SH-2E emulator (harness.call).

Reproduces the static findings of docs/subsystem-logic/input_expander_report.md by
calling ROM functions on the booted profile with a scripted expander hooked onto
SCI0 (on a TDR0 write, RDR0 is loaded from the channel selected by PHDR bits
14/15 — the stock `sci` peripheral is a bare RegisterFile stub, so the expander
itself is modeled by this hook; the firmware side is what is proven):

- 0x70ac sci0_gpio_expander_read: channel select PH14/PH15 + byte return
- 0x6744 vehicle_inputs_poll_pfdr_phdr: raw + latch stores
- 0x6796 vehicle_inputs_sticky_update: 2-sample consensus formula
- 0x2bafc oil_pressure_light_debounce_update: ch1 bit7 debounce -> 0xffffbc0c
- 0x2ba88 / 0x2bb7c / 0x2bb74: ch1 bit5 flag, gauge flag, force-set
- 0x28c52 oil_pressure_gauge_can_status_update: 0xffffbab0 truth table
- 0x7188 sci0_configure_sync_and_exchange_command: config byte send
- latch consumers 0x2f868 / 0x24b64 / 0x312f8 / 0x32094 / 0x3d7be polarity

Evidence log: docs/investigations/60E15120_N3J1E/reviews/input_expander/dyn_expander_full.txt

Run: python -m pytest tests/test_input_expander_dynamic.py
"""

import os
import sys

import pytest

EMU = os.path.join(os.path.dirname(__file__), "..", "utilities", "scripts", "emu")
sys.path.insert(0, os.path.abspath(EMU))

import emu  # noqa: E402
import harness  # noqa: E402

PROFILE = os.path.join(EMU, "profiles", "60E15120_N3J1E.json")

SCI0 = 0xFFFFF000      # SMR0..SDCR0 block
TDR0, RDR0, SSR0 = 3, 5, 4
PHDR_W = 0xFFFFF72C
GPIO_BASE = 0xFFFFF700
PHDR_OFF = PHDR_W - GPIO_BASE   # 0x2c


class Expander:
    """Scripted input expander on SCI0: channels[0..2]; TDR0 write loads RDR0."""

    def __init__(self, bus, channels):
        self.channels = list(channels)
        self.sci = next(p for _, _, p in bus.peripherals if type(p).__name__ == "SCI")
        self.gpio = next(p for _, _, p in bus.peripherals if type(p).__name__ == "GPIO")
        self.log = []
        orig_write = self.sci.write

        def hooked(off, size, value):
            orig_write(off, size, value)
            if off == TDR0 and size == 1:
                phdr = int.from_bytes(self.gpio.regs[PHDR_OFF:PHDR_OFF + 2], "big")
                ch = 0 if not (phdr & 0xC000) else (1 if (phdr & 0x4000) else 2)
                if (phdr & 0x4000) and (phdr & 0x8000):
                    ch = "cfg"
                self.log.append((value, hex(phdr), ch))
                self.sci.regs[RDR0] = self.channels[ch] if ch != "cfg" else value
                # TEND (SSR0 bit6) so the wait loop exits
                self.sci.regs[SSR0] |= 0x40

        self.sci.write = hooked

    def phdr(self):
        return int.from_bytes(self.gpio.regs[PHDR_OFF:PHDR_OFF + 2], "big")


@pytest.fixture(scope="module")
def booted():
    prof, bus, cpu = emu.build(PROFILE)
    emu.run(prof, bus, cpu, 300000)  # boot to the idle loop 0x3dac
    return prof, bus, cpu


def test_channel_select_and_byte_return(booted):
    _, bus, cpu = booted
    exp = Expander(bus, channels={0: 0xA0, 1: 0x85, 2: 0x3C} and [0xA0, 0x85, 0x3C])
    r0, _, _ = harness.call(bus, cpu, 0x70AC, r_args=(0,))
    assert r0 & 0xFF == 0xA0 and exp.phdr() & 0xC000 == 0x0000
    r0, _, _ = harness.call(bus, cpu, 0x70AC, r_args=(1,))
    assert r0 & 0xFF == 0x85 and exp.phdr() & 0xC000 == 0x4000   # PH14
    r0, _, _ = harness.call(bus, cpu, 0x70AC, r_args=(2,))
    assert r0 & 0xFF == 0x3C and exp.phdr() & 0xC000 == 0x8000   # PH15
    assert all(cmd == 0xFF for cmd, _, _ in exp.log)              # command byte 0xff


def test_poller_latches(booted):
    _, bus, cpu = booted
    Expander(bus, [0xA0, 0x85, 0x3C])
    harness.call(bus, cpu, 0x6744)
    assert bus.read8(0xFFFF9EDC) == 0xA0 and bus.read8(0xFFFF9ECC) == 0xA0
    assert bus.read8(0xFFFF9EDD) == 0x85 and bus.read8(0xFFFF9ECD) == 0x85
    assert bus.read8(0xFFFF9EDE) == 0x3C and bus.read8(0xFFFF9ECE) == 0x3C
    assert bus.read32(0xFFFF9ED4) == 0 and bus.read32(0xFFFF9ED0) == 0


def test_sticky_update_consensus(booted):
    _, bus, cpu = booted
    exp = Expander(bus, [0xA0, 0x00, 0x00])
    bus.write8(0xFFFF9EDC, 0x00)
    bus.write8(0xFFFF9ECC, 0xFF)
    harness.call(bus, cpu, 0x6796)          # new ch0 = 0xA0
    assert bus.read8(0xFFFF9ECC) == 0xA0     # (FF & (00|A0)) | (00 & A0) = A0
    assert bus.read8(0xFFFF9EDC) == 0xA0
    exp.channels[0] = 0x00
    harness.call(bus, cpu, 0x6796)          # new = 00, prev = A0 -> latch holds
    assert bus.read8(0xFFFF9ECC) == 0xA0 and bus.read8(0xFFFF9EDC) == 0x00
    harness.call(bus, cpu, 0x6796)          # two equal reads -> latch follows
    assert bus.read8(0xFFFF9ECC) == 0x00


def test_oil_light_debounce(booted):
    _, bus, cpu = booted
    exp = Expander(bus, [0x00, 0x00, 0x00])  # ch1 bit7 clear = switch low
    bus.write16(0xFFFFBC0E, 0)
    bus.write16(0xFFFFBC10, 0)
    bus.write8(0xFFFFBC0C, 0)
    for _ in range(20):
        harness.call(bus, cpu, 0x2BAFC)
    assert bus.read8(0xFFFFBC0C) == 1        # debounced low after >= 16 calls
    assert bus.read16(0xFFFFBC0E) == 20
    exp.channels[1] = 0x80                   # switch high
    for _ in range(20):
        harness.call(bus, cpu, 0x2BAFC)
    assert bus.read8(0xFFFFBC0C) == 0


def test_ch1_bit5_flag(booted):
    _, bus, cpu = booted
    exp = Expander(bus, [0x00, 0x20, 0x00])  # ch1 bit5 set
    bus.write8(0xFFFFBC04, 0)
    for _ in range(20):
        harness.call(bus, cpu, 0x2BA88)
    assert bus.read8(0xFFFFBC04) == 1        # active high


def test_oil_gauge_engine_gate_and_flag(booted):
    _, bus, cpu = booted
    exp = Expander(bus, [0x00, 0x00, 0x01])  # ch2 bit0 set
    bus.write8(0xFFFFA428, 0)                # engine off
    bus.write8(0xFFFFBC14, 0)
    harness.call(bus, cpu, 0x2BB7C)
    assert bus.read8(0xFFFFBC14) == 1        # forced while engine off
    bus.write8(0xFFFFA428, 1)                # engine on
    bus.write16(0xFFFFBC16, 0)
    bus.write16(0xFFFFBC18, 0)
    harness.call(bus, cpu, 0x2BB7C)
    assert bus.read16(0xFFFFBC16) == 1       # counter steps on bit0 set
    harness.call(bus, cpu, 0x2BB74)
    assert bus.read8(0xFFFFBC14) == 1        # force-set


def test_can_status_truth_table(booted):
    _, bus, cpu = booted
    for bc14, b6c8, want in ((1, 1, 1), (0, 1, 1), (1, 0, 0), (0, 0, 1)):
        harness.call(bus, cpu, 0x28C52,
                     ram={0xFFFFBC14: (1, bc14), 0xFFFFB6C8: (1, b6c8)})
        assert bus.read8(0xFFFFBAB0) == want, (bc14, b6c8)


def test_config_command_byte(booted):
    _, bus, cpu = booted
    exp = Expander(bus, [0x00, 0x00, 0x00])
    harness.call(bus, cpu, 0x7188, ram={0xFFFF9F34: (1, 0x12), 0xFFFF9F35: (1, 0x40)})
    assert exp.log[-1][0] == 0x52            # 0x12 | 0x40 sent
    assert exp.phdr() & 0xC000 == 0xC000     # PH14=PH15=1


def test_latch_consumer_polarity(booted):
    _, bus, cpu = booted
    ram = {0xFFFF9ECD: (1, 0xFF), 0xFFFF9ECE: (1, 0xFF)}
    harness.call(bus, cpu, 0x2F868, ram=ram)
    assert bus.read8(0xFFFFBDB8) == 0        # bit2 set -> inverted 0
    harness.call(bus, cpu, 0x24B64, ram=ram)
    assert bus.read8(0xFFFFB53B) == 0        # bit0 set -> inverted
    harness.call(bus, cpu, 0x312F8, ram=ram)
    assert bus.read8(0xFFFFBF3D) == 0        # bit3 set -> inverted
    harness.call(bus, cpu, 0x32094, ram=ram)
    assert bus.read8(0xFFFFBF9C) == 0        # bit6 set -> inverted
    harness.call(bus, cpu, 0x3D7BE, ram=ram)
    assert bus.read8(0xFFFFC637) == 1        # ch2 bit2 direct
    ram2 = {0xFFFF9ECD: (1, 0x00), 0xFFFF9ECE: (1, 0x00)}
    harness.call(bus, cpu, 0x2F868, ram=ram2)
    assert bus.read8(0xFFFFBDB8) == 1        # bit2 clear -> 1 (active low)
