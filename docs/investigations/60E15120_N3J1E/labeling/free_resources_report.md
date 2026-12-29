# Free flash / free memory per ROM — corpus-wide resource scan (for patch planning)

Reference ROM: `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin`
(SHA-256 `a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1`).
Corpus: the 10 upstream stock ROMs + our own dump `binaries/dumps/60E0G500_N3ZHEC.bin`
= **11 unique ROMs** (`60E0FC00.bin` is byte-identical in `Stock_ROMs/` and
`Data_binaries/`, SHA-256 `476ddcbe…`, counted once). No binary is modified by
this study. Method disclaimer: free-flash numbers are scanned from raw ROM bytes;
free-memory numbers come from booting each real ROM in the SH-2E emulator
(`utilities/scripts/emu/`, 2M cycles to the idle loop 0x3dac) with per-byte RAM
write tracking (idle boot), refined by a static allocation analysis of the
60E15120 disassembly (§10) that removes code-referenced cells from the
idle-free window. Both RAM methods are corrected in §10: the boot RAM
self-test's content-preserving writes dominate the write-tracking measurement,
and the §10 "static-free islands" are live pointer-indexed arrays (evidence:
[reviews/free_resources_ram](../reviews/free_resources_ram/README.md)).

**Related reports:** [live_tuning_feasibility_report.md](live_tuning_feasibility_report.md)
(the study these numbers feed — its 60E15120_N3J1E figures are cross-checked
against this scan in §7), [uds_mode22_dispatch_report.md](../uds_mode22_dispatch_report.md)
§12.1 (D3 checksum range/hole), [learnings.md](../../../learnings.md) (patcher
free-run pattern), [calibration_extraction_report.md](calibration_extraction_report.md)
(cal-region layout per ROM), [flash-memory-layout.md](../../../architecture/flash-memory-layout.md)
(the corpus-wide memory-layout report these free-space numbers feed; its §3/§4.3
chart the per-ROM free-app-flash runs, and its §8 re-verifies the cave/SBL-gap
bytes against this scan's §3), [reviews/free_resources_ram](../reviews/free_resources_ram/README.md)
(rule-7 evidence for the §10 RAM corrections: static re-verification log,
self-test-aware emulator write tracking, regeneration test).

## 1. Executive summary

- **Free memory (RAM) is identical on all 11 ROMs at idle boot:** after a
  2M-cycle boot, the only never-written run ≥32 B in the 32 KiB RAM
  (0xffff6000–0xffffe000) is **0xffff8000–0xffff92ff = 4,864 B**; 27,904 of
  32,768 bytes are touched. Excluding the 393 labeled RAM cells
  (`accepted_ram_aliases.tsv` union + 0xffff8038), the largest contiguous
  never-written runs are **0xffff8901–0xffff90f3 (2,035 B)** and
  **0xffff807d–0xffff8787 (1,803 B)** — never-written, not free (see the
  correction below). This matches the feasibility report's 60E15120_N3J1E numbers
  exactly (verification in §7). **Both RAM conclusions are corrected in §10:**
  the write-tracking measurement is dominated by the boot RAM self-test
  (27,900 of the 27,904 touched bytes are self-test writes; only 303 bytes are
  written by everything else in the whole boot), and the §10 "static-free"
  islands inside the window are live pointer-indexed arrays — the window has
  no large contiguous static-free run. The best candidate shadow region is
  **0xffff7690–0xffff7fff (2,416 B)**, just below the window, with the caveats
  listed in §10.
- **Free app flash varies widely: 899 B – 21,956 B** (0xFF runs ≥16 B in
  0x2000–0x7ffff). Common to **all 11 ROMs**: the 196 B run
  **0x7fb8c–0x7fc4f** (the patchers' code cave, right before the IVT at
  VBR 0x7fc50), a 127 B cal-area run, and the CVN-neutral SBL run
  **0xb0e–0xfdf (1,234 B)** (the app checksum starts at 0x2000, D3 — verified
  for 60E15120_N3J1E; see §9 before relying on it for other ROMs).
- **60E15120_N3J1E is nearly the tightest**: 2,378 B total app free (largest
  run 928 B at 0x7f760–0x7faff), only 60E32000_N3M5E is tighter (899 B).
  The roomiest are 60E0FB00/60E0FC00 (21,956 B, incl. a 13,244 B run
  0x69f44–0x6d2ff).
- Consequence for live tuning (feasibility report): the candidate RAM shadow
  region **0xffff7690–0xffff7fff (2,416 B)** is the same on every ROM (same
  firmware family, same RAM map — verified at static level corpus-wide, §10),
  so the patch design is portable, but its runtime safety under a drive cycle
  is unverified (§9) and the keep-alive window must not be used; the code-cave
  budget is per-ROM and must be re-discovered per ROM (the patchers already do
  verified-all-0xFF discovery).

## 1a. Plain-language summary

We measured how much empty space each ROM has, two ways. Flash ("ROM") space is
just counted by scanning for erased (0xFF) bytes. RAM space can't be scanned —
memory starts random-ish and the firmware writes to its variables — so we booted
every ROM in the emulator for 2 million instructions and recorded every RAM byte
the firmware ever wrote; whatever was never touched is free. Result: every ROM
leaves the same 4.8 KB block at 0xffff8000–0xffff92ff untouched at idle — but
two corrections apply (§10). First, that boot writes almost nothing outside its
own power-on self-test (27,900 of the 27,904 touched bytes are self-test
writes), so "untouched at idle" mostly describes the self-test's coverage, not
runtime usage. Second, a static check of the code shows the 4.8 KB block is
heavily structured — the EEPROM mirror at 0xffff8000–0xffff80ff plus live
pointer-indexed arrays based at 0xffff8108 and 0xffff8908 whose indexed bodies
cover the rest — so there is no large provably-free run inside it. The
genuinely unreferenced region is **0xffff7690–0xffff7fff (2,416 B)** just below
the block: the boot self-test writes and restores it at every power-on, nothing
else references it, and no post-boot write touched it in the emulator — but
runtime usage under a real drive cycle still needs on-hardware measurement.
Flash headroom differs per ROM (0.9–22 KB), but every ROM has the same 196-byte
cave at 0x7fb8c plus ~1.2 KB in the bootloader area that the checksum doesn't
cover.

## 2. Method (condensed pseudocode)

```python
# --- free flash: raw byte scan per ROM ---
rom = read(path); sha = sha256(rom)
for region, lo, hi in (("sbl", 0, 0x2000), ("app", 0x2000, len(rom))):
    runs = maximal 0xFF runs with length >= 16 in [lo, hi)   # report all

# --- free memory: emulator boot with write tracking ---
import emu; from opdec import OPMNEM
# measurement-only opcode-table widening (E8): SH-2E software manual
# (rej09b0316_sh_2esm.pdf, operation code map) assigns the full
# 0x7xxx=ADD #imm,Rn, 0x9xxx=MOV.W @(disp,PC),Rn, 0xAxxx=BRA, 0xBxxx=BSR,
# 0xDxxx=MOV.L @(disp,PC),Rn spaces; the 60E15120 corpus table only has the
# combos that ROM executes, so inject the missing words (handlers recompute
# EA/target from the opcode bits themselves). Not a repo change.
for op in 0x7000..0x7fff: OPMNEM.setdefault(op, ('add', f'0x{op&0xff:02x},r{(op>>8)&0xf}'))
for op in 0x9000..0x9fff: OPMNEM.setdefault(op, ('mov.w', '@(0x0,pc),rN'))
for op in 0xa000..0xbfff: OPMNEM.setdefault(op, ('bra'/'bsr', '0x0'))
for op in 0xd000..0xdfff: OPMNEM.setdefault(op, ('mov.l', '@(0x0,pc),rN'))
prof, bus, cpu = emu.build(profile)          # existing profile, or the
                                             # 60E15120 profile cloned with
                                             # rom.path/sha256/size swapped
wrap bus.write8/16/32 to record touched RAM bytes in [0xffff6000, 0xffffe000)
emu.run(prof, bus, cpu, 2_000_000)           # all 11 ROMs reach the cycle limit
free_runs = maximal never-written runs >= 32 B
free_runs_excl = same but excluding the 393 labeled RAM cells
```

Correction (see §10 and [reviews/free_resources_ram](../reviews/free_resources_ram/README.md)):
the plain write-tracking above counts the boot RAM self-test's writes (routine
0xd518..0xd673 plus SP-switch helpers 0x4c70..0x4c83) as runtime usage. The
corrected measurement attributes every write to its issuing PC and separates
self-test writes from normal (post-self-test) writes:
`utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py`,
evidence log in the review folder.

