# Free-resources RAM correction — review evidence (60E15120_N3J1E reference + corpus)

Evidence for the corrections folded into
[`docs/investigations/60E15120_N3J1E/labeling/free_resources_report.md`](../../labeling/free_resources_report.md)
and
[`docs/investigations/60E15120_N3J1E/labeling/live_tuning_feasibility_report.md`](../../labeling/live_tuning_feasibility_report.md)
(plus the downstream copies in
[`docs/architecture/flash-memory-layout.md`](../../../../architecture/flash-memory-layout.md)
and `ROADMAP.md` group F). Trigger: an external intake note
(`input/note-for-hee-multimap-and-live-sram-2026-12-26.md`, uncommitted per
rule 4) reported a live 32 KiB SRAM capture on a running `60E0E700_N3YLEE` and
challenged the §10 "static-free island" conclusions; every firmware-side claim
was re-verified here against the repo's own ROM copies before any report text
was changed.

## What was checked

- **Static, raw ROM + committed disassemblies** —
  [`static_reverify_log.txt`](static_reverify_log.txt), produced by
  [`utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py`](../../../../../utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py)
  (ALL PASS; regeneration test `tests/test_free_resources_ram.py`):
  - ROM SHA-256 re-computed for the reference `60E15120_N3J1E`, the note's ROM
    `60E0E700_N3YLEE` (byte-identical to the corpus copy) and the donor dump
    `60E0G500_N3ZHEC`.
  - Corpus u32-literal census (4-aligned BE) over all 11 ROMs: every ROM has
    exactly two u32 literals inside `0xffff7690..0xffff7fff`, both `0xffff7fff`
    (the `~0x8000` bitmask loaded at instruction `0x3604` and the self-test
    region-end bound in the ROM table at `0xd738`); the `0xffff768c` literal is
    present in 7/11 ROMs.
  - Disassembly-level literal resolution (`mov.l` + `mov.w` pc-literals) on
    N3J1E and N3ZHEC — reproduces the resource report §10 Method A point-reference
    count exactly (4,546 distinct RAM cells on N3J1E).
- **Boot RAM self-test, code level** (N3J1E, identical addresses in N3YLEE):
  app entry `0xd204` (VBR `0x7fc50`, FPSCR `0x40001`) → `0x9e68` → self-test
  `0xd518..0xd60c`; march helper `0xd648` (constants `0xa55a5aa5`/`0x5aa5a55a`);
  march #1 on `0xffff9300..0xffffdffb`; conditional save
  `0xffff6000..0xffff7fff` → `0xffff9300..0xffffb2ff`, march #2, restore; SP
  switched to `0xffffdff8` during the test (helpers `0x4c70`/`0x4c76`); DMAC0
  (registers `0xffffecb0..0xffffecce`, CHCR0 `0x1f0128`) zero-fills
  `0xffff9300..0xffffdffb`. ROM table `0xd730..0xd748` holds the region bounds
  (`0xffff768c`, `0xffff6000`, `0xffff7fff`, `0xffff8000`, `0xffff92ff`,
  `0xffff9300`, `0xffffdffb`).
