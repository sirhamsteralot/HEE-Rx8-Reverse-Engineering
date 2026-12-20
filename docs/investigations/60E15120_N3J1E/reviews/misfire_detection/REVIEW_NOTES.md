# Misfire detection — review notes

Method, in order:

1. Entry points: `ref_misfireDetectInit_` `0xab8a` (inherited name) and the
   DTC side (`0x7e55a` prefixes, slot table `0x7e560`) were the only named
   pieces; the detection logic was unanalyzed. Traced the producer side from the
   crank ISR: `0x5b3c` → `0xcf96` writes the sector-period ring and posts via
   `0xa156` (group-1 rec[9] @ ROM `0xd98c`) to `0x11c98`, which calls `0x287aa`.
2. Resolved all 44 `jsr` targets of `0x287aa` from its literal pools
   (0x287aa–0x288be) and read each callee body in the decompiled export plus the
   disassembly; grouped them into snapshot / learn / thresholds / gates / arm /
   check / count / windows-DTC stages (report §2.2).
3. Verified the arm polarity at instruction level: `0x27fda cmp/eq 0x1,r0` on
   `0xffffb53a`, `bt/s 0x27fea` skips the load compare (`fcmp/gt` `0x27fe4`) in
   neutral → OR semantics; `0x2800a fcmp/gt` requires `ba40 > ba78`; this
   corrected the earlier AND-ed evidence string.
4. Identified the rotor-bank mechanism: `sector_parity_bank` `0xffffb660` =
   `0xffffa3b0` & 1 (0x26982) indexes the event flags, counters and learned
   table bank everywhere.
5. Mapped the two DTC windows: 400-tick (`0x28b10`/`0x26aa0`/`0x44b16`/
   `0x44b46` → `0x44cec` → slot 0) and 2000-tick (`0x28b50`/`0x26aa0`/`0x4458a`/
   `0x445ba` → `0x44724` → slot 1), both feeding `dtc_set_fault_xdefault`
   `0x5fd3c` (pools `0x447ac`/`0x44d54`); rotor bits select P0301/P0302 via the
   prefix table `0x7e55a` (`0x5f98a`).
6. Re-read every cited pool word / float / descriptor from the raw ROM into
   `verify_misfire_chain.py` (214 checks) and generated
   `rawbin_reverify_log.txt`.
7. Labels: new generator `review_misfire_detection_labels.py` owns the
   `misfire_*` function/RAM aliases (the EEPROM-content record keeps the
   `e2ram_learned_table_*` storage layer); fold-back chain
   `annotate_source_review.py` → `integrate_reviewed_names.py` →
   `refine_comment_merge.py` re-run to the fixed point;
   `tests/test_reviewed_name_foldback.py` green.
8. Sector geometry behind the window sizes: re-read the next-sector map at ROM
   `0xd76c` from the raw bin (exactly 36 entries, byte at `0xd76c + 2·sector`,
   wrap 35→0, sentinel 36; reference notches at sectors 13 and 31, 18 sectors =
   180° apart, the BTDC 5° front/rear plate references) and the 18-sector
   slot-key stride in the `0xcf96` disassembly: one crank tick is half an
   eccentric-shaft revolution, so the 400/2000-tick windows are 200/1000
   revolutions (report §2.7). The `0xd124` "edge table" attribution in the old
   §2.3 was the `6666666.0` float pool word; corrected. The match in `0xcf96`
   is two-stage (mark keys `a3d6 + 18k`, fire keys `a3d6 + a3d7 + 18k`), and
   the scale `6666666.0` (ROM `0xd124`) is the rpm numerator `120000000.0`
   (ROM `0x80d4`) divided by 18 — corroborating the 18-sector mark-to-fire
   span. The OS deep-dive report's "36 sectors/720°" was corrected to 36
   sectors per revolution in the same change (its §7).

Open questions: `0xffffd1c5` (engine-stop state-clear flag) has no accepted
alias yet; the ADC-pair block initialized by `0xab8a` belongs to sensor
acquisition (the sensor-acquisition subsystem report), noted in report §4.6.


