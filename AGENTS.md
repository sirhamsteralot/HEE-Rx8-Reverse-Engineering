# AGENTS.md — working rules for this repo

Instructions for AI agents (and humans) working on the HEE Mazda RX-8 PCM
reverse-engineering effort. Read [`README.md`](README.md) first, plus
[`docs/learnings.md`](docs/learnings.md).

## Repo map (put things where they belong)

- `input/` — raw, uncommitted intake (ROM dumps, cloned repos, saved pages, tool installs). Never `git add` its contents; promote verified artifacts out of it.
- `submodules/` — upstream repos (`RX8Defs`, `Rx8Man`, `Mazda_RX8_PCM_ReverseEngineering`), **read-only context**. Never work, edit, or commit inside them; reference files by path + pinned commit hash. Don't duplicate submodule content into tracked folders — if a file is byte-identical, reference it instead. Updating a gitlink (`git submodule update --remote`) is a shared-state action — get approval first.
- `binaries/` — immutable dumps of **our own acquisitions** only, with `manifest.csv` (recursive SHA-256 + provenance). Upstream ROMs/captures are referenced via `submodules/Mazda_RX8_PCM_ReverseEngineering/{Stock_ROMs,Data_binaries}/`, never duplicated.
- `reverse-engineered/` — `disassembly/<rom-id>/` (addressed asm), `decompiled/<rom-id>/` (C export, per-function files, indexes, `named/` views), `reimplementation/` (compilable C11 + host tests). Live Ghidra `.gpr/.rep` project DBs are never committed; `.gar` archives stay in the submodule.
- `docs/subsystem-logic/` — subsystem documentation: one root `*_report.md` per subsystem, plus the folder `README.md` and the subsystem report template. Logic shared between ROM bins is **assumed shared until proven otherwise**, so reports are written against the reference ROM (`60E15120_N3J1E`), state that assumption, and reference any per-ROM differences by linking the more specific documents in `docs/investigations/<rom-id>/`.
- `docs/investigations/<rom-id>/` — per-ROM (calibration) evidence: ROM-specific `*_report.md` (differences vs the shared logic, calibration-specific findings) at the folder root, with per-subsystem evidence in `reviews/`; the labeling investigations (alias/cross-ROM/defs passes: `cross_ecu/`, `source_review/`, `math_units/`, `lookup_family/`, `readability/`, `comment_merge/`, `defs-merge/`, `rx8defs-analysis/`, labeling reports + `reviews/`) live under `labeling/`; `backups/` holds pre-change zips (LFS). `docs/investigations/README.md` is the index and `docs/investigations/TEMPLATE.md` the generic investigation template.
- `docs/architecture/` — memory maps, `hardware/` (pinout + wiring), `design/` (firmware design doc), emulator docs incl. **[`emulator-re-guide.md`](docs/architecture/emulator-re-guide.md) — how to test firmware in the simulator with the real-car datalogs; read it before any emulator-based validation work**.
- `docs/references/` — reference PDFs with trust notes and upstream repo links.
- [`docs/learnings.md`](docs/learnings.md) — session know-how (SH-2E encodings, pipeline pitfalls, patcher patterns).
- `data/definitions/` — RomRaider/ECUFlash XML ECU definitions (provenance in its README).
- `data/labels/<rom-id>/` — label/alias TSVs + JSON, `validation.json` records, provenance (`input.json`).
- `data/maps/<rom-id>/` — extracted calibration: tables (`extract_maps.py`) **and** literal-pool scalars (`extract_scalars.py`); cross-ROM reports `cross_rom_diff.json` / `cross_rom_scalars.json`. See [`data/maps/README.md`](data/maps/README.md).
- `utilities/scripts/` — `emu/` (SH-2E emulator, one JSON profile per ROM/market/model in `emu/profiles/`), `rx8-pcm-pipeline/` (Ghidra pipeline; paths resolve via its `paths.py`; project DBs go to `${GHIDRA_WORK:-input/ghidra-work}`, not committed), `patchers/` (ROM patchers — write NEW output files only), `defs-merge/`, `extract_maps.py` + `diff_maps.py` + `extract_scalars.py`, `hash_binaries.py`.
- `utilities/tools/ghidra/` — headless Java scripts (`scripts/`) and the SH-2E processor config (`processor/`).
- `sandbox/` — Docker toolchain sandbox (`Dockerfile` + `compose.yaml`; the repo is bind-mounted, never baked in) for the pytest suite, emulator, validators and host tests, with an optional Ghidra 12.1.3 layer staged by `fetch-ghidra.sh`. See [`sandbox/README.md`](sandbox/README.md).
- `tests/` — repo-level pytest harnesses; host tests for reimplemented code live next to the code in `reverse-engineered/reimplementation/`.
- `sandbox/agent/` — least-privilege container boundary for running an agent against this repo: the working tree bind-mounted at `/work/repo` (the only host path it sees, and writable), no host Docker socket or home directory, no capabilities, default-deny egress proxy; an opt-in read-only SSH key mount (`SSH_KEYS_PATH` in `sandbox/agent/.env`) enables git over SSH. See [`sandbox/agent/README.md`](sandbox/agent/README.md) for the threat model and its limits.

