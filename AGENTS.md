# AGENTS.md — working rules for this repo

Instructions for AI agents (and humans) working on the HEE Mazda RX-8 PCM
reverse-engineering effort. Read [`README.md`](README.md) first, plus
[`docs/learnings.md`](docs/learnings.md).

This file loads in full at the start of every session, so it stays short:
routing, hard rules, and workflow only. Long-form detail lives under
[`docs/agent/`](docs/agent/README.md) — load it only when the task needs it.

## Start here (pick your path)

- Any work in this repo → [`skills/hee-repo-tooling/`](skills/hee-repo-tooling/SKILL.md):
  tooling (`hee.py`, emulator, debug UI), the typical task workflow, and the
  standard verification commands.
- ROM/disassembly analysis → [`skills/sh2e-firmware-re/`](skills/sh2e-firmware-re/SKILL.md);
  before any emulator-based validation read
  [`docs/architecture/emulator-re-guide.md`](docs/architecture/emulator-re-guide.md).
- OBD-II/UDS/CAN/datalog replay → [`skills/rx8-uds-obd-diagnostics/`](skills/rx8-uds-obd-diagnostics/SKILL.md).
- Calibration maps / ECU defs → [`skills/calibration-map-extraction/`](skills/calibration-map-extraction/SKILL.md).
- Deep Ghidra work → [`skills/ghidra-re/`](skills/ghidra-re/SKILL.md).
- Repo layout → [`docs/agent/repo-map.md`](docs/agent/repo-map.md). Open work →
  grep [`ROADMAP.md`](ROADMAP.md) for your subsystem; never read it whole.

## Delegation & context hygiene

Keep the main context small: delegate read-heavy work to subagents and keep
only decisions, summaries, and links in the main context.

- **Delegate** ROM-wide greps/searches, verifier and pytest runs, cross-ROM
  diffs, multi-file renames, and drafting of investigation/review notes. The
  main agent keeps rule interpretation, approval decisions, commits, and PRs.
- **Scope every subagent:** the task, the exact files/dirs in scope, the hard
  rules that apply, and "return a short summary + changed files — never push
  or open a PR."
- **Use read-only explore agents for questions** ("which function handles X?"):
  the answer comes back as a file path + `0x` address, never pasted disassembly.
- **Evidence goes to disk, summaries to chat:** long evidence lands in the
  review folder's `README`/`REVIEW_NOTES` + `validation.json` (rule 7); the
  main context gets a few lines with links.
- **Parallelize by subsystem:** independent workstreams run as separate
  subagents on separate work-unit branches (one branch per work unit, see the
  workflow below) so their contexts don't contaminate each other.
- **Compact long subagent runs:** when a subagent's transcript grows, have it
  write progress into the review folder's `REVIEW_NOTES` and restart fresh
  with that file as its only input.
- **Never read big files whole to "get context":** grep `ROADMAP.md` for the
  subsystem, reference `submodules/` by path + pinned commit instead of
  reading, and load `docs/agent/` detail docs on demand.
- **Roles and spawn templates:** the standard child roles (scout, explorer,
  reviewer, scribe) are spawnable profiles in [`.vibe/agents/`](.vibe/agents/)
  (per-role model + thinking), with paste-ready `instructions` fallbacks in
  [`skills/agent-delegation/`](skills/agent-delegation/SKILL.md); the full
  process in [`docs/agent/delegation.md`](docs/agent/delegation.md).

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
4b. **`submodules/` is read-only context** (see the [repo map](docs/agent/repo-map.md)):
    reference files by path + pinned commit hash; never edit or commit inside them;
    updating a gitlink (`git submodule update --remote`) is a shared-state action —
    get approval first.
5. **Address traceability.** Tie every symbol to its original address
   (`0x08001234`) in code, docs, and commit messages.
