# Repo map (put things where they belong)

Moved from [`AGENTS.md`](../../AGENTS.md) — load when you need to place or find an artifact.

- `input/` — raw, uncommitted intake (ROM dumps, cloned repos, saved pages, tool installs). Never `git add` its contents; promote verified artifacts out of it.
- `submodules/` — upstream repos (`RX8Defs`, `Rx8Man`, `Mazda_RX8_PCM_ReverseEngineering`), **read-only context**. Never work, edit, or commit inside them; reference files by path + pinned commit hash. Don't duplicate submodule content into tracked folders — if a file is byte-identical, reference it instead. Updating a gitlink (`git submodule update --remote`) is a shared-state action — get approval first.
- `binaries/` — immutable dumps of **our own acquisitions** only, with `manifest.csv` (recursive SHA-256 + provenance). Upstream ROMs/captures are referenced via `submodules/Mazda_RX8_PCM_ReverseEngineering/{Stock_ROMs,Data_binaries}/`, never duplicated.
- `reverse-engineered/` — `disassembly/<rom-id>/` (addressed asm), `decompiled/<rom-id>/` (C export, per-function files, indexes, `named/` views), `reimplementation/` (compilable C11 + host tests). Live Ghidra `.gpr/.rep` project DBs are never committed; `.gar` archives stay in the submodule.
- `docs/subsystem-logic/` — subsystem documentation: one root `*_report.md` per subsystem, plus the folder `README.md` and the subsystem report template. Logic shared between ROM bins is **assumed shared until proven otherwise**, so reports are written against the reference ROM (`60E15120_N3J1E`), state that assumption, and reference any per-ROM differences by linking the more specific documents in `docs/investigations/<rom-id>/`.
- `docs/investigations/<rom-id>/` — per-ROM (calibration) evidence: ROM-specific `*_report.md` (differences vs the shared logic, calibration-specific findings) at the folder root, with per-subsystem evidence in `reviews/`; the labeling investigations (alias/cross-ROM/defs passes: `cross_ecu/`, `source_review/`, `math_units/`, `lookup_family/`, `readability/`, `comment_merge/`, `defs-merge/`, `rx8defs-analysis/`, labeling reports + `reviews/`) live under `labeling/`; `backups/` holds pre-change zips (LFS). `docs/investigations/README.md` is the index and `docs/investigations/TEMPLATE.md` the generic investigation template.
- `docs/architecture/` — memory maps, `hardware/` (pinout + wiring), `design/` (firmware design doc), emulator docs incl. **[`emulator-re-guide.md`](../architecture/emulator-re-guide.md)** — how to test firmware in the simulator with the real-car datalogs; read it before any emulator-based validation work**.
- `docs/references/` — reference PDFs with trust notes and upstream repo links.
- [`docs/learnings.md`](../learnings.md) — session know-how (SH-2E encodings, pipeline pitfalls, patcher patterns).
- `docs/agent/` — long-form agent rules moved out of AGENTS.md (this folder).
- `data/definitions/` — RomRaider/ECUFlash XML ECU definitions (provenance in its README).
- `data/labels/<rom-id>/` — label/alias TSVs + JSON, `validation.json` records, provenance (`input.json`).
- `data/maps/<rom-id>/` — extracted calibration: tables (`extract_maps.py`) **and** literal-pool scalars (`extract_scalars.py`); cross-ROM reports `cross_rom_diff.json` / `cross_rom_scalars.json`. See [`data/maps/README.md`](../../data/maps/README.md).
- `utilities/scripts/` — `emu/` (SH-2E emulator, one JSON profile per ROM/market/model in `emu/profiles/`), `rx8-pcm-pipeline/` (Ghidra pipeline; paths resolve via its `paths.py`; project DBs go to `${GHIDRA_WORK:-input/ghidra-work}`, not committed), `patchers/` (ROM patchers — write NEW output files only), `defs-merge/`, `extract_maps.py` + `diff_maps.py` + `extract_scalars.py`, `hash_binaries.py`.
- `utilities/tools/ghidra/` — headless Java scripts (`scripts/`) and the SH-2E processor config (`processor/`).
- `sandbox/` — Docker toolchain sandbox (`Dockerfile` + `compose.yaml`; the repo is bind-mounted, never baked in) for the pytest suite, emulator, validators and host tests, with an optional Ghidra 12.1.3 layer staged by `fetch-ghidra.sh`. See [`sandbox/README.md`](../../sandbox/README.md).
- `tests/` — repo-level pytest harnesses; host tests for reimplemented code live next to the code in `reverse-engineered/reimplementation/`.
- `sandbox/agent/` — least-privilege container boundary for running an agent against this repo: the working tree bind-mounted at `/work/repo` (the only host path it sees, and writable), no host Docker socket or home directory, no capabilities, default-deny egress proxy; an opt-in read-only SSH key mount (`SSH_KEYS_PATH` in `sandbox/agent/.env`) enables git over SSH. See [`sandbox/agent/README.md`](../../sandbox/agent/README.md) for the threat model and its limits.

If an artifact doesn't fit, propose a new folder in the commit message rather than
dumping it at the root.
