"""Power management / watchdog / main relay: static binary-level checks for the
60E15120_N3J1E power management report (docs/subsystem-logic/power_management_report.md).

Covers the internal SH7055 WDT (keyed config 0x572/0x1364, poll service
0x31c/0x11cc, disable 0x5024, reset-cause check 0x5b0/0x624/0x364, main-loop
service thresholds in 0x1378), the WDT ITI vector attribution (vec 224 /
IVT slot 0x7ffd0 -> 0x3220 -> 0x5ec8; vec 214 / 0x7ffa8 -> 0x30b8 -> 0x5e0c),
the external-watchdog heartbeat on PB15 (0xa850 pulse, toggles in 0x31c/0x11cc),
the main-relay hold output PD11 (0x251d0) and its port setup (0x50aa/0x51c8),
the shutdown quiesce path (0x4c80/0x4cf0/0x4dee UBC disable), the callgraph edges, and the
labels JSON <-> accepted TSV coverage + export integration of the new aliases.

Run: python -m pytest tests/test_power_management.py
"""

import csv
import hashlib
import json
import os
import struct
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROM_PATH = os.path.join(
    ROOT, "submodules", "Mazda_RX8_PCM_ReverseEngineering",
    "Stock_ROMs", "60E15120_N3J1E.bin")
DEC = os.path.join(ROOT, "reverse-engineered", "decompiled", "60E15120_N3J1E")
LAB = os.path.join(ROOT, "data", "labels", "60E15120_N3J1E",
                   "power_management_labels.json")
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


# --- WDT ITI vector attribution (corrected: vec 224 @ 0x7ffd0, not 0x7ffa8) --

def test_vbr_and_ivt_slots():
    assert u32(0xD2C0) == 0x7FC50          # VBR pool of ldc at 0xd206
    assert u32(0x7FFD0) == 0x3220          # IVT slot vec 224 (offset 0x380) = WDT ITI -> trampoline
    assert u32(0x7FFA8) == 0x30B8          # IVT slot vec 214 (offset 0x358) = SCI3 TXI3 -> trampoline
    # trampoline 0x3220: jsr 0x3238 (context save), jmp 0x5ec8 (WDT ITI fatal trap)
    assert u32(0x3234) == 0x3238
    assert u32(0x3230) == 0x5EC8
    # trampoline 0x30b8: jsr 0x3238, jmp 0x5e0c (vec-214 fatal trap)
    assert u32(0x30CC) == 0x3238
    assert u32(0x30C8) == 0x5E0C


def test_trap_body_bytes():
    # 0x5ec8 (6 bytes): mov.w pool -> r4 = 0xe0 (vec 224), bra 0x5348 (fatal trap)
    assert ROM[0x5EC8:0x5ECE] == bytes.fromhex("941baa3d0009")
    assert u16(0x5F02) == 0xE0
    # 0x5e0c (6 bytes): mov.w pool -> r4 = 0xd6 (vec 214), bra 0x5348
    assert ROM[0x5E0C:0x5E12] == bytes.fromhex("9446aa9b0009")
    assert u16(0x5E9C) == 0xD6


# --- internal WDT keyed config / service / disable ---------------------------

def test_wdt_keyed_reset_0x572_pools():
    assert u16(0x596) == 0x5A1F            # RSTCSR value (RSTE=0, RSTS=0)
    assert u16(0x598) == 0xEC12            # RSTCSR address low half
    assert u16(0x59A) == 0xEC10            # TCSR/TCNT shared write address
    assert u32(0x5AC) == 0x0000A53C        # delay-slot TCSR = 0xa53c (key 0xA5)
    # body bytes: 9310 9210 2231 940f 73e1 2431 6140 d00a 000b 2401
    assert ROM[0x572:0x586] == bytes.fromhex(
        "931092102231940f73e124316140d00a000b2401")


