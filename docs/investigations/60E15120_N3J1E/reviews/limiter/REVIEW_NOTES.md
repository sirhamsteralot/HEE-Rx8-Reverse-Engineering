# Limiter review notes — sceptical re-check (2026-12-08)

Scope: re-verification of the limiter claims against the raw ROM bytes, the
committed disassembly and the emulator, per AGENTS.md rule 7. Report:
[`docs/subsystem-logic/limiter_report.md`](../../../../subsystem-logic/limiter_report.md).

## What was re-checked, and how

1. **Raw-bin re-verification** — `utilities/scripts/rx8-pcm-pipeline/verify_limiter_chain.py`
   re-reads 72 pool words / instruction words / float constants cited by the
   report and `limiter_labels.json` directly from
   `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin`
   (SHA-256 asserted): 72/72 pass — `rawbin_reverify_log.txt`. Covers the
   `0x20df0` call pool word `0x20ffc = 0xedc4`, the `0xe2d4` flag pools
   `0xe3ee-0xe43e`, the `0xedc4` long pools `0xee50-0xee60`, the `0xe910`
   limit/request pools `0xea1e/0xea26/0xec66/0xedae/0xedb2`, the `0xeefa`
   state pools `0xef44-0xef62`, the `0x12938` pools `0x12a16-0x12a1a`, the
   `0xff04` accessor (body `937c 000b 6031`, pool `0x10000 = 0xa430`), the
   `0x84c2` thunk body `a343 0009`, table `0x4e27c` cells, and the float/word
   constants `0x6c744-0x6c750`, `0x6c736/0x6c738`, `0x72308/0x72310/0x72314`,
   `0xfa90`, `0x6c2d0/0x6c2d8/0x6c2e0`.
2. **Dynamic (emulator, `harness.call` on the booted profile)** —
   `dyn_limiter.txt`: `0xff04` returns `a430`; `0xedc4(param)` mapping
   (a464=1 → a444=a445=1, a430=0x3; a465 rising edge → param 6: a444=1,a445=0,
   a430=0x1, param 0: a444=0,a445=1, a430=0x2; held a465 → cleared, a430=0);
   `0xeefa` rpm hysteresis (6000 → a4ab=1; 9500 → a4ab=a4ac=1; 5000 → both 0).
   `dyn_e2d4.txt`: `0xe2d4` bit polarity per flag, `c1d0==0` cuts both banks
   (a430=0x3), else 0x0.
3. **Reference scan** — `refs_scan.txt`: every pc-relative pool reference to
   the tracked RAM/fn/table addresses (`a430`, `a444`/`a445` 13 refs each,
   `c028` 4 refs, `c1d0`, …), so the writer/reader lists in the report are
   complete, not sampled.
4. **Cross-ROM** — `cross_rom_and_docs.md`: the limiter body was compared
   byte-for-byte (same-address and relocated whole-block search) across all
   11 corpus ROMs; 8/10 stock ROMs share the reference body (relocated),
   the `60E32000` pair does not; the patcher README's "8/10" claim is confirmed.

## Corrections made during this pass

- `calculateRevLimiterFuelCut` (`ref_`) is keyed at `0xeefe`, the second
  prologue instruction of entry `0xeefa`; the accepted alias
  `rev_limit_state_update` is keyed at `0xeefa`. Both addresses recorded.
- The fueling review's open item "requesters of `a464`/`a465` = 0xf960" was
  wrong: `0xe910` is the sole writer of both requests; `0xf960`
  (`fuel_cut_channel_apply`) is the per-channel consumer. Folded back into
  `fueling_control_report.md` §10.2/§10.11 and `reviews/fueling/README.md`.
- `0x6c2a0` is `0x0000`, not `0xffff` (an earlier note in
  `tables_limiter.md` mis-stated the `a48e` fallback word; the report does not
  rely on it).

## Open questions

- Why two coolant-margin tables (`0x68fe0`/`0x68ffc`)? Identical 96 cells in
  the reference ROM; both feed `0xe910` (`a484`/`a488`). Split not established.
- Exact per-ROM relocation of the spark-consumer chain
  (`0x12938`/`0x128ac`/`0x129c0`/`0x142a4`) across firmware families — windows
  did not relocate-match; per-ROM docs own that.
- `0xe910` mode/threshold arithmetic (r12, `a48e` from `0x6c29a`/`0x6c29e`,
  counters `a490`-`a498`) — traced in `disasm_e910_decision.txt`, not
  dynamically exercised (needs full engine-state setup).
