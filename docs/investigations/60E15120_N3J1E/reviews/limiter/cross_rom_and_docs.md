# Cross-ROM limiter-block comparison + docs/ROADMAP survey (2026-12-08)

Scope: Job A (byte-compare the 60E15120_N3J1E limiter block across the ROM corpus)
and Job B (survey docs/ + ROADMAP.md for existing limiter mentions).
Read-only investigation; no binaries or submodules were modified. Reference ROM:
`60E15120_N3J1E` (`submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin`,
512 KiB, SHA-256 `a7cd953c2a87af12...`). All `0x` addresses below are offsets in
the reference ROM unless a row says otherwise. ROMs are big-endian SH-2E images
(pool pointers stored big-endian, e.g. `ff ff a4 64` = 0xffffa464).

## A1. ROM corpus (hee_rom_list: 10 stock submodule ROMs + 1 own dump)

| ROM | path | size | SHA-256 (first 16) |
|---|---|---|---|
| 60E0E500 | submodules/.../Stock_ROMs/60E0E500.bin | 0x80000 | c05dfd0422b2b773 |
| 60E0E700_N3YLEE | .../60E0E700_N3YLEE.bin | 0x80000 | bba52346a076c35d |
| 60E0FB00 | .../60E0FB00.bin | 0x80000 | 3d32e2591a1170d5 |
| 60E0FC00 | .../60E0FC00.bin | 0x80000 | 476ddcbed549d89d |
| 60E15120_N3J1E (ref) | .../60E15120_N3J1E.bin | 0x80000 | a7cd953c2a87af12 |
| 60E1B900 | .../60E1B900.bin | 0x80000 | b0dc94f96e8eaf6f |
| 60E1C500_N3J6EB | .../60E1C500_N3J6EB.bin | 0x80000 | b3b6e1e416826d9c |
| 60E1D400 | .../60E1D400.bin | 0x80000 | 344cb8b960eb6dde |
| 60E32000_N3M5E | .../60E32000_N3M5E.bin | 0x80000 | d5406459cc0b19f8 |
| 60E32000_N3N5EB | .../60E32000_N3N5EB.bin | 0x80000 | 6c043bd4c9581f61 |
| 60E0G500_N3ZHEC (own dump) | binaries/dumps/60E0G500_N3ZHEC.bin | 0x80000 | a33f79a4f1c47007 |

## A2. Method

Two comparisons per ROM, both against the reference 60E15120_N3J1E:

1. **Same-address byte compare** of the fixed windows: decision/request
   `0xe910-0xf000`, arbitration `0xedc4-0xef00`, combine `0xe2d4-0xe300`,
   consumers `0xff04`, `0x12938`, `0x128ac`, `0x129c0`, `0x142a4` (each +0x80),
   call site `0x20df0` (+0x80), pool word `0x20ffc`, cal area `0x68f80-0x69100`
   (tables at `0x68fe0`/`0x68ffc`).
2. **Relocated whole-block search**: slide the ref `0xe910-0xf000` (and the
   other blocks) over every 2-byte-aligned offset of each ROM (anchor-based
   candidate generation, then full-window compare) to find the same limiter
   body at a different address. Diffs inside a match are pc-relative
   displacement bytes / pool words (e.g. first diff in 60E0G500_N3ZHEC is
   `0xea15`, the displacement byte of `mov.w @(0xea14,pc),r3` at `0xe914`).

## A3. Per-ROM verdict — limiter body (0xe910 decision + 0xedc4 arbitration)