def test_wdt_keyed_reset_0x1364_is_structural_duplicate():
    # same 20-byte body shape as 0x572 (high byte of every instruction identical);
    # only the PC-relative pool displacements differ (different pool addresses)
    assert len(ROM[0x1364:0x1378]) == len(ROM[0x572:0x586]) == 20
    # same instruction opcodes (high byte of each word), only pool displacements differ
    assert sorted(ROM[0x1364:0x1378:2]) == sorted(ROM[0x572:0x586:2])
    assert u16(0x1432) == 0x5A1F
    assert u16(0x1434) == 0xEC12
    assert u16(0x1436) == 0xEC10
    assert u32(0x1444) == 0x0000A53C


def test_wdt_disable_0x5024_pools():
    assert u16(0x514E) == 0x5A1F           # RSTCSR = 0x5a1f
    assert u16(0x5150) == 0xEC12
    assert u16(0x5152) == 0xEC10
    assert u32(0x51AC) == 0x0000A518       # TCSR = 0x18 -> TME=0 (timer stopped)


def test_wdt_service_0x31c_pools_and_body():
    # mov.w r4 = TCSR addr; tst 0x80; on OVF: TCSR = 0xa53c, PBDR ^= 0x8000
    assert u16(0x3F8) == 0xEC10
    assert u16(0x3FA) == 0xF738            # PBDR_W low half
    assert u32(0x408) == 0x0000A53C        # keyed TCSR service value
    assert u32(0x40C) == 0x00008000        # PB15 mask
    assert ROM[0x31C:0x336] == bytes.fromhex(
        "946c6040600cc8808906d23824219366d2376131212a2311000b")


def test_wdt_service_count_0x11cc_pools():
    assert u16(0x1278) == 0xEC10           # TCSR
    assert u16(0x127A) == 0xF738           # PBDR
    assert u32(0x1284) == 0xFFFFDFA0       # OVF event counter cell
    assert u32(0x1288) == 0x0000A53C
    assert u32(0x128C) == 0x00008000
    assert u32(0x1290) == 0x0000FFFF       # counter saturation bound
    assert ROM[0x11CC:0x11F8] == bytes.fromhex(
        "9554d42d6050600cc880890ed22b2521934dd22b6131212a23116341"
        "d129633d33138902604170012401000b")
    assert ROM[0x11D4:0x11D6] == bytes.fromhex("c880")   # tst 0x80 (OVF)
    assert ROM[0x11F8:0x11FA] == bytes.fromhex("6041")   # delay slot: return counter


def test_wdt_overflow_reset_check_0x5b0_pools():
    assert u16(0x6B6) == 0xDFA8            # reset_cause cell
    assert u16(0x6B8) == 0xEC10            # TCSR (OVF polled)
    assert u16(0x6BA) == 0x364             # reset_cause_dispatch
    assert u16(0x6C0) == 0x31C             # service_wdt_overflow_and_toggle_pb15


def test_boot_clean_marker_check_0x624():
    assert u16(0x6C2) == 0xDFEC            # boot_clean_marker cell
    assert ROM[0x62A:0x62C] == bytes.fromhex("8855")     # cmp/eq 0x55


# --- main loop 0x1378 service thresholds --------------------------------------

def test_main_loop_0x1378_pools():
    assert u16(0x1438) == 0x11C4           # entry: clear OVF counter
    assert u16(0x143A) == 0x5F6            # r8: fatal threshold (no auth): >= 0x5f6
    assert u16(0x1440) == 0x11CC           # per-iteration WDT service
    assert u16(0x1442) == 0x16DC           # ref_handleException_(0)
    assert ROM[0x1382:0x1384] == bytes.fromhex("e92e")   # r9 = 0x2e auth-drop threshold
    assert u16(0x150A) == 0xD3F0           # dispatch key cell


# --- external watchdog heartbeat pulse 0xa850 ---------------------------------

def test_external_wdt_heartbeat_pulse_0xa850_pools():
    assert u16(0xA88A) == 0xE0             # SR mask
    assert u16(0xA88C) == 0x7FFF           # PB15 clear mask
    assert u16(0xA88E) == 0xF738           # PBDR_W
    assert u16(0xA890) == 0x96             # busy-wait count
    assert u32(0xA894) == 0x00002054       # ref_setSR_PARAM
    assert u32(0xA89C) == 0x00008000       # PB15 set mask
    assert u32(0xA898) == 0x00002064       # SR restore
    assert u32(0xA8A0) == 0x0000239C       # sh_busy_wait_count_times_8