## Correction pass 2026-12-20 (external rx8-ecu cross-check, binary-first)

Method: the external project connorrigby/rx8-ecu src/engine/misfire/ (GitLab) was fetched
and every functional claim re-verified against the raw ROM bytes and the committed
disassembly (six read-only evidence passes + main-agent spot-checks; 45 load-bearing
constants re-read directly, all matching). Findings: external_crosscheck_2026-12-20.md.

Applied (binary-verified only): report semantics corrected (confirmation stage instead of
'threshold checks'; noise counting instead of 'sustained window' with the real band
cb64<=ba50<=ba80 and the non-inverted rpm/vss clause; window evaluation scale 0.25 @ ROM
0x44cdc/0x446a0 (not x0.5), passed/failed polarity (cb9d/cb6d, cb9e/cb6e), fail counts
(cba2=cb84 default, cb72=100/255; no 50 in this ROM); DTC prefix selection via the
response-side mask loops (FUN_000667c8/FUN_000609ae over 0x7e55c..0x7e566, mask struct
0xffff8fa0) instead of ref_lookupCodeTypeMisfire 0x5f98a (inverse lookup, service-0x12
echo handler FUN_0005b13a only); CKP save timing (0x27808 = RAM records only, counter >= 30
@ ROM 0x7559e; EEPROM save = 0x279d8 on key-off under the PD11 relay hold; 34 cells persist,
bank 1 negated on load fneg 0x27cb2) and the brake-press reset (0x27d06, 20 presses @ ROM
0x75591 in 1000 ticks @ 0x755a2, gauge flash via CAN 0x420 descriptor 0x4df6c); secondary-air
offset flags 0xffffa6b7/a6b8/a6b9 (three, writer FUN_00012ed0) with cells ROM 0x74d38-0x74d4c,
applied only when ba60==0; trend-gate constant corrected to word@ba5c >= 60 (u16 @ ROM 0x75750,
cmp/hs 0x28450) from the wrong 'ba5c > 0x3b'; ring values documented as rates; counter pairing
fixed (parity 1 -> b688+b68c, parity 0 -> b68a+b68e); seg-config bytes ROM 0x7574c-0x7574f =
09 09 0c 0c (lo=hi, high-rpm ISR reconfig is a cal no-op).

Label evidence strings corrected in review_misfire_detection_labels.py + accepted TSVs
(aliases deliberately unchanged - renames ripple through the generated export and other
subsystems' tests, deferred to a labeling work unit; proposed list in the findings doc).
verify_misfire_chain.py extended 214 -> 277 checks (new u8 kind; all PASS, log regenerated);
fold-back chain (annotate_source_review.py -> integrate_reviewed_names.py ->
refine_comment_merge.py) re-run to its fixed point.

Not applied (disputed/out of scope): the §2.7 18-sector mark-to-fire span (slot-key byte
0xffffa3d7 decodes to 12; window-to-rev mapping corroborated independently) - left with a
§4.6 limit note; 'notches at sectors 13/31' unconfirmed; 0xffffd1c5 naming; on-wire
P0301/P0302 occurrence needs a dynamic run; cross-artifact nits listed in the findings doc
(eeprom report stride, dtc report line 63, symbols.tsv ffffaa68, decompiled arm comment).

Full-suite methodology (2026-12-20): the sandbox 9p mount stalls during write-heavy
tests (reproducible D-state hang in test_ascii_export.py's generator idempotence run),
so the full suite ran on a byte-faithful local copy of the working tree (all 18,621
files size-verified, critical files sha256-verified incl. the pinned ROM). Result:
499 passed, 1 skipped (pre-existing content skip), 4 failed - all four environmental
and pre-existing: test_defs_relabel needs git metadata absent from the copy (the
script fails on `git rev-parse` in the RX8Defs submodule); the other three are
CRLF-worktree byte-compare failures on files this change does not touch (the
.gitattributes header documents this failure mode: blobs are stored LF, the host
checkout materialises CRLF). The two git-dependent test files were run on the real
tree instead: test_defs_upstream_pin.py 7 passed, test_defs_upstream_sync.py 28 passed.