| ROM | 0xe910-0xf000 at same addr | relocated body location | code mismatches | 0xedc4-0xef00 arbitration | verdict |
|---|---|---|---|---|---|
| 60E15120_N3J1E (ref) | identical (ref) | 0xe910 (same) | 0/1776 | 0xedc4, 0 diffs | reference |
| 60E0G500_N3ZHEC | 53 bytes differ (first 0xea15, last 0xef82 — disp/pool bytes) | 0xe910 (same addr) | 53/1776 | **byte-identical** at 0xedc4 | SAME body, same addresses |
| 60E0E500 | differs (1635 B) | **0xe924** (+0x14) | 53/1776 | at 0xedd8, 0 diffs | SAME body, shifted +0x14 |
| 60E0E700_N3YLEE | differs (1636 B) | **0xe924** (+0x14) | 54/1776 | at 0xedd8, 0 diffs | SAME body, shifted +0x14 |
| 60E0FB00 | differs (1638 B) | **0xe914** (+0x4) | 53/1776 | at 0xedc8, 1 diff | SAME body, shifted +0x4 |
| 60E0FC00 | differs (1638 B) | **0xe914** (+0x4) | 53/1776 | at 0xedc8, 1 diff | SAME body, shifted +0x4 |
| 60E1B900 | differs (1717 B) | **0xebac** (+0x29c) | 54/1776 | at 0xf060, 2 diffs | SAME body, shifted +0x29c |
| 60E1C500_N3J6EB | differs (1713 B) | **0xeba8** (+0x298) | 55/1776 | at 0xf05c, 2 diffs | SAME body, shifted +0x298 |
| 60E1D400 | differs (1713 B) | **0xeba8** (+0x298) | 55/1776 | at 0xf05c, 2 diffs | SAME body, shifted +0x298 |
| 60E32000_N3M5E | differs (1723 B) | **none** (best 711/1776 ≈ random) | — | no match anywhere | DIFFERENT limiter body |
| 60E32000_N3N5EB | differs (1723 B) | **none** (best 700/1776 ≈ random) | — | no match anywhere | DIFFERENT limiter body |

Within each "SAME body" ROM the decision block and the arbitration block shift
by the same offset, i.e. the whole limiter cluster moved together. Pairwise
same-address hashes also cluster: 60E0E500=60E0E700_N3YLEE and
60E0FB00=60E0FC00 share identical bytes at the same addresses (same firmware
family); 60E1C500_N3J6EB=60E1D400 share the 0x129c0 consumer window.