## 3. Key tables / structures (measured)

### Free flash per ROM (0xFF runs ≥16 B; app = 0x2000–0x7ffff, SBL = 0x0–0x1fff)

| ROM | SHA-256 (12) | app free total | largest app runs (addr–end, len) | SBL free |
|---|---|---:|---|---|
| 60E0E500 | c05dfd0422b2 | 16,738 B / 9 runs | 0x7d710–0x7faff 9200; 0x6aab4–0x6c5ff 6988; 0x7fb8c–0x7fc4f 196; 0x6c661–0x6c6df 127 | 0xb0e–0xfdf 1234 |
| 60E0E700_N3YLEE | bba52346a076 | 15,922 B / 9 runs | 0x7d7c0–0x7faff 9024; 0x6ad34–0x6c5ff 6348; 0x7fb8c–0x7fc4f 196; 0x6c661–0x6c6df 127 | 0xb0e–0xfdf 1234 |
| 60E0FB00 | 3d32e2591a11 | 21,956 B / 9 runs | 0x69f44–0x6d2ff 13244; 0x7db15–0x7faff 8171; 0x7fb8c–0x7fc4f 196; 0x6d361–0x6d3df 127 | 0xb0e–0xfdf 1234 |
| 60E0FC00 | 476ddcbed454 | 21,956 B / 9 runs | same layout as 60E0FB00 | 0xb0e–0xfdf 1234 |
| 60E15120_N3J1E | a7cd953c2a87 | 2,378 B / 9 runs | 0x7f760–0x7faff 928; 0x6bc7c–0x6bfff 900; 0x7fb8c–0x7fc4f 196; 0x6c061–0x6c0df 127; 0x7fb08–0x7fb7f 120 (checksum hole); +26/24/19/38 B gaps | 0xb0e–0xfdf 1234 |
| 60E1B900 | b0dc94f96e8e | 21,300 B / 8 runs | 0x6a1dc–0x6d2ff 12580; 0x7db15–0x7fb7f 8299; 0x7fb8c–0x7fc4f 196; 0x6d361–0x6d3df 127 | 0xb0e–0xfdf 1234 + 0x1fc4–0x1fff 60 |
| 60E1C500_N3J6EB | b3b6e1e41682 | 16,026 B / 8 runs | 0x7d710–0x7fb7f 9328; 0x6ad84–0x6c5ff 6268; 0x7fb8c–0x7fc4f 196; 0x6c661–0x6c6df 127 | 0xb0e–0xfdf 1234 + 0x1fc4–0x1fff 60 |
| 60E1D400 | 344cb8b960eb | 5,558 B / 8 runs | 0x6c270–0x6cdff 2960; 0x7f308–0x7fb7f 2168; 0x7fb8c–0x7fc4f 196; 0x6ce61–0x6cedf 127 | 0xb0e–0xfdf 1234 + 0x1fc4–0x1fff 60 |
| 60E32000_N3M5E | d5406459cc0b | 899 B / 8 runs | 0x7fa0c–0x7faff 244; 0x7fb8c–0x7fc4f 196; 0x7144c–0x714ff 180; 0x7fb08–0x7fb7f 120 (hole) | 0xb0e–0xfdf 1234 + 0x1fc4–0x1fff 60 |
| 60E32000_N3N5EB | 6c043bd4c958 | 1,117 B / 6 runs | 0x7f938–0x7fb7f 584; 0x70f38–0x70fff 200; 0x7fb8c–0x7fc4f 196; 0x71061–0x710bf 95 | 0xb0e–0xfdf 1234 + 0x1fc4–0x1fff 60 |
| 60E0G500_N3ZHEC | a33f79a4f1c4 | 6,214 B / 9 runs | 0x6bfd8–0x6cdff 3624; 0x7f308–0x7faff 2040; 0x7fb8c–0x7fc4f 196; 0x6ce61–0x6cedf 127 | 0xb0e–0xfdf 1234 |