# --- main relay hold output PD11 0x251d0 --------------------------------------

def test_relay_hold_output_0x251d0_pools():
    assert u16(0x2526C) == 0xCCC1          # shutdown_allowed
    assert u16(0x2526E) == 0xE0            # SR mask
    assert u16(0x25270) == 0x0800          # PD11 bit
    assert u16(0x25272) == 0xF746          # PDDR_W
    assert u32(0x25278) == 0xFFFFB574      # relay_hold_flag cell
    assert u32(0x2527C) == 0x00002054
    assert u32(0x25280) == 0x00004BBC      # ref_setRegister_REG_BIT_VAL


def test_port_setup_0x50aa_pools():
    assert u16(0x5184) == 0xF730           # PBIOR_W address
    assert u16(0x51BE) == 0xF484           # PBIOR value: bit15 -> PB15 output
    assert u16(0x5188) == 0x29FF           # PDIOR value: bit11 -> PD11 output
    assert u16(0x518A) == 0xF740           # PDIOR_W address
    assert u16(0x51A2) == 0x1450           # PBCRH value: PB15 bits[15:14]=00 -> GPIO
    assert u16(0x51A4) == 0xF742           # PDCRH_W address (0 -> PD11 GPIO)


def test_interrupt_priorities_ref_setregisters_0x4d2e_pools():
    # IPR app defaults live in ref_setRegisters 0x4d2e (IPR block 0x4d9e-0x4de8)
    assert u16(0x4E30) == 0xED00           # IPRA_W address cell
    assert u16(0x4E66) == 0x9909           # IPRL value: WDT ITI priority bits[7:4] = 0
    assert struct.unpack(">I", ROM[0x4E64:0x4E68])[0] == 0x00009909


def test_ubc_setup_disable_0x4dee_pools():
    # 0x4dee programs the user break controller, not the IPRs
    assert struct.unpack(">I", ROM[0x4E68:0x4E6C])[0] == 0x7FFFFFFF  # UBAR/UBAMR value
    assert u16(0x4E46) == 0xEC00           # 0xffffec00 UBC_UBARH
    assert u16(0x4E48) == 0xEC04           # 0xffffec04 UBC_UBAMRH
    assert u16(0x4E4A) == 0x00E8           # UBBR value
    assert u16(0x4E4C) == 0xEC08           # 0xffffec08 UBC_UBBR
    assert u16(0x4E4E) == 0xEC0A           # 0xffffec0a UBC_UBCR
    # body anchors (disasm 0x4dee-0x4e06): two long stores, two word stores,
    # UBCR = 0 and rts + delay-slot word store
    assert ROM[0x4DEE:0x4DF2] == bytes.fromhex("d41e9329")
    assert ROM[0x4DFE:0x4E06] == bytes.fromhex("e3009125000b2131")


# --- callgraph edges -----------------------------------------------------------

