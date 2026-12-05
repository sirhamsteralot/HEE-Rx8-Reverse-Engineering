#!/usr/bin/env python3
"""Keep the big export artifacts pure ASCII.

The decompiled export is delivered to GitHub through the API (push_files),
whose payload is UTF-8 text. The two monoliths (decompiled/firmware_decompiled.c
and named/firmware_named.c, ~3 MB each) must stay under the delivery size
budget, so they may not carry multi-byte characters: a single U+2014 makes the
whole string two-byte in the pushing process and blows its memory budget.
Per-function files are sliced verbatim into the monoliths
(test_bodies_are_present_in_both_monoliths), so they are normalized with the
same mapping.

`to_ascii()` transliterates the handful of typographic characters the review
comments use and falls back to NFKD for anything else. `paths.py` routes every
export-dir `Path.write_text` through it, and this module's __main__ re-normalizes
an existing tree in place (idempotent).
"""
import sys
import unicodedata
from pathlib import Path

_MAP = {
    "\u2014": "--",   # em dash
    "\u2013": "-",    # en dash
    "\u00b3": "^3",   # superscript three (footnote marker)
    "\u00b1": "+/-",  # plus-minus
    "\u00b7": "*",    # middle dot
    "\u2192": "->",   # rightwards arrow
    "\u00d7": "x",    # multiplication sign
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
}


def to_ascii(text: str) -> str:
    out = []
    for ch in text:
        o = ord(ch)
        if o < 128:
            out.append(ch)
        elif ch in _MAP:
            out.append(_MAP[ch])
        else:
            try:
                d = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode("ascii")
            except Exception:
                d = ""
            out.append(d if d else "?")
    return "".join(out)


def export_files(dec: Path):
    """The export artifacts that must stay byte-consistent with each other."""
    yield dec / "firmware_decompiled.c"
    yield dec / "named" / "firmware_named.c"
    fdir = dec / "functions"
    if fdir.is_dir():
        for p in sorted(fdir.iterdir()):
            if p.is_file():
                yield p


def main() -> int:
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    from paths import DEC

    changed = 0
    for p in export_files(DEC):
        if not p.is_file():
            continue
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue  # not UTF-8 text (or already fine); leave untouched
        new = to_ascii(text)
        if new != text:
            # raw bytes were decoded, so `new` keeps the original line endings
            p.write_bytes(new.encode("ascii"))
            changed += 1
            print(f"ascii-normalized {p.relative_to(DEC.parents[2])}")
    print(f"{changed} file(s) normalized")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