6. **Evidence discipline (label ladder).** `FUN_xxxxxxxx` = unnamed, address only;
   `ref_` = inherited from a reference ROM project (a hypothesis, maybe misspelled —
   don't "fix" without new evidence); `CAL_` = from XML annotations, not independently
   verified; `tbl_` = lookup descriptor pointer, not cell storage; `inferred_` = RAM
   meaning derived from a table axis; `candidate_` = unproven. Never upgrade a label
   because it's plausible. Distinguish firmware dataflow from physical pin routing;
   package-pin ↔ connector-terminal is board routing unless traced.
6b. **Concise editor-def descriptions.** A table `<description>` in
   `data/definitions/` is a short, user-facing what-the-table-does sentence — only
   when accurately known (candidate labels get a "not fully verified" note). No
   memory addresses, structural-match info, derivation or prior-name dumps, dated
   pass markers, or checksum/bench-validation notes: provenance lives in the label
   map, TSVs, and investigation docs.
6c. **Editor-def passes: keep provenance out of the XML, keep passes re-runnable.**
   Never use `<description>` as a processing tag — detect processed entries by
   content/name against the label map (`is_relabeled` in
   `utilities/scripts/defs-merge/relabel.py`). Per-ROM defs are regenerated
   (`extend_defs_all_roms.py`); the merged def is spliced in place
   (`relabel_merged_def.py`); re-running a pass to re-normalize descriptions is
   safe. When a pass rewrites a touched table's description, replace the whole
   description on that entry; untouched entries keep theirs (rule 9).
6d. **Generated artifacts are never hand-edited.** Change the generator and re-run
   it; if a hand-edit is truly unavoidable, update the generator in the same commit.
   Every generator of a tracked artifact gets a regeneration test (pattern:
   `test_generator_idempotent_on_60E15120` in `tests/test_defs_relabel.py`) that
   re-runs it and asserts the committed file is unchanged, so generator/output
   drift fails the suite instead of silently regressing the artifact.
7. **Binary-level verification is mandatory** before claiming a review pass done,
   and write-time citation rules apply. Full checklist — raw-ROM/disassembly
   re-checks, the pipeline verifiers, `verify_claims.py` machine-checked claims,
   and recording in the review folder's `README`/`REVIEW_NOTES` + `validation.json`:
   [`docs/agent/verification.md`](docs/agent/verification.md).
8. **Reports follow the human-first subsystem format** (template:
   [`docs/subsystem-logic/TEMPLATE.md`](docs/subsystem-logic/TEMPLATE.md)). Full
   format and placement rules — header ROM table with the shared-logic assumption,
   top-down structure, mandatory memory map in the proof section, one changelog
   table only, cross-reference and scope discipline:
   [`docs/agent/report-format.md`](docs/agent/report-format.md).
9. **No drive-by changes.** Match existing style (kebab-case filenames, ISO dates,
   `0x` addresses; upstream binary names excepted). Don't reformat untouched files.
10. **Safety.** Nothing here flashes a vehicle without an explicit bench-validation
    note; flag risky steps in your summary. Delivering a work-unit branch through the
    GitHub connector — create the branch, push its file contents, open the PR (see
    "Branch & PR workflow") — is the standard authorized delivery flow; any other
    push or remote write (to `main`, tags, shared branches, force-push) needs
    explicit approval first.
11. **Deliverables in reader-facing form, not backlog form.** Full rules — one report
    and one label record per subsystem, no ROADMAP/PR IDs in artifacts, no duplicate
    ROADMAP items, rename ripple, fix errors in all artifacts, re-run validators
    after renames: [`docs/agent/deliverables.md`](docs/agent/deliverables.md).

## Branch & PR workflow (how work is delivered)

`main` is review-gated: **never commit directly to `main`**. Every work unit gets
its own branch and is delivered as a pull request for the user to review and merge.

Sessions usually run inside the agent box ([`sandbox/agent/`](sandbox/agent/README.md)),
which holds no git credentials by default. When the opt-in `SSH_KEYS_PATH` key mount is
present, git over SSH works directly from the box, so `git push -u origin <branch>`
replaces the connector steps below. Without credentials, delivery goes through the
**GitHub connector** (`connector_github_app`):

| step | call | notes |
|---|---|---|
| 1 | `connector_github_app.create_branch` | branch name per the naming rule below, `from_branch: main` |
| 2 | `connector_github_app.push_files` | one call per commit, in order; text files only — deletions, renames, gitlink bumps, LFS objects and binary blobs can't go out that way; leave them out, state it in the PR body, ask the user for a host-side `git push` |
| 3 | `connector_github_app.create_pull_request` | head = the work-unit branch, base = `main` |

- **Branch naming:** `<type>/<kebab-case-slug>` with types `feat/` (code/tooling),
  `research/` (investigation, labeling, reports), `docs/` (documentation only),
  `fix/` (bugfix). Always branch from the current `main`; one branch per work unit —
  don't bundle unrelated units.
- **Commits:** one logical change per commit, imperative subject ≤72 chars, body with
  why + doc links + key addresses (see "Commit style"). Work the branch locally as
  usual (`git switch -c <branch>` off `main`); those commits can't leave the box, so
  delivery re-creates the same trees through `push_files` — local and remote branches
  then match in content but not commit ids, which is expected. Delete the local
  branch after the merge.
- **Verify the push before opening the PR:** from the work branch,
  `git fetch origin <branch>` works unauthenticated for this public repo, so
  `git diff --stat FETCH_HEAD` must be empty.
- **PR title & body when the unit is done and verified** (rules 7 + 11): title in
  commit-subject style; body starts with a plain-language summary (2–5 sentences a
  non-specialist can read: what changes, why, and what it deliberately does *not*
  do), then what + why, doc links, key `0x` addresses, validation artifacts, and
  open questions. Describe the change itself — no ROADMAP item IDs, PR numbers, or
  pass dates in the body (rule 11; that bookkeeping lives in ROADMAP.md and the
  commit messages).
- **Review & merge:** the user reviews and merges (merge commit or squash — the
  reviewer's choice). Agents never merge, never push to `main`, never force-push.
  After a merge, delete the branch and re-sync: `git checkout main && git pull`.
  Anything not intended for the repo stays on a scratch branch and is never pushed.

## Commit style

- Subject: imperative, ≤72 chars. Body: why, plus links to investigation docs and
  key addresses. One logical change per commit. Never rewrite history.
- PRs: title in the same imperative style; body per "Branch & PR workflow".

## Agent skills

Reusable agent instructions live in [`skills/`](skills/README.md) — load the
`SKILL.md` for your task type (see "Start here" above). The MCP plugin
`.vibe/plugins/hee-re/` (skill `hee-reverse-engineering`) exposes the emulator and
pipeline to *external* agents/platforms; it is not required for local work — with
local repo access, drive the tools directly as described in the tooling skill.