- **Emulator, self-test-aware write tracking** —
  [`emulator_write_tracking.txt`](emulator_write_tracking.txt), produced by
  [`utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py`](../../../../../utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py)
  (2M cycles, profiles `60E15120_N3J1E` and `60E0G500_N3ZHEC`, identical
  results): of the 27,904 RAM bytes touched in the whole boot, **27,900 are
  boot self-test writes and only 303 are written by everything else**
  (os_init, task-context init, idle loop). The self-test writes cover all of
  `0xffff6000..0xffff7fff` (8,192 B, save/march/restore) and all of
  `0xffff9300..0xffffdffb` (19,708 B, march #1 + DMAC0). **Zero post-self-test
  writes land inside `0xffff7690..0xffff7fff`.** The original method's
  never-written window `0xffff8000..0xffff92ff` (4,864 B) reproduces exactly.

## Findings (the corrections)

1. **The §10 "static-free islands" are live pointer-indexed arrays.**
   - Island A (`0xffff8109..0xffff8547`): N3J1E array base **`0xffff8108`**
     (pool `0x27154`, loaded at `0x27034` and 7 further sites), cell =
     `0xffff8108 + 8·i + 0x220·bank`, i = 0..67 (`mov #0x44` at `0x27060`),
     bank = 0..1 (`mov #0x2` at `0x2706a`) → spans `0xffff8108..0xffff8547`;
     indexed apply site `0x281e0` (`shll2`+`shll` = ×8 at `0x281e6`/`0x281e8`).
     The base sits one byte below the old island boundary (it was counted in
     the EEPROM-mirror cluster) and the stride-indexed body covers the whole
     "free" run — Method A's interval tracking missed the reach. A second
     2-byte-stride array based at `0xffff8548` (pool `0x27158`) is walked by the
     same clear loop. N3ZHEC instead references cells inside the island
     directly (6 cells: `0xffff810c/8114/811c/8124/812c/8130`), matching the
     note's N3YLEE bases — the base choice varies per ROM, the island is live
     either way. Corpus: the `0xffff810c` literal exists in 10/11 ROMs.
   - Island B (`0xffff893b..0xffff8d4b`): N3J1E array base **`0xffff8908`**
     (pools `0x63670` init / `0x637b0` live loop), 21 entries × `0x34`
     (`mov #0x15` at `0x63686`, `mov #0x34` at `0x6368a`, `mul.l` at `0x636a6`),
     init span `0x444` (pool `0x63662`), per-entry writes reach offset `+0x32`
     → written span `0xffff8908..0xffff8d7a`, plus bound cell `0xffff8d4c`.
     N3ZHEC references `0xffff8962` inside the island directly (`0x643ac`).
   - Island C (`0xffff87bf..0xffff88ff`): N3ZHEC shows exactly **11 directly
     referenced cells `0xffff87c0..0xffff87e2`**, indexed from
     `dtc_master_table_21` `0xffff87b0`.
   - Consequence: the §10 figures "3,852 B static-free, largest contiguous
     1,087 B (`0xffff8109..0xffff8547`) + 1,041 B (`0xffff893b..0xffff8d4b`)"
     are wrong corpus-wide and were removed from all artifacts.
2. **The idle-boot write-tracker measured the boot self-test, not runtime
   usage.** 27,900 of 27,904 touched bytes are self-test writes; the emulator
   scheduler does not fire autonomously, so post-self-test ("normal") writes
   total 303 bytes in the whole 2M-cycle boot (OS contexts/ctrl block at
   `0xffff73e8..0xffff768b` — reproducing the §10 Method C init-stack low-water
   mark `0xffff73e8` — plus the idle stack top `0xffffdf48..0xffffdfff`).
   "Never written at idle" figures are therefore boot-coverage figures; runtime
   free RAM under a drive cycle is not measurable in this emulator and must
   come from hardware replay or on-car captures.
3. **Candidate shadow pool `0xffff7690..0xffff7fff` (2,416 B).** Zero fixed
   static references corpus-wide (only the two `0xffff7fff` bound/mask
   literals), zero post-self-test emulator writes, and it lies outside the
   self-test save area (`0xffff9300..0xffffb2ff`) and the DMAC zero-fill range.
   Caveats recorded in the reports: (a) it is written at every boot by the
   self-test and restored (content = power-on entropy), so a boot-hook shadow
   init must run after the self-test; (b) the cell below it, `0xffff768c`, is
   dual-purpose — five software write sites (values `0x44e`×3, `0x44d`, `0x44c`)
     and the app-entry SP value (installed via `0x4c7c` from the `0xd204`
   entry chain) — keep a guard band; (c) one data-dependent signed-indexed
   access (`0x34ac..0x34ba`, EA = `0xffff762c + 2·int8(cell)`, sole base loader
   `0x34b0`) has a theoretical static reach to `0xffff772c`, i.e. ~156 B into
   the pool's lower edge; its index cell is initialized to `0xff` (−1 → EA
   `0xffff762a`) and no write was observed at idle — candidate-level risk, not
   proven safe; (d) runtime drive-cycle usage is unmeasured (see finding 2).