If an artifact doesn't fit, propose a new folder in the commit message rather than
dumping it at the root.

## Hard rules

1. **Provenance first.** Any file added under `binaries/` gets a row in
   `binaries/manifest.csv` — regenerate with `python utilities/scripts/hash_binaries.py`,
   verify with `--check`.
2. **Binaries are immutable.** Never patch, re-save, or "fix" bytes in a `.bin` in
   `binaries/`. Patchers must write *new* output files and assert the input hash is
   unchanged. If a change seems to require touching a binary, stop and report.
3. **Never commit secrets or personal data** (VINs etc.); redact derived files and
   note the redaction.
4. **`input/` stays uncommitted** (`.gitignore` covers `input/*` except its README).
4b. **`submodules/` is read-only context.** See the repo map. Local modifications of
    upstream files are fine to keep, with provenance notes (promotion rules in
    [`input/README.md`](input/README.md) still apply).
5. **Address traceability.** Tie every symbol to its original address
   (`0x08001234`) in code, docs, and commit messages.
6. **Evidence discipline (label ladder).** `FUN_xxxxxxxx` = unnamed, address only;
   `ref_` = inherited from a reference ROM project (a hypothesis, maybe misspelled —
   don't "fix" without new evidence); `CAL_` = from XML annotations, not
   independently verified; `tbl_` = lookup descriptor pointer, not cell storage;
   `inferred_` = RAM meaning derived from a table axis; `candidate_` = unproven.
   Never upgrade a label because it's plausible. Distinguish firmware dataflow from
   physical pin routing; package-pin ↔ connector-terminal is board routing unless
   traced.
6b. **Concise editor-def descriptions.** A table `<description>` in
   `data/definitions/` is a short, user-facing what-the-table-does sentence — only
   when we accurately know that (candidate labels get a "not fully verified" note).
   No memory addresses, structural-match information, derivation or prior-name
   dumps, dated pass markers, or checksum/bench-validation notes: provenance lives
   in the label map (`data/labels/<rom-id>/defs_table_labels.json`), TSVs and the
   investigation docs.
6c. **Editor-def passes: keep provenance out of the XML, keep passes re-runnable.**
   - Never use `<description>` as a processing tag; detect already-processed entries
     by content/name against the label map (`is_relabeled` in
     `utilities/scripts/defs-merge/relabel.py`).
   - Per-ROM defs are fully regenerated (`extend_defs_all_roms.py`); the merged def is
     spliced in place (`relabel_merged_def.py`), and its pass-log stats JSON is only
     rewritten on a fresh renaming run — re-running a pass to re-normalize
     descriptions is safe.
   - When a pass rewrites a touched table's description, replace the whole
     description on that entry; untouched entries keep theirs (rule 9).
6d. **Generated artifacts are never hand-edited.** A file that a script
    regenerates — `data/labels/<rom-id>/defs_table_labels.json`
    (`utilities/scripts/defs-merge/build_table_labels.py`), the per-ROM defs
    (`extend_defs_all_roms.py`), the merged def (the splice/relabel passes),
    `data/maps/` (`extract_maps.py`, `extract_scalars.py`), `binaries/manifest.csv`
    (`hash_binaries.py`) — is changed by editing the generator and re-running it,
    never by editing the output directly. If a hand-edit is truly unavoidable,
    update the generator in the same commit. Every generator of a tracked artifact
    gets a regeneration test (pattern: `test_generator_idempotent_on_60E15120` in
    `tests/test_defs_relabel.py`) that re-runs it and asserts the committed file is
    unchanged, ignoring only explicitly whitelisted volatile fields (e.g. the
    `evidence` strings `build_table_labels.py` re-fills from the `lookup_aliases`
    JSONs) — so generator/output drift fails the test suite instead of silently
    regressing the artifact on the next re-run.
7. **Binary-level verification is mandatory** before claiming a review pass done:
   re-check labels against the raw ROM/disassembly (literal pools incl. shared pools,
   `mov.w`/`mov.l`/`mov #imm`/base+offset idioms, GPIO reg+mask+helper, descriptor
   bytes), then run the pipeline verifiers (`validate_export.py`,
   `validate_reports.py`, `verify_readability.py`, `verify_math_units.py`,
   `verify_claims.py` from
   `utilities/scripts/rx8-pcm-pipeline/`). Record what was checked in the review
   folder's `README`/`REVIEW_NOTES` + `validation.json`. Never let a label stand on
   decompiled C alone. **Write-time citation rule** (added after the PR #30
   self-review): cite only what you re-read this session — register names from
   `symbols.tsv`, callee roles from the callee *body* (call-site argument shape is
   not evidence), discrepancy IDs by grepping `ROADMAP.md`. Hand-written prose
   claims are machine-checked by `verify_claims.py`: batch call counts vs the
   disassembly, peripheral name↔address pairs vs `symbols.tsv`, literal-pool
   ranges vs `non_instruction_ranges_classified.tsv` + resolved call targets, and
   labels-JSON↔TSV coverage — write such numbers from those artifacts, never
   hand-typed or copy-pasted between files.
8. **Reports follow the human-first subsystem format** (template:
   [`docs/subsystem-logic/TEMPLATE.md`](docs/subsystem-logic/TEMPLATE.md); reports
   still under `docs/investigations/` keep the older 10-section layout —
   [`fueling_control_report.md`](docs/investigations/60E15120_N3J1E/fueling_control_report.md)
   is the reference — until migrated): header with an applicable-ROMs table
   (ROM link, ROM specifics, short one-line description; list only ROMs actually
   investigated for the subsystem — never assert shared logic for an
   uninvestigated ROM, the header text carries the shared-logic assumption),
   ROM SHA-256 +
   static-analysis disclaimer, then top-down
   from human to machine — (1) a plain-language introduction (what the
   subsystem is and does, what the numbers mean), (2) the body: basic operation
   step by step in sub-chapters (`## 2.1`, `## 2.2`, …) where they break down
   subsystems or logic, with a hardware setup diagram (ASCII or mermaid) of the
   relevant peripherals, terminals and signals when the subsystem touches
   hardware (distinguish traced pin routing from firmware-level paths), with a
   structured overview diagram (ASCII or mermaid) near the start of the body
   showing the components and execution order (which tasks/batches run what,
   and in what order), plus flow/breakdown diagrams (ASCII or mermaid) and
   tables where they help, (3) only then the technical pseudocode, (4) last
   the proof section holding the **mandatory memory map (function + RAM
   address tables)**, labeling applied, corrections, files, validation,
   limits and a related-reports list. Reports contain facts only: the single
   changelog prose allowed is
   one changelog table at the very top of the document (date, what changed,
   version) — git history remains the detailed record. The report states what
   the subsystem is and does in purely factual terms — no "findings" wording,
   no Q&A-style phrasing ("already", "you see"), and none of the template's
   explanatory scaffolding lines in the final document. Detailed evidence goes in
   the matching `reviews/<subsystem>/` folder; link upstream/downstream reports in the
   proof section's related-reports list instead of re-deriving their content.
   Validation proves what it lists — never write "verified working" beyond what a
   validation artifact covers. **Cross-reference everywhere**: link every mentioned
   `.md` file, never leave it as a bare code span. **Scope discipline**: neighboring
   items mapped while tracing (other outputs on the same port bank, inputs read by the
   same expander, …) stay out of the report body, memory map and label record — record
   them in §4.6 Limits with their key `0x` addresses, add a ROADMAP item for the
   subsystem they belong to if none exists, and cross-link; corrections to other
   documents go in §4.3 and are folded back into the source document in the same
   change. **Placement**: a subsystem report
   whose logic is shared between ROM bins — assumed shared until proven otherwise —
   goes in [`docs/subsystem-logic/`](docs/subsystem-logic/README.md) (written against
   reference ROM `60E15120_N3J1E`) and links the per-ROM difference documents in
   `docs/investigations/<rom-id>/`; a report inside an investigations ROM folder
   covers only what is specific to that ROM. If a dependency is missing, mark
   the report FURTHER INVESTIGATION NEEDED at the top and add a ROADMAP item.
9. **No drive-by changes.** Match existing style (kebab-case filenames, ISO dates,
   `0x` addresses; upstream binary names excepted). Don't reformat untouched files.
10. **Safety.** Nothing here flashes a vehicle without an explicit bench-validation
    note; flag risky steps in your summary. Delivering a work-unit branch through the
    GitHub connector — create the branch, push its file contents, open the PR (see
    "Branch & PR workflow") — is the standard authorized delivery flow; any other
    push or remote write (to `main`, tags, shared branches, force-push) needs explicit
    approval first.
11. **Deliverables in reader-facing form, not backlog form.** Big labeling/analysis
    blocks are delivered as per-subsystem pieces, and user-facing text never carries
    backlog bookkeeping:
    - Name files, tests and label records after the subsystem they cover
      (`tests/test_o2_sensor_monitor.py`,
      `data/labels/<rom-id>/o2_sensor_monitor_labels.json`), never after a ROADMAP
      item ID — `test_c8_*`, `c8_*`-style names are forbidden. Split monolithic
      test files and label JSONs into one standalone file per subsystem/body: each
      test file must pass alone via `python -m pytest tests/test_<name>.py`, and
      each label record must cover exactly its own body's rows.
    - ROADMAP items are work units, not deliverable boundaries: there is exactly
      **one report and one label record per subsystem**, however many ROADMAP
      items it took. If a later item's logic is executed by an already-covered
      subsystem's code (e.g. the boot handover is run by the SBL block's
      dispatcher/trampoline), fold it into that subsystem's existing report as a
      section and into its label JSON as a key — never open a second report for
      the same subsystem. Pick the subsystem by where the code lives, not by
      which ROADMAP item mentioned it first.
    - Reports, review notes, label evidence strings, test docstrings and PR bodies
      must not reference ROADMAP item IDs, PR numbers, discrepancy IDs or pass
      dates — backlog tags churn and are noise to readers. The same applies to
      process narrative ("this pass", "earlier passes", "re-dumped this session",
      "run after this pass", "no emulator run in this pass", "pass log", …):
      state the fact and the artifact that proves it (e.g. "verified dynamically
      in the emulator — `reviews/dtc_control/dynamic_validation_log.txt`"),
      never which pass ran when or how often. ROADMAP.md itself keeps
      its tags: prune CLOSED items from it (full records stay in that file's git
      history; never reuse an ID) and keep open IDs stable so cross-references
      resolve.
    - Before adding a new item to ROADMAP.md (open-work groups or the
      discrepancy register), search the file for an existing open item covering
      the same or a substantially similar work. If one exists, do **not** add a
      duplicate and do **not** merge, reword or renumber the existing item —
      leave it untouched and mention the overlap in the commit message (or ask
      the user if the existing item looks stale). New items get the next free ID
      in their group only when nothing similar is open.
    - When renaming or splitting anything, update every reference in the same
      change (reports, review notes, ROADMAP links, tests, PR body).
    - A factual error found in review/validation is fixed in *all* artifacts
      (report + label JSON/TSV evidence), not just the report.
    - After renames/splits re-run the pipeline validators, the full pytest suite,
      and a link + non-empty-size check on every touched doc — the validators only
      scan `*_report.md`, so a truncated review file is not caught automatically.

## Branch & PR workflow (how work is delivered)

`main` is review-gated: **never commit directly to `main`**. Every work unit gets
its own branch and is delivered as a pull request for the user to review and merge.

Sessions usually run inside the agent box ([`sandbox/agent/`](sandbox/agent/README.md)),
which holds no git credentials by default — `git push` cannot authenticate there
unless a key is handed in via the opt-in `SSH_KEYS_PATH` mount. When that mount is
present, the key lands in `~/.ssh` at container start and git over SSH works
directly from the box (verified 2026-12-05: `ssh -T git@github.com` authenticated,
`git ls-remote` and a real `git push` over a `git@github.com:` remote succeeded —
with `-c lfs.locksverify=false`, since the LFS locks API on `lfs.github.com` is not
on the egress allowlist),
so such a session may skip the connector and use `git push -u origin <branch>` like
a host session. Without the mount, delivery goes through the **GitHub connector**
(`connector_github_app`), whose API host is
on the box's egress
allowlist:

| step | call | notes |
|---|---|---|
| 1 | `connector_github_app.create_branch` | branch name per the naming rule below, `from_branch: main` |
| 2 | `connector_github_app.push_files` | one call per commit, in order; each call carries its own message |
| 3 | `connector_github_app.create_pull_request` | head = the work-unit branch, base = `main` |

- **Branch naming:** `<type>/<kebab-case-slug>` with types `feat/` (code/tooling),
  `research/` (investigation, labeling, reports), `docs/` (documentation only),
  `fix/` (bugfix). Always branch from the current `main`; one branch per work unit —
  don't bundle unrelated units.
- **Commits:** one logical change per commit, imperative subject ≤72 chars, body
  with why + doc links + key addresses (see "Commit style"). The same message goes
  into the matching `push_files` call, so group one commit's files into one call and
  push the commits in order: three logical changes mean three calls.
- **Work the branch locally as usual.** The mounted repo is an ordinary checkout:
  `git switch -c <branch>` off `main` and commit one logical change at a time. That
  history is where the work gets inspected, reverted and bisected, and it keeps
  `main`'s tree clean for the post-merge re-sync. Those commits cannot leave the box,
  so delivery re-creates the same trees through `push_files`: the local and remote
  branches end up with matching content and different commit ids, which is expected —
  the remote branch is what the PR shows. Delete the local branch after the merge.
- **`push_files` carries text files only** (path + content), so deletions, renames,
  submodule gitlink bumps, Git LFS objects and binary blobs cannot go out that way.
  Leave them out of the API push, state it in the PR body, and ask the user to run
  the host-side `git push` for those.
- **Verify the push before opening the PR:** from the work branch,
  `git fetch origin <branch>` works unauthenticated for this public repo, so
  `git diff --stat FETCH_HEAD` must be empty — the remote branch then holds exactly
  the tree that was committed and checked.
- **PR title & body when the unit is done and verified** (rule 7 + the Verification
  section): title follows the commit-subject style; body: plain-language summary
  first (2–5 sentences a non-specialist can read: what changes, why, and what it
  deliberately does *not* do), then what + why, doc links, key `0x` addresses,
  validation artifacts, and open questions. Describe the change itself — no ROADMAP
  item IDs, PR numbers or pass dates in the body (rule 11; that bookkeeping lives in
  ROADMAP.md and the commit messages).
- **Review & merge:** the user reviews and merges (merge commit or squash — the
  reviewer's choice). Agents never merge, never push to `main`, never force-push.
  After a merge, delete the branch and re-sync: `git checkout main && git pull`
  (fetch needs no credentials, so the box re-syncs itself).
- A session with working git credentials — on the host, or in the agent box with
  the `SSH_KEYS_PATH` key mount — may use `git push -u origin
  <branch>` instead of steps 1–2 and open the PR as before; without credentials,
  the connector path above is what the agent box has.
- Anything not intended for the repo stays on a scratch branch and is never pushed.

## Workflow for a typical task

1. Read [`README.md`](README.md), [`ROADMAP.md`](ROADMAP.md), this file, and
   [`docs/learnings.md`](docs/learnings.md); check
   [`docs/investigations/`](docs/investigations/README.md) for existing work on the
   topic. For simulator-based validation (boot, datalog replay, UDS/OBD, harness
   calls), also read [`docs/architecture/emulator-re-guide.md`](docs/architecture/emulator-re-guide.md).
2. Land raw material in `input/` (never committed); inventory additions in the
   investigation doc.
3. Create/update the investigation doc with goal + plan.
4. Do the analysis; place artifacts per the repo map.
5. Verify at the binary level (rule 7) and add/update tests.
6. Update the investigation doc with findings, evidence (hashes, addresses), and
   open questions.
7. Deliver the unit once it is verified (see "Branch & PR workflow"): create the
   branch, push the changed files as commits through the GitHub connector, open the
   PR.

## Commit style

- Subject: imperative, ≤72 chars. Body: why, plus links to investigation docs and
  key addresses. One logical change per commit. Never rewrite history.
- PRs: title in the same imperative style; body per "Branch & PR workflow", linking
  the ROADMAP item(s) the PR closes.

## Agent tooling

- **Check the OS before using paths.** This repo is worked on Windows: the
  `bash` tool is Git Bash (POSIX syntax, drive letters as `/c/...`), but
  `python` and the repo's own scripts are native Windows processes that only
  understand `C:\...` — a `/c/...` path handed to Python just becomes a bogus
  relative path (`\\c\\...`). When a shell command and a script mix, check what
  you are on first (`uname` in bash, `os.name`/`sys.platform` in Python) and
  prefer repo-relative paths from the repo root (or `Path(__file__).resolve()` /
  `Path.cwd()` inside scripts), which work under both.
- **In-session agents do NOT need MCP for repo access** — you have local repo access.
  The exception is delivery: the GitHub connector is how a branch and its PR reach the
  remote (see "Branch & PR workflow"). For
  simulator-based validation follow
  [`docs/architecture/emulator-re-guide.md`](docs/architecture/emulator-re-guide.md)
  first (working commands, sensor/replay wiring, watch addresses, golden-log loop),
  then drive the tools directly:
  - `python utilities/scripts/hee.py <tool> '<json args>'` (list: `--list`) — one-shot
    calls (`hee_boot`, `hee_state`, `hee_labels`, `hee_disasm_rom`, `hee_diff_roms`,
    `hee_manifest_check`, …); sessions are per-process, so use `debug.py`/`ui.py` for
    multi-step debugging.
  - or import the emulator modules under `utilities/scripts/emu/` and call
    `emu.build()/run()`, `debugger.DebugSession`, `harness.call()` (direct ROM-function
    calls for dynamic validation).
- **MCP plugin** `.vibe/plugins/hee-re/` (skill `hee-reverse-engineering`) exists for
  *external* agents / platforms; it is not required for local work.

## Verification

- `python utilities/scripts/hash_binaries.py --check` after touching `binaries/`.
- Emulator changes (`utilities/scripts/emu/`): `python -m pytest tests/` (incl.
  `test_phase1_dynamic.py`, which executes ROM functions via `harness.py`) plus a
  differential trace run against the Renesas Simulator Debugger (SH7055) via
  `utilities/scripts/emu/compare_traces.py`. When the Renesas tool is absent, run
  the self-check `compare_traces.py <fresh trace> tests/fixtures/boot-60E15120_N3J1E-200k.trace`
  (must report MATCH) and record that external validation is pending in the
  investigation doc.
- Host tests for reimplemented code:
  `cc -std=c11 -Wall -Wextra -Werror -ffp-contract=off reverse-engineered/reimplementation/rx8_math.c reverse-engineered/reimplementation/test_rx8_math.c -lm -o /tmp/t && /tmp/t`
  (same pattern for `rx8_apv.c`/`rx8_knock.c`). Host tests do not validate SH FPU
  rounding.
- `python -m pytest tests/` for repo-level harnesses. The suite includes the
  regeneration tests (rule 6d): every generator of a tracked artifact is re-run
  and the committed output must come back unchanged (modulo whitelisted volatile
  fields).
- Pipeline validators run from the **repo root** (paths resolve via
  `utilities/scripts/rx8-pcm-pipeline/paths.py`): `validate_export.py` (ROM hash +
  instruction bytes + matches), `validate_reports.py` (report sections, ROM hash,
  every address in report memory maps vs index/TSVs/ROM), `verify_claims.py`
  (prose claims: call counts, register name↔address pairs, pool ranges, record↔TSV
  coverage), `verify_readability.py`,
  `verify_math_units.py`. The Ghidra-dependent steps in `rebuild.sh` need `GHIDRA_HOME`
  (Ghidra 12.1.3) and a JDK; project DBs are not committed.
- Any of the above can run in the repo's Docker toolchain instead of the host —
  `cd sandbox && SANDBOX_UID=$(id -u) SANDBOX_GID=$(id -g) docker compose build`,
  then `docker compose run --rm sandbox <command>` — see
  [`sandbox/README.md`](sandbox/README.md) for what is preinstalled and what was
  verified there.