Notes: the cal area starts at 0x6c000 (0x6d000 for 60E0FB00/60E0FC00/60E1B900,
0x71000 for 60E32000) — runs below that are in the descriptor/code gap, runs
above are inside the cal region; both are usable for cal blocks, but code caves
must be decode-verified (patcher pattern). Runs ending at 0x7fb7f include the
checksum hole 0x7fb00–0x7fb7f (CVN-neutral, D3 — verified for 60E15120_N3J1E).

### Free memory per ROM (measured, emulator write-tracking, 2M-cycle boot)

| ROM | boot result | touched RAM bytes | never-written run(s) ≥32 B | largest runs excl. labeled cells |
|---|---|---:|---|---|
| all 11 ROMs | cycle limit reached (idle 0x3dac) | 27,904 / 32,768 | 0xffff8000–0xffff92ff = 4,864 B (single run) | 0xffff8901–0xffff90f3 2035; 0xffff807d–0xffff8787 1803; 0xffff9151–0xffff92ff 431; 0xffff87b1–0xffff88ff 335 |

§10 then removes the 308 B of that window the code can still reference (EEPROM
mirror, DTC master, … — corpus-wide: 137–180 latent literals per ROM), but the
§10 correction shows the rest of the window is **not** free either: its largest
runs are live pointer-indexed arrays (bases 0xffff8108 and 0xffff8908, §10), so
the window has no large contiguous static-free run. The candidate unreferenced
pool is 0xffff7690–0xffff7fff (2,416 B) below the window (§10).

