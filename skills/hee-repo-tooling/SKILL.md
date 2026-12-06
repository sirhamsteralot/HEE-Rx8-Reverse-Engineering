---
name: hee-repo-tooling
description: >-
  Drive this repo's own tooling and run its standard checks: the typical task
  workflow, `hee.py` one-shot tools, the SH-2E emulator and debug UI, and the
  verification commands (pytest, pipeline validators, trace comparison, host
  tests). Repo-original skill; read AGENTS.md first for the hard rules.
metadata:
  version: "1.0.0"
---

# HEE repo tooling and verification

How to work on this repo with its own tools. The hard rules (label ladder,
evidence discipline, provenance, branch & PR workflow) live in
[`AGENTS.md`](../../AGENTS.md) and always apply; this skill holds the
operational details that used to sit there.

## Workflow for a typical task

1. Read [`README.md`](../../README.md), [`ROADMAP.md`](../../ROADMAP.md),
   [`AGENTS.md`](../../AGENTS.md), and [`docs/learnings.md`](../../docs/learnings.md);
   check [`docs/investigations/`](../../docs/investigations/README.md) for
   existing work on the topic. For simulator-based validation (boot, datalog
   replay, UDS/OBD, harness calls), also read
   [`docs/architecture/emulator-re-guide.md`](../../docs/architecture/emulator-re-guide.md).
2. Land raw material in `input/` (never committed); inventory additions in the
   investigation doc.
3. Create/update the investigation doc with goal + plan.
4. Do the analysis; place artifacts per the repo map in
   [`docs/agent/repo-map.md`](../../docs/agent/repo-map.md).
5. Verify at the binary level and add/update tests (see Verification below).
6. Update the investigation doc with findings, evidence (hashes, addresses),
   and open questions.
7. Deliver via the branch & PR workflow in [`AGENTS.md`](../../AGENTS.md).

## Driving the tools

- **Check the OS before using paths.** This repo is worked on Windows: the
  `bash` tool is Git Bash (POSIX syntax, drive letters as `/c/...`), but
  `python` and the repo's own scripts are native Windows processes that only
  understand `C:\...` — a `/c/...` path handed to Python just becomes a bogus
  relative path (`\\c\\...`). When a shell command and a script mix, check
  what you are on first (`uname` in bash, `os.name`/`sys.platform` in Python)
  and prefer repo-relative paths from the repo root (or
  `Path(__file__).resolve()` / `Path.cwd()` inside scripts), which work under
  both.
- **In-session agents do NOT need MCP for repo access** — local repo access is
  enough. The exception is delivery (branch + PR), per
  [`AGENTS.md`](../../AGENTS.md). For simulator-based validation follow
  [`docs/architecture/emulator-re-guide.md`](../../docs/architecture/emulator-re-guide.md)
  first (working commands, sensor/replay wiring, watch addresses, golden-log
  loop), then drive the tools directly:
  - `python utilities/scripts/hee.py <tool> '<json args>'` (list: `--list`) —
    one-shot calls (`hee_boot`, `hee_state`, `hee_labels`, `hee_disasm_rom`,
    `hee_diff_roms`, `hee_manifest_check`, …); sessions are per-process, so
    use `debug.py`/`ui.py` for multi-step debugging.
  - or import the emulator modules under `utilities/scripts/emu/` and call
    `emu.build()/run()`, `debugger.DebugSession`, `harness.call()` (direct
    ROM-function calls for dynamic validation).
- **MCP plugin** `.vibe/plugins/hee-re/` (skill `hee-reverse-engineering`)
  exists for *external* agents / platforms; it is not required for local work.

## Verification

- `python utilities/scripts/hash_binaries.py --check` after touching
  `binaries/`.
- Emulator changes (`utilities/scripts/emu/`): `python -m pytest tests/`
  (incl. `test_phase1_dynamic.py`, which executes ROM functions via
  `harness.py`) plus a differential trace run against the Renesas Simulator
  Debugger (SH7055) via `utilities/scripts/emu/compare_traces.py`. When the
  Renesas tool is absent, run the self-check `compare_traces.py <fresh trace>
  tests/fixtures/boot-60E15120_N3J1E-200k.trace` (must report MATCH) and
  record that external validation is pending in the investigation doc.
- Host tests for reimplemented code:
  `cc -std=c11 -Wall -Wextra -Werror -ffp-contract=off reverse-engineered/reimplementation/rx8_math.c reverse-engineered/reimplementation/test_rx8_math.c -lm -o /tmp/t && /tmp/t`
  (same pattern for `rx8_apv.c`/`rx8_knock.c`). Host tests do not validate SH
  FPU rounding.
- `python -m pytest tests/` for repo-level harnesses. The suite includes the
  regeneration tests: every generator of a tracked artifact is re-run and the
  committed output must come back unchanged (modulo whitelisted volatile
  fields).
- Pipeline validators run from the **repo root** (paths resolve via
  `utilities/scripts/rx8-pcm-pipeline/paths.py`): `validate_export.py` (ROM
  hash + instruction bytes + matches), `validate_reports.py` (report
  sections, ROM hash, every address in report memory maps vs index/TSVs/ROM),
  `verify_claims.py` (prose claims: call counts, register name↔address pairs,
  pool ranges, record↔TSV coverage), `verify_readability.py`,
  `verify_math_units.py`. The Ghidra-dependent steps in `rebuild.sh` need
  `GHIDRA_HOME` (Ghidra 12.1.3) and a JDK; project DBs are not committed.
- Any of the above can run in the repo's Docker toolchain instead of the host
  — `cd sandbox && SANDBOX_UID=$(id -u) SANDBOX_GID=$(id -g) docker compose
  build`, then `docker compose run --rm sandbox <command>` — see
  [`sandbox/README.md`](../../sandbox/README.md) for what is preinstalled and
  what was verified there.