def _callgraph():
    with open(os.path.join(DEC, "callgraph.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        return {(r["caller"], r["callee"]) for r in csv.DictReader(fh, delimiter="\t")}


def test_callgraph_wdt_edges():
    cg = _callgraph()
    assert ("00001378", "000011cc") in cg      # main loop services WDT each iteration
    assert ("000004e0", "00000572") in cg       # reset handler configures WDT
    assert ("000004e0", "000005b0") in cg       # reset handler reset-cause scan
    assert ("000005b0", "0000031c") in cg       # scan services OVF
    assert ("000006c8", "0000031c") in cg        # cold entry services OVF
    assert ("0000011a", "0000031c") in cg       # boot ring path services OVF
    assert ("00001038", "00001364") in cg       # warm dispatcher re-keys WDT
    assert ("00009e68", "00004c80") in cg       # recovery finalize -> quiesce
    assert ("00004c80", "00005024") in cg       # quiesce disables internal WDT


def test_callgraph_heartbeat_pulse_callers():
    cg = _callgraph()
    for caller in ("000060c8", "00009ea2", "0000b99c", "0000d2f6", "0000d518"):
        assert (caller, "0000a850") in cg, caller


def test_callgraph_relay_hold_edges():
    cg = _callgraph()
    assert ("00022f54", "000251d0") in cg
    assert ("00022f86", "000251d0") in cg
    assert ("00022f86", "00048cc0") in cg
    assert ("00022f86", "000487d6") in cg
    assert ("0001102a", "00022f54") in cg
    assert ("0001150e", "00022f86") in cg


# --- labels JSON <-> TSV coverage and export integration -----------------------

def test_labels_json_matches_tsv():
    rec = json.load(open(LAB, encoding="utf-8"))
    with open(os.path.join(SR, "accepted_function_aliases.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        fn_tsv = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    with open(os.path.join(SR, "accepted_ram_aliases.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        ram_tsv = {r["address"]: r["alias"] for r in csv.DictReader(fh, delimiter="\t")}
    for addr, e in rec["function_aliases"].items():
        assert fn_tsv.get(addr) == e["alias"], (addr, e["alias"], fn_tsv.get(addr))
        assert e["evidence"].strip()
    for addr, e in rec["corrected_function_aliases"].items():
        assert fn_tsv.get(addr) == e["alias"], addr
    for addr, e in rec["ram_aliases"].items():
        assert ram_tsv.get(addr) == e["alias"], addr
        assert e["evidence"].strip()


def test_export_integration():
    with open(os.path.join(DEC, "function_index.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        idx = {r["address"]: r["name"] for r in csv.DictReader(fh, delimiter="\t")}
    expect = {
        "00005024": "wdt_disable",
        "00005ec8": "wdt_iti_fatal_trap_vec_0xe0",
        "00005e0c": "fatal_trap_vec_0xd6",
        "00001378": "main_application_loop",
        "00004c80": "shutdown_peripheral_quiesce",
        "00004cf0": "interrupt_priorities_zero_all",
        "00004dee": "ubc_setup_disable",
        "00000624": "boot_clean_marker_check",
        "00000364": "candidate_reset_cause_dispatch",
        "00022f54": "candidate_power_latch_init_batch",
        "000050aa": "candidate_gpio_port_direction_setup",
        "000051c8": "candidate_gpio_port_control_setup",
    }
    for a, n in expect.items():
        assert idx[a] == n, (a, idx.get(a), n)
    with open(os.path.join(DEC, "symbols.tsv"), newline="",
              encoding="utf-8", errors="surrogateescape") as fh:
        syms = {r["address"]: r["name"] for r in csv.DictReader(fh, delimiter="\t")}
    assert syms["ffffdfec"] == "boot_clean_marker_ffffdfec"


# --- generator idempotency (AGENTS.md rule 6d) --------------------------------

def test_generators_idempotent_on_committed_artifacts():
    """Re-running the label pass and the raw-bin verifier must not change the
    committed artifacts (rawbin log compared CRLF-normalized: the verifier
    writes CRLF, git stores LF under text=auto)."""
    import subprocess
    lab_json = os.path.join(ROOT, "data", "labels", "60E15120_N3J1E",
                            "power_management_labels.json")
    tsv_fn = os.path.join(SR, "accepted_function_aliases.tsv")
    tsv_ram = os.path.join(SR, "accepted_ram_aliases.tsv")
    log = os.path.join(ROOT, "docs", "investigations", "60E15120_N3J1E",
                       "reviews", "power_management", "rawbin_reverify_log.txt")
    before = {p: open(p, "rb").read() for p in (lab_json, tsv_fn, tsv_ram, log)}
    pipe = os.path.join(ROOT, "utilities", "scripts", "rx8-pcm-pipeline")
    subprocess.run([sys.executable, os.path.join(pipe, "review_power_management_labels.py")],
                   check=True, cwd=ROOT, capture_output=True)
    subprocess.run([sys.executable, os.path.join(pipe, "verify_power_management_chain.py"),
                    "--write"], check=True, cwd=ROOT, capture_output=True)
    for p, old in before.items():
        new = open(p, "rb").read()
        if p.endswith("rawbin_reverify_log.txt"):
            assert new.replace(b"\r\n", b"\n") == old.replace(b"\r\n", b"\n"), p
        else:
            assert new == old, p