4. **RTOS geometry corrected:** 19 tasks (ROM table `0x4990`, stride 16,
   count word `0x493c` = `0x13`, record 0 context pointer `0xffff7408`), but the
   RAM contexts are **8 bytes each × 19 = `0xffff7408..0xffff749f`** (context
   pointer from record `+4`, saved SP at context `+4`, context `+2` initialized
   to `0xff`), then the ready ring `0xffff74a0`, `os_ctrl_block` `0xffff7638`,
   ready bitmap `0xffff7668` — not a uniform 644 B TCB block, and no evidence
   for a fixed 19-way stack partition of `0xffff6000..0xffff7407`.
5. **Service-table insertion corrected** (feasibility report Tier 1/2): the
   dispatcher (`0x68dac`) stops at the first record whose service byte is
   `0xff` (pool `0x68ec4`), with a `0xff` index ceiling — so a patched service
   must be inserted *before* the sentinel with the sentinel relocated; replacing
   the sentinel record in place at `0x5ec90` makes the scan continue into the
   literal-pool data at `0x5ec9c` (first byte `0xbe` → bogus record
   handler `0x8007b011`) until a `0xff` byte or the index ceiling stops it.

## Region-by-region reading of the new-method never-written runs

The emulator log's "excluding self-test" runs are upper bounds, not free space:

| Run | Reading |
|---|---|
| `0xffff6000..0xffff73e7` (5,096 B) | task-stack region — written on hardware when tasks run; hidden here because the emulator scheduler does not fire |
| `0xffff74a2..0xffff75f7` (342 B) | OS-adjacent cells not touched at idle; static references exist nearby |
| `0xffff768c..0xffffa16b` (10,976 B) | contains the candidate pool `0xffff7690..0xffff7fff` **and** the keep-alive window `0xffff8000..0xffff92ff`, which is heavily structured (EEPROM mirror, the arrays of finding 1, DTC tables) — not free |
| `0xffffa16d..0xffffdf47` (15,835 B) | DMAC-zeroed volatile region; runtime stack/queue usage hidden by the emulator scheduler limit |
| `0xffffdfb8..0xffffdfe3` (44 B) | stack-top gap around the idle SP `0xffffdfa0` |

## Limits

- Emulator scheduler does not fire autonomously, so runtime RAM usage is not
  exercised; all "never written" figures are boot-coverage figures. Drive-cycle
  re-measurement on hardware (or verified on-car captures) is required before
  fixing shadow addresses.
- The emulator DMAC model copies `count` bytes where hardware 32-bit mode
  copies `count` longwords (CHCR `0x1f0128`); march #1's CPU writes cover the
  full volatile region in emulation regardless.
- `mov.w` low-16 literal forms are resolved only for the two ROMs with
  committed disassemblies (N3J1E, N3ZHEC); for the other nine ROMs the u32
  census is a lower bound.
- The external note's live-car measurements (entropy, changed-byte counts,
  4.199 V board-temp read) are not verifiable from repo artifacts and are
  treated as the collaborator's data; only their firmware-side implications
  were checked here.

## Files

- [`static_reverify_log.txt`](static_reverify_log.txt) — static evidence log
- [`emulator_write_tracking.txt`](emulator_write_tracking.txt) — emulator evidence log
- [`validation.json`](validation.json) — machine-readable record
- Generators: `utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py`,
  `utilities/scripts/rx8-pcm-pipeline/ram_write_tracking_selftest_aware.py`
- Tests: `tests/test_free_resources_ram.py` (log regeneration + method checks)