**Verdict on the reviews/limiter/README.md claim** ("Locates uniquely in 8/10
stock ROMs; 60E32000 pair SKIP — different limiter body"): **confirmed.**
8 of 10 stock ROMs contain the reference limiter body (identical code, small
relocation, only pc-relative/pool bytes differ); the 60E32000 pair does not
contain it anywhere in the 512 KiB image. The own dump 60E0G500_N3ZHEC keeps
the body at the exact reference addresses (arbitration byte-identical).

### A3b. 60E32000 pair — what they do instead

- They still reference request flag 0xffffa464 (BE pool word `ff ff a4 64`) at
  `0xef84`, `0xf09c`, `0xf174` (ref family: `0xedac`/`0xee50`), but have **no**
  reference to 0xffffa465 anywhere — different request-flag layout.
- The fuel consumer window ref `0xff04-0xff84` **is** present in both
  60E32000 ROMs at `0x1056c` (0/128 mismatches), i.e. the shared-flag fuel
  consumer is common to all 11 ROMs even where the limiter body differs.
- `fuel_cut_bitmask_build` ref `0xe2d4-0xe300` is present relocated in 7 ROMs
  (60E0FB00/60E0FC00 at 0xe2d8, 60E1B900 at 0xe570, 60E1C500/60E1D400 at
  0xe56c, both 60E32000 at 0xe5c8; 0/44 mismatches each) — the bitmask builder
  is shared corpus-wide; 60E0E500/60E0E700 did not match this short window
  (best 29/44, anchor displaced).
- Spark consumers `0x12938`/`0x128ac`/`0x129c0`, ignition task `0x142a4` and
  call site `0x20df0` windows did not relocate-match in any other ROM (best
  13-99/128) — those regions are organized differently per firmware family;
  not evidence against the shared limiter body itself.
- 0xffffc028 (limiter demand clamp in the throttle path) is referenced in 8
  ROMs at scattered pool sites (e.g. ref-family `0x32ff8`-`0x33584`,
  60E0E700 also `0x4d5d4/0x4d6d4/0x4d7d4`); **no** reference in
  60E15120_N3J1E itself or in 60E32000_N3M5E — 0xffffc028 is not a limiter-
  internal variable in the reference ROM.

## A4. Rev-limit calibration tables 0x68fe0 / 0x68ffc across ROMs

Window `0x68f80-0x69100` (incl. tbl A `0x68fe0-0x68ffc`, tbl B `0x68ffc-0x69080`):
**every one of the 11 ROMs has a unique hash** — 19-131 of 28/132 bytes differ
per ROM vs the reference. These are calibration data and legitimately differ
per ROM (coolant-margin 3D tables feeding the 0xe910 decision; descriptors
`0x68fe0`/`0x68ffc` in `labeling/defs-merge/relabel_2026-11-02.json`). Note:
`labeling/calibration_extraction_report.md` §79 and
`docs/references/rx8club-user-guide-thread.md` separately mention a standalone
rev-limit scalar cal at `0x6d54c`/`0x6da4c` and a "rev limit function `0xeefe`"
(= `calculateRevLimiterFuelCut`, ref_ name, `data/labels/60E15120_N3J1E/reference_functions.tsv:674`)
— different calibration/function, not part of the 0xe910 block comparison.

## B. Docs survey (docs/ + ROADMAP.md, submodules excluded)

Existing mentions of rev limit / rev limiter / fuel cut / limp / the key
addresses, by file (path — what/where):

- `docs/investigations/60E15120_N3J1E/reviews/limiter/README.md` — the limiter
  review itself: topology 0xe910 → 0xedc4 → 0xe2d4 → 0xffffa430, consumers
  0xff04 / 0x12938 / 0x128ac / 0x129c0 / 0x142a4, call site 0x20df0 (pool word
  0x20ffc), cal tables 0x68fe0/0x68ffc, patcher `patch_limiter_behavior.py`,
  "8/10 stock ROMs, 60E32000 pair SKIP" claim (verified in A3 above).
- `docs/investigations/60E15120_N3J1E/fueling_control_report.md` — §10.2
  fuel-cut arbitration: 0xedc4 `fuel_cut_arbitration` (a444/a445 ← a464/a465),
  0x18cfe `fuel_cut_rpm_condition`, 0xee82 `rev_limit_conditionals`, 0xee64
  `rev_limit_fuel_cut_init`; memory map rows for 0xffffa444/a445/a464/a465/
  a4a2/a4a3 etc.; the former open item "requesters of a464/a465" is resolved
  in §10.2/§10.11: the sole writer of both requests is the rev-limit decision
  0xe910; 0xf960 is the per-channel consumer (tables 0x4e27c/0x4e2c8).
- `docs/investigations/60E15120_N3J1E/reviews/fueling/README.md` — scope
  includes "fuel cut / rev limit"; §4 "Fuel-cut requesters of a464/a465 and
  the 0x4e27c/0x4e2c8 tables" (resolved in its §9: sole writer 0xe910);
  lists 0xee82 `rev_limit_conditionals`, 0xee64 `rev_limit_fuel_cut_init`.
- `docs/architecture/design/README.md` — lines ~365/~377: call-graph rows
  `fuel_cut_rpm_condition 0x18cfe`, `rev_limit_conditionals 0xee82`, and
  "fuel cut / rev limit: fuel_cut_arbitration 0xedc4 (a444/a445 <- a464/a465)".
- `docs/investigations/60E15120_N3J1E/intake_solenoids_report.md` — §11
  "Rev-limiter behavior patcher (see SPEC)": repoints the 0xedc4 call site to a
  cave, links reviews/limiter/README.md.
- `docs/subsystem-logic/immobilizer_report.md` (+ reviews/immobilizer/) —
  0xe2d4 `fuel_cut_bitmask_build` reads immo flag 0xffffc1d0; c1d0==0 →
  DAT_ffffa430 |= 3; fuel-cut gate consumer of 0xe2d4.
- `docs/subsystem-logic/fuel_pump_control_report.md` — fuel-cut arbitration
  and injectors-off flag 0xffffa42c feeding pump request grace terms.
- `docs/subsystem-logic/knock_control_report.md` (+ reviews/knock_control/) —
  timing_retard_fast_task 0x145c8 = 0x1391c + 0x13b40 + throttle/rev-limit/AC
  retards; cross-links the limiter review.
- `docs/subsystem-logic/throttle_dbw_control_report.md` — limp plate 20.0,
  `limp_home_request` 0xffffcc99, demand clamp min(…, 0xffffc028) (throttle
  limp is a separate limp from the rev limiter).
- `docs/investigations/60E15120_N3J1E/cruise_control_report.md` +
  `reviews/cruise_control/` — demand 0xffffa9bc = min(max(TP%, cruise bcf8),
  limiter 0xffffc028).
- `docs/investigations/60E15120_N3J1E/os_scheduling_deep_dive_report.md` —
  rev_limit_countdown 0xffffa4ae (0xee82), fuel-cut-after-reset timer.
- `docs/investigations/60E15120_N3J1E/idle_control_report.md` —
  fuel_cut_resume_threshold.
- `docs/investigations/60E15120_N3J1E/labeling/calibration_extraction_report.md`
  — §79: "Rev limiter at 0x6d54c is a standalone scalar".
- `docs/investigations/60E15120_N3J1E/labeling/cross_ecu/` — cross-ROM function
  aliases `fuel_cut_arbitration` / `fuel_cut_init` / `fuel_cut_rpm_condition` /
  `rev_limit` (cross_rom_function_aliases.tsv) and RomRaider descriptor
  "Fuel Cut" matches.
- `docs/investigations/60E15120_N3J1E/labeling/source_review/` —
  accepted_function_aliases.tsv: `0xedc4 fuel_cut_arbitration` (line 80),
  `0xe2d4 fuel_cut_bitmask_build` (line 621, computes DAT_ffffa430);
  accepted_ram_aliases.tsv: 0xffffa444/a445 flags, a4a2/a4a3 prev mirrors,
  0xffffc028 in the 0x193c4 throttle-demand clamp note. (0xe910 / 0x20df0 /
  0xeefe have no accepted alias rows; 0xeefe = `calculateRevLimiterFuelCut`
  exists only as a ref_ name in `data/labels/60E15120_N3J1E/reference_functions.tsv:674`.)
- `docs/investigations/60E15120_N3J1E/labeling/rx8defs-analysis/` — upstream
  RX8Defs function/table label soup (FuelCut*, RevLimit, revLimitFuelCutInit,
  fuel_cut_fuel_resume_* tables).
- `docs/references/rx8club-user-guide-thread.md` — upstream forum notes:
  "Rev limit function 0xeefe, rev-limit cal 0x6da4c, RPM signal pointer 0xef5a,
  fuel-cut function pointer".
- `docs/investigations/60E15120_N3J1E/labeling/defs-merge/relabel_2026-11-02.json`
  — descriptors 0x68fe0 / 0x68ffc (the coolant-margin tables).

Terms with **no** docs/ hit: `calculateRevLimiterFuelCut` (only in
`data/labels/.../reference_functions.tsv`), `0xffffa430` as a standalone
docs token (covered via 0xe2d4 alias text), `0xe910`/`0x20df0` outside
reviews/limiter/README.md.

### ROADMAP.md limiter/limp items

- "limiter (rev limit / fuel cut / limp)" (lines ~76-82): at survey time
  reviews/limiter/ held only a README and fuel-cut arbitration 0xedc4 was a
  subsection of fueling_control_report.md; the dedicated limiter report +
  labels now exist.
- Remaining reimplementation subsystems (line ~283) include "limiter".
- No other limiter/limp ROADMAP items; "limp" elsewhere refers to the
  throttle limp plate (throttle_dbw), not the rev limiter.

## Files written

- this file: `docs/investigations/60E15120_N3J1E/reviews/limiter/cross_rom_and_docs.md`

No other files were created or modified; no git mutations performed.
