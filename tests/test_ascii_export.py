#!/usr/bin/env python3
"""The export aggregates must stay pure ASCII (API-delivery size budget).

`utilities/scripts/rx8-pcm-pipeline/ascii_export.py` transliterates the two
monoliths and the per-function files sliced into them; `paths.py` routes every
export-dir write through it. These tests pin the mapping, the committed
artifacts, and the generator's idempotence.

Run: python -m pytest tests/test_ascii_export.py
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "utilities/scripts/rx8-pcm-pipeline"))

import ascii_export  # noqa: E402
from paths import DEC  # noqa: E402

MONOLITHS = [DEC / "firmware_decompiled.c", DEC / "named/firmware_named.c"]


def test_to_ascii_mapping():
    assert ascii_export.to_ascii("a \u2014 b") == "a -- b"
    assert ascii_export.to_ascii("HP \u00b3") == "HP ^3"
    assert ascii_export.to_ascii("\u00b1 2") == "+/- 2"
    assert ascii_export.to_ascii("a \u00b7 b") == "a * b"
    assert ascii_export.to_ascii("plain ascii \n\t") == "plain ascii \n\t"
    assert ascii_export.to_ascii("") == ""


def test_committed_export_artifacts_are_pure_ascii():
    bad = []
    for p in MONOLITHS:
        raw = p.read_bytes()
        try:
            raw.decode("ascii")
        except UnicodeDecodeError:
            bad.append(str(p))
    fdir = DEC / "functions"
    for p in sorted(fdir.iterdir()):
        if not p.is_file():
            continue
        try:
            p.read_bytes().decode("ascii")
        except UnicodeDecodeError:
            bad.append(str(p))
    assert not bad, "non-ASCII bytes in export artifacts: %r" % bad[:5]


def test_monoliths_match_their_per_function_slices():
    """The invariant the transliteration must not break: every per-function
    body appears verbatim in both monoliths (see
    test_bodies_are_present_in_both_monoliths)."""
    import csv

    mono = (DEC / "firmware_decompiled.c").read_text(encoding="ascii")
    named = (DEC / "named/firmware_named.c").read_text(encoding="ascii")
    assert mono == named
    idx = DEC / "function_index.tsv"
    with idx.open(newline="", encoding="ascii") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    missing = []
    for r in rows:
        body = (DEC / r["file"]).read_text(encoding="ascii")
        anchor = "/* ROM address: 0x" + r["address"] + ";"
        if body[body.index(anchor):].strip() not in mono:
            missing.append(r["address"])
    assert not missing, "function body missing from firmware_decompiled.c: %r" % missing[:5]


def test_generator_idempotent_on_committed_tree():
    """Re-running ascii_export.py on the committed tree changes nothing."""
    before = {p: p.read_bytes() for p in ascii_export.export_files(DEC) if p.is_file()}
    try:
        r = subprocess.run(
            [sys.executable, str(REPO / "utilities/scripts/rx8-pcm-pipeline/ascii_export.py")],
            capture_output=True, text=True, cwd=REPO,
        )
        assert r.returncode == 0, r.stderr
        assert "0 file(s) normalized" in r.stdout, r.stdout
    finally:
        for p, content in before.items():
            p.write_bytes(content)
    after = {p: p.read_bytes() for p in ascii_export.export_files(DEC) if p.is_file()}
    assert before == after
