#!/usr/bin/env python3
"""Tests for the free-resources RAM correction evidence.

Covers the rule-7 verification artifacts for the free-RAM / static-allocation
corrections in
docs/investigations/60E15120_N3J1E/labeling/free_resources_report.md and
docs/investigations/60E15120_N3J1E/labeling/live_tuning_feasibility_report.md:

  * the static re-verification log is regenerable byte-for-byte from
    utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py (raw ROM
    words, corpus u32-literal census, disassembly literal resolution) and every
    check in it passes;
  * the self-test-aware emulator measurement
    (utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py)
    classifies the boot RAM self-test writes correctly: the save/march/restore
    covers all of 0xffff6000..0xffff7fff, and no post-self-test ("normal") write
    lands inside the candidate pool 0xffff7690..0xffff7fff.

Run: python -m pytest tests/test_free_resources_ram.py
"""
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PIPELINE = REPO / "utilities" / "scripts" / "rx8-pcm-pipeline"
REVIEW = (REPO / "docs" / "investigations" / "60E15120_N3J1E" / "reviews"
          / "free_resources_ram")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, PIPELINE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_static_reverify_log_is_regenerable():
    mod = _load("verify_free_resources_ram")
    text, fails = mod.render()
    assert fails == 0, "static re-verification checks fail"
    committed = (REVIEW / "static_reverify_log.txt").read_text(encoding="utf-8")
    assert committed.replace("\r\n", "\n") == text


def test_static_scan_key_facts():
    mod = _load("verify_free_resources_ram")
    rom = mod.ROM_N3J1E.read_bytes()
    refs = mod.ram_literal_refs(mod.ASM_N3J1E, rom)
    # candidate pool: only the 0xffff7fff bound/mask literal, at instruction 0x3604
    pool = {a: l for a, l in refs.items() if mod.POOL_LO <= a <= mod.POOL_HI}
    assert set(pool) == {0xFFFF7FFF}
    assert [ia for ia, _ in pool[0xFFFF7FFF]] == [0x3604]
    # errno cell: exactly the five literal-load sites
    assert sorted(ia for ia, _ in refs[mod.ERRNO]) == [0x4086, 0x412E, 0x41F6, 0x470E, 0x4716]
    # island bases are directly referenced (the arrays' bases), the island
    # interiors have no direct literal cells in N3J1E (base+indexed access)
    assert mod.BASE_A in refs and mod.BASE_B in refs
    assert not any(mod.ISLAND_A[0] <= a <= mod.ISLAND_A[1] for a in refs)
    assert not any(mod.ISLAND_B[0] <= a <= mod.ISLAND_B[1] for a in refs)
    # corpus: every ROM has exactly two u32 literals in the pool, both 0xffff7fff
    for p in sorted(mod.STOCK.glob("*.bin")) + [mod.ROM_N3ZHEC]:
        in_pool, _, _ = mod.corpus_u32_census(p.read_bytes())
        assert len(in_pool) == 2 and all(v == 0xFFFF7FFF for _, v in in_pool), p.name


def test_emulator_selftest_classification():
    mod = _load("ram_write_tracking_selftest_aware")
    r = mod.measure("60E15120_N3J1E", 400_000)
    # the boot self-test writes all of 0xffff6000..0xffff7fff (save/march/restore)
    assert r["selftest_written_low"] == [(0xFFFF6000, 0xFFFF7FFF)]
    # and the volatile region via march #1 + DMAC0
    assert r["selftest_written_volatile"] == [(0xFFFF9300, 0xFFFFDFFB)]
    # no post-self-test write lands in the candidate pool
    assert r["pool_normal_writes"] == []
    assert r["pool_normal_in_indexed_reach"] == []
    # the original method's never-written window is reproduced (superset at
    # reduced cycle counts): the keep-alive window stays unwritten
    assert any(a <= 0xFFFF8000 and b >= 0xFFFF92FF for a, b in r["never_written_all"])
    # self-test writes dominate the boot (the write-tracker false positive)
    assert r["touched_selftest"] > 27_000
    assert r["touched_normal"] < 1_000