## 4. Labeling applied

None — measurement report; no labels changed. The 393 excluded RAM cells come
from the existing `accepted_ram_aliases.tsv` files (60E15120_N3J1E, 60E0G500_N3ZHEC)
plus the prose-documented 0xffff8038.

## 5. Corrections

No labels changed (measurement report). Corrections to this report's own RAM
figures, each proven in [reviews/free_resources_ram](../reviews/free_resources_ram/README.md):

- The idle-free window was first quoted as 4,864 B usable, then as 3,852 B
  static-free (largest contiguous 1,087 B at 0xffff8109–0xffff8547) after
  removing 308 B of code-referenced cells. Both figures are wrong: the
  window's largest runs are live pointer-indexed arrays (bases 0xffff8108 and
  0xffff8908, §10), so no large contiguous static-free run exists inside it.
- The write-tracking "never written at idle" figure measured the boot RAM
  self-test's coverage, not runtime usage: 27,900 of the 27,904 touched bytes
  are self-test writes and only 303 bytes are written by everything else in
  the whole 2M-cycle boot (§10).
- The candidate unreferenced region 0xffff7690–0xffff7fff (2,416 B) is added
  (§10), with its caveats.

The opcode-table widening used for booting the 7 un-profiled ROMs is a
measurement-time shim only (E8 stays open for the repo's opdec.py); it changed
no committed file and no emulator semantics for the 60E15120 corpus.

## 6. Files

- This report: `docs/investigations/60E15120_N3J1E/labeling/free_resources_report.md`
- `docs/investigations/60E15120_N3J1E/labeling/live_tuning_feasibility_report.md` — §3/§7
  now cross-reference this scan (verification of its numbers)
- `docs/architecture/flash-memory-layout.md` — downstream corpus-wide layout
  report; consumes this scan's free-flash totals (§3) and RAM window (§10),
  and re-verifies the cave/SBL-gap bytes in its §8
- Raw measurement JSON: session scratchpad (`/tmp/free_res_scan.json` flash/RAM
  scan, `/tmp/ram_static.json` static allocation analysis), methods in §2/§10;
  no binaries touched.
- Rule-7 evidence for the §10 RAM corrections:
  [reviews/free_resources_ram](../reviews/free_resources_ram/README.md)
  (`static_reverify_log.txt`, `emulator_write_tracking.txt`, `validation.json`),
  generated by `utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py`
  and `utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py`,
  regeneration/method tests in `tests/test_free_resources_ram.py`.

## 7. Validation

- **Cross-check against the feasibility report (the point of this pass):**
  | claim in live_tuning_feasibility_report.md | this scan (60E15120_N3J1E) | match |
  |---|---|---|
  | free-flash runs 0x7f760–0x7faff 928 / 0x7fb08–0x7fb7f 120 / 0x7fb8c–0x7fc4f 196 / 0x6bc7c–0x6bfff 900 / 0x6c061–0x6c0df 127 (+small gaps), total ≈2.2 KiB | identical runs; total 2,378 B | yes |
  | SBL-region run 0xb0e–0xfff 1,234 B | 0xb0e–0xfdf 1,234 B (0xfe0–0xfff is the vector area, not 0xFF) | yes |
  | never-written RAM 0xffff8000–0xffff92ff 4,864 B after 2M-cycle boot | identical | yes |
  | largest runs excl. labeled cells 0xffff8901–0xffff90f3 2,035 B / 0xffff807d–0xffff8787 1,803 B | identical (0xffff8901 len 2035, 0xffff807d len 1803) | yes |

  The feasibility report's SBL-run claim quoted above has since been corrected
  in that report (end 0xfdf, not 0xfff).
- Every ROM's SHA-256 re-computed during the scan and quoted in §3; the
  reference ROM hash in the header equals the submodule ROM's hash.
- The [flash-memory-layout report](../../../architecture/flash-memory-layout.md)
  pass (its §8) independently re-verified this scan's bytes across all 11
  ROMs: cave 0x7fb8c–0x7fc4f and SBL gap 0xb0e–0xfdf all-0xFF, and its
  free-flash totals match §3.
- §10 static analysis re-run deterministically from the committed disassembly
  (`firmware_disassembly.asm`) and ROM bytes: 4,546 point refs + 768 intervals,
  392/393 labeled aliases matched, 308 window refs — quoted above. These are
  point refs and light base+disp intervals only; the stride-indexed arrays they
  missed are documented and proven in §10.
- **§10 RAM corrections re-verified (rule 7):**
  `python utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py` —
  ALL PASS (73 raw-ROM word/SHA checks, 11-ROM u32-literal census, disassembly
  literal resolution reproducing the 4,546-cell Method A count exactly); log
  [reviews/free_resources_ram/static_reverify_log.txt](../reviews/free_resources_ram/static_reverify_log.txt),
  regeneration test `tests/test_free_resources_ram.py`.
- **Self-test-aware emulator measurement:**
  `python utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py`
  (2M cycles, profiles 60E15120_N3J1E + 60E0G500_N3ZHEC, identical results):
  27,900 of 27,904 touched bytes are boot self-test writes, 303 normal; zero
  normal writes inside 0xffff7690–0xffff7fff; self-test written coverage is
  exactly 0xffff6000–0xffff7fff and 0xffff9300–0xffffdffb; log
  [reviews/free_resources_ram/emulator_write_tracking.txt](../reviews/free_resources_ram/emulator_write_tracking.txt).
- `python utilities/scripts/rx8-pcm-pipeline/validate_reports.py` — PASS.
- `python utilities/scripts/hash_binaries.py --check` — OK (no binary touched).
- `python -m pytest tests/` — 537 passed, 4 failed, 1 skipped (415 s, solo run);
  the 4 failures are generator-idempotence/consistency tests showing CRLF-vs-LF
  byte differences between this Linux box's generator output and the
  Windows-committed artifacts (environment issue, none touch the changed
  files; pre-existing status verified against the unmodified base).
  `tests/test_free_resources_ram.py` — 3 passed.

## 8. Memory map for validation

### Functions (reference ROM, function_index.tsv names)

| Address | Name | Role here |
|---|---|---|
| 0x0005a3f4 | `FUN_0005a3f4` | checksum engine — defines the covered range 0x2000–0x7ffff + hole (D3) |
| 0x0005a714 | `FUN_0005a714` | checksum finalize |
| 0x00003c2a | `os_dispatch` | idle loop 0x3dac reached by all 11 boots |

### RAM (accepted_ram_aliases.tsv aliases)

| Address | Alias | Role here |
|---|---|---|
| 0xffff807c | `inferred_ram_807c_ffff807c` | labeled cell inside the free window (excluded) |
| 0xffff9150 | `inferred_sensor_block_ffff9150` | labeled cell inside the free window (excluded) |

## 9. Limits

- **The emulator boot does not exercise runtime RAM usage** (the scheduler does
  not fire autonomously): post-self-test writes total 303 bytes in the whole
  2M-cycle boot, so every "never written at idle" figure in this report is a
  boot-coverage figure, not a runtime-usage measurement. Runtime free RAM under
  a drive cycle requires on-hardware measurement (§11); the earlier
  `hee_replay_load`/`hee_replay_step` replay idea over `data/logs/*.csv` does
  not lift this limit while the scheduler gap stands.
- **§10 Method A missed stride-indexed arrays whose base sits at the edge of a
  referenced cluster:** the island bases 0xffff8108 / 0xffff8908 were counted
  as point references (EEPROM-mirror / DTC clusters) while their indexed bodies
  (strides 8 and 0x34) cover the "free" runs — light per-function register
  tracking does not propagate loop-bound strides. Any future static-free claim
  needs loop-bound-aware interval tracking; the arrays are now documented in §10.
- **Idle-boot lower bound (flash and RAM):** all measurements are from a
  2M-cycle boot to idle (0x3dac) with default sensor inputs. Under a real drive
  cycle more RAM may be touched — re-measure on hardware before picking shadow
  addresses (same caveat as the feasibility report).
- **Checksum hole is verified only for 60E15120_N3J1E** (D3: skip
  0x7fb00–0x7fb7f). Other ROMs' checksum routines need the same literal-pool
  check before treating their 0x7fbxx runs as CVN-neutral.
- **0xFF scan ≠ usable cave:** runs inside the cal region are fine for cal
  blocks; code caves must be decode-verified word-by-word (patcher pattern),
  and flash block boundaries (SBL vs app blocks) matter for what the SBL
  erases/programs — the shared skeleton (8 KiB SBL block vs app image) is
  charted in [flash-memory-layout.md](../../../architecture/flash-memory-layout.md)
  §3, but erase/program granularity inside it is not verified — check before
  flashing anything (ROADMAP F gating).
- The 7 ROMs without committed profiles were booted on a clone of the
  60E15120 profile (rom path/sha swapped); per-ROM sensor/UDS addresses differ
  and their diag path is not dynamically executable yet (E8) — irrelevant for
  this RAM measurement, relevant for any per-ROM dynamic work.
- Free-RAM identity across ROMs is expected (same firmware family, same RAM
  map) but only *measured* at idle boot; treat per-ROM differences as
  "not yet measured" rather than "proven equal".
- §10 Method A caveats (remaining): base+disp intervals use light per-function
  register tracking (approximation — a base register reloaded mid-function may
  extend an interval); the static stack estimate covers call chains only, not
  interrupt nesting; Method B (raw u32 scan) misses mov.w sign-extended low16
  literals on ROMs without a committed disassembly, so per-ROM window counts
  (137–180) are lower bounds. The EEPROM-mirror identification rests on the
  0x55aa/0xaa55 magic at 0xffff8000 (0xd408/0xd44c) + the 256 B 93c56 dump
  size — solid, but the exact mirror extent (0x100 B assumed) is not proven
  cell-by-cell.

## 10. Static allocation analysis (beyond idle-boot measurements)

Idle-boot write-tracking only shows what boot *happened* to touch. To see what
the code *can* touch, we extracted every static RAM reference from the
60E15120_N3J1E disassembly and cross-scanned all ROMs at byte level. **Correction
(evidence: [reviews/free_resources_ram](../reviews/free_resources_ram/README.md)):**
the point-reference/interval method below missed stride-indexed arrays whose
bases sit at the edge of a referenced cluster, and the idle-boot write tracking
counted the boot RAM self-test's writes as runtime usage — both corrected below.

- **Method A (full disassembly, 60E15120_N3J1E):** every `mov.w/mov.l
  @(EA,pc),rN` whose literal-pool word lands in RAM (mov.w = sign-extended
  low16, mov.l = full32) is a direct cell reference; `mov.x @(disp,rN)` with rN
  tracked (light per-function register tracking) to a RAM base adds a
  base+disp interval; `add #imm,r15` prologues give stack frame sizes, combined
  with `callgraph.tsv` into a longest-chain estimate. Result: **4,546 direct
  point references + 768 base+disp intervals = 5,351 statically referenced RAM
  bytes** (range 0xffff6000–0xffffdffc), of which 392 match the labeled
  aliases — i.e. the label set covers the referenced cells well, and ~4,950
  referenced bytes were previously unlabeled. **Limit (proven, see below):** the
  light register tracking does not propagate loop-bound strides, so
  base+indexed arrays whose base is a point reference (e.g. 0xffff8108,
  0xffff8908) were counted only at their base cell while their indexed bodies
  cover the surrounding "free" runs.
- **Method B (raw byte scan, all 11 ROMs):** every 4-aligned big-endian u32 in
  the ROM with value in 0xffff6000–0xffffe000 is a mov.l literal-pool reference
  (2,674–2,810 per ROM). Inside the idle-free window 0xffff8000–0xffff92ff each
  ROM has **137–180 such literals** — the latent usage is corpus-wide, not an
  artifact of one ROM. (mov.w low16 literals are only captured by Method A;
  for other ROMs Method B is a lower bound.)
- **Method C (dynamic stack):** reset SP = 0xffffdfa0 (vector 4); the app entry
  at 0xd204 first installs **SP = 0xffff768c** (value loaded from ROM table
  entry 0xd730, installed by helper 0x4c7c `mov r4,r15` via the 0x9e68 chain —
  the cell is dual-purpose, see below) and the self-test temporarily switches
  SP to 0xffffdff8; task contexts are **8 bytes each × 19 =
  0xffff7408..0xffff749f** (context pointer from task-record `+4`, saved SP at
  context `+4`, context `+2` initialized to 0xff; task table ROM 0x4990,
  stride 16, count word 0x493c = 0x13) with stacks growing down from
  `os_task_stack_base` 0xffff7408; observed low-water mark during
  the 2M idle boot = **0xffff73e8** (reproduced by the self-test-aware
  measurement: normal writes span 0xffff73e8..0xffff7408); static longest-call-chain estimate ≈
  **10,284 B** (largest single frame 8,972 B, chain rooted at 0x61092), i.e.
  worst-case main-stack bottom ≈ `inferred_ram_b584_ffffb584` 0xffffb584 — above the keep-alive
  window and the candidate pool, but interrupt nesting is not included in that estimate.

**Classification:** static allocations = the 5,351 literal/interval-referenced
bytes **plus the stride-indexed array bodies proven below** (globals: engine
state 0xffffa000–0xffffdxxx bins are densest, EEPROM
mirror at 0xffff8000–0xffff80ff — 0xffff8000 holds the 0x55aa/0xaa55 EEPROM
magic, see 0xd408/0xd44c, matching the 256 B 93c56 IC420 dump; live arrays based
at 0xffff8108, 0xffff8548, 0xffff8908 and 0xffff87b0, see the correction
below); dynamic
allocations = stacks (above) plus the pointer-driven ring buffers (queue state
`queue_state_base` 0xffff9304+3i, bufs 0xffff9310/0xffff93d8/0xffff94a0/0xffff96f8, diag response
ring 0xffffd962, UDS RX `uds_rx_buffer` 0xffffddc8).

### Latent references inside the idle-free window (60E15120_N3J1E, Method A)

| cluster | bytes | note |
|---|---:|---|
| 0xffff8000–0xffff8004, 0xffff802c–0xffff8108 | 195 | EEPROM mirror (magic at 0xffff8000; 93c56 = 256 B) |
| 0xffff8548, 0xffff8658–0xffff87be | 360 | incl. `dtc_master_table_21` 0xffff87b0 |
| 0xffff8900–0xffff8910, 0xffff893a | 18 | incl. `dtc_master_current_index` 0xffff8900 |
| 0xffff8d4c–0xffff8d56, 0xffff8e6c–0xffff8f97, 0xffff8f98–0xffff8fe8 | 125 | |
| 0xffff9010–0xffff9110, 0xffff9150–0xffff917e | 304 | incl. labeled 0xffff9150 |

308 bytes total **as point references** — but subtracting only them from the
4,864 B window does **not** leave static-free space: the window's largest runs
are live pointer-indexed arrays whose bases sit inside the clusters above
(correction, evidence in [reviews/free_resources_ram](../reviews/free_resources_ram/README.md)).

### Correction: the window's large runs are live pointer-indexed arrays

- **0xffff8109–0xffff8547 (old "1,087 B free run"):** live cell array based at
  **0xffff8108** (pool 0x27154, loaded at 0x27034 and 7 further sites; the base
  is the last byte of the EEPROM-mirror cluster above). Clear loop 0x27034:
  cell = `0xffff8108 + 8·i + 0x220·bank`, i = 0..67 (`mov #0x44` at 0x27060,
  `add 0x8,r13` at 0x27066), bank = 0..1 (`mov #0x2` at 0x2706a, base += 0x220
  at 0x27078) → spans **0xffff8108..0xffff8547**. Indexed apply site 0x281e0
  (`shll2`+`shll` = index×8 at 0x281e6/0x281e8, `add r10,r13` at 0x281f4).
  The same loop walks a second 2-byte-stride array based at **0xffff8548**
  (pool 0x27158, bank stride 0x88). N3ZHEC references cells inside the run
  directly (6 cells: 0xffff810c/8114/811c/8124/812c/8130) — the base choice
  varies per ROM (corpus: the 0xffff810c literal exists in 10/11 ROMs), the
  run is live either way.
- **0xffff893b–0xffff8d4b (old "1,041 B free run"):** live entry array based at
  **0xffff8908** (pools 0x63670 init / 0x637b0 live loop; the base sits inside
  the 0xffff8900–0xffff8910 DTC cluster above), **21 entries × 0x34**
  (`mov #0x15` at 0x63686, `mov #0x34` at 0x6368a, `mul.l r5,r14` at 0x636a6),
  init span 0x444 (pool 0x63662) with per-entry writes reaching offset +0x32 →
  written span **0xffff8908..0xffff8d7a**, plus bound cell 0xffff8d4c
  (pool 0x637a4). N3ZHEC references 0xffff8962 inside the run directly (0x643ac).
- **0xffff87bf–0xffff88ff (old "321 B free run"):** N3ZHEC shows exactly
  **11 directly referenced cells 0xffff87c0..0xffff87e2**, indexed from
  `dtc_master_table_21` 0xffff87b0 (the cluster above).

So the keep-alive window 0xffff8000–0xffff92ff has **no large contiguous
static-free run**; the old figures "3,852 B static-free / largest 1,087 B /
1,041 B / 321 B" are withdrawn.

### Boot RAM self-test and the write-tracking false positive

The boot self-test (app entry 0xd204 → 0x9e68 → routine 0xd518..0xd60c, march
helper 0xd648..0xd673, SP-switch helpers 0x4c70..0x4c83) writes **every byte of
0xffff6000..0xffff7fff** (save → march #2 → restore, content-preserving; save
area 0xffff9300..0xffffb2ff) and zero-fills **0xffff9300..0xffffdffb** via
march #1 + DMAC0 (registers 0xffffecb0..0xffffecce, CHCR0 0x1f0128; ROM bound
table 0xd730..0xd748). Measured with PC-attributed write tracking
(`utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py`,
2M cycles, profiles 60E15120_N3J1E + 60E0G500_N3ZHEC, identical results):
**27,900 of the 27,904 touched bytes are self-test writes; only 303 bytes are
written by everything else** (os_init/task-context init at
0xffff73e8..0xffff768b — reproducing the Method C low-water mark 0xffff73e8 —
plus the idle stack top 0xffffdf48..0xffffdfff). The self-test written coverage
is exactly 0xffff6000..0xffff7fff (8,192 B) and 0xffff9300..0xffffdffb
(19,708 B). Consequence: the §3 "never written at idle" window measures
self-test coverage, not runtime usage; the emulator scheduler does not fire
autonomously, so runtime usage is not exercised at all (§9).

### Candidate unreferenced pool 0xffff7690–0xffff7fff (2,416 B)

- **Static:** zero fixed cell references in N3J1E and N3ZHEC (disassembly-level,
  mov.l + mov.w resolved); corpus-wide u32 census: exactly two literals per ROM
  inside the range, both 0xffff7fff (the ~0x8000 bitmask loaded at instruction
  0x3604 and the self-test region-end bound at ROM 0xd738). The 0xffff768c
  literal exists in 7/11 ROMs; mov.w low16 forms are unresolved on the 9 ROMs
  without committed disassembly (lower bound, §9).
- **Dynamic:** zero post-self-test ("normal") writes inside the pool in the
  2M-cycle emulator boot (both profiles); the pool lies outside the self-test
  save area (0xffff9300..0xffffb2ff) and the DMAC zero-fill range.
- **Caveats:** (a) the pool **is written at every boot** by the self-test and
  restored, so its content is power-on entropy and a boot-hook shadow init must
  run after the self-test; (b) the cell below it, **0xffff768c, is
  dual-purpose** — five software write sites (divide exits 0x408c/0x4134/0x41fc
  writing 0x44e, float-validity path 0x46cc writing 0x44d at 0x4712 and 0x44c
  at 0x4718) **and the app-entry SP value** (0xd204 loads u32@0xd730 =
  0xffff768c, installed via 0x4c7c) — keep a guard band; (c) one data-dependent
  signed-indexed access (0x34ac..0x34ba, EA = 0xffff762c + 2·int8(cell), sole
  base loader 0x34b0) has a theoretical static reach to 0xffff772c (~156 B into
  the pool's lower edge); its index cell is initialized to 0xff (−1 → EA
  0xffff762a) and no write was observed at idle — candidate-level risk, not
  proven safe; (d) runtime drive-cycle usage is unmeasured (§9) — re-measure on
  hardware before fixing shadow addresses; (e) the pool sits below the
  worst-case main-stack bottom 0xffffb584 (Method C), so no stack conflict.

## 11. Related subsystems / next steps

- Feeds [live_tuning_feasibility_report.md](live_tuning_feasibility_report.md):
  candidate RAM shadow region 0xffff7690–0xffff7fff (2,416 B) on every ROM
  (static level), with the §10 caveats — the keep-alive window must not be
  used; cave budget per-ROM per §3.
- Next measurement step: runtime free-RAM under a drive cycle on hardware
  (the emulator scheduler gap blocks replay-based measurement, §9) — required
  before any shadow address is fixed; an external collaborator's live 32 KiB
  capture (intake note, uncommitted) is consistent with the pool being unused
  at runtime but is not repo-verified.
- If a ROM-specific patcher is written, re-run the free-flash scan for that
  ROM (the patchers already do verified-all-0xFF discovery) and record the
  chosen cave here.
