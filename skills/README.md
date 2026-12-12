# skills/ — agent skills for working on this repo

Curated [Agent Skills](https://agentskills.io)-format instructions that help an
AI agent work on the Mazda RX-8 (Series 1) PCM/ECU reverse-engineering effort.
Each skill lives in its own folder with a `SKILL.md` (frontmatter + body) and
is adapted — not copied verbatim — from the upstream sources listed below, and
specialized to this repo's layout, tooling, and working rules in
[`AGENTS.md`](../AGENTS.md) (long-form rules live in
[`docs/agent/`](../docs/agent/README.md)).

These complement the repo-local MCP plugin in
[`.vibe/plugins/hee-re/`](../.vibe/plugins/hee-re/), which exposes the
emulator and pipeline to external agents; the skills here are plain Markdown
and load in any Agent Skills client (Claude Code, Codex, Mistral Vibe, …).

## Skills

| Skill | Use when |
|---|---|
| [`hee-repo-tooling/`](hee-repo-tooling/SKILL.md) | Starting any work in this repo: typical task workflow, driving `hee.py`/emulator/debug UI, and the standard verification commands. |
| [`agent-delegation/`](agent-delegation/SKILL.md) | Delegating work to child agents: `.vibe/agents/` profiles + role templates (scout, explorer, reviewer, scribe) for `agents.spawn`, naming/lifecycle, output contracts. |
| [`sh2e-firmware-re/`](sh2e-firmware-re/SKILL.md) | Analyzing SH-2E/SH7055F ROM code: triage, labeling, disassembly/decompilation review, emulator validation, writing subsystem reports. |
| [`rx8-uds-obd-diagnostics/`](rx8-uds-obd-diagnostics/SKILL.md) | Working on the virtual OBD-II/UDS diagnostic port, CAN traffic, datalog replay, or UDS service behavior. |
| [`calibration-map-extraction/`](calibration-map-extraction/SKILL.md) | Extracting calibration tables/scalars, cross-ROM diffing, or maintaining the RomRaider/ECUFlash XML definitions. |
| [`ghidra-re/`](ghidra-re/SKILL.md) | Deep Ghidra analysis of firmware binaries: stripped-binary function discovery, crypto/auth routine hunting, bundled headless scripts. Vendored from OrbitCurve. |
| [`reverse-engineering/`](reverse-engineering/SKILL.md) | General six-phase RE workflow with bundled triage script and a firmware/IoT track (`references/firmware-iot.md`). Vendored from juank115. |

## Provenance and licenses

The skills adapt methodology and rule content from these upstream skills
(full upstream versions live in their own repositories — this folder keeps
only the curated, repo-specific adaptations):

| Upstream source | License | Used for |
|---|---|---|
| [EncidXVII/claude-reverse-engineering-skill](https://github.com/EncidXVII/claude-reverse-engineering-skill) | Apache-2.0 ([text](licenses/APACHE-2.0.txt)) | triage-first RE workflow, evidence/citation discipline, static-first method (`sh2e-firmware-re`) |
| [Washabii14/agent-skills](https://github.com/Washabii14/agent-skills) (`automotive-embedded-skills`) | MIT ([text](licenses/MIT.txt)) | UDS/CAN diagnostics, calibration-toolchain and boot/flashing practices (`rx8-uds-obd-diagnostics`, `calibration-map-extraction`) |
| [DjSpacies/ecu-tuning-skill](https://github.com/DjSpacies/ecu-tuning-skill) | see upstream repo | tune/log review posture: offline proposals as diffs, conservative defaults (`calibration-map-extraction`) |

Two upstream skills are vendored verbatim (with their bundled scripts and
references, so they stay functional):

| Vendored skill | Upstream source | License |
|---|---|---|
| [`ghidra-re/`](ghidra-re/SKILL.md) | [OrbitCurve/firmware-reverse-engineering](https://github.com/OrbitCurve/firmware-reverse-engineering) | Apache-2.0 ([text](licenses/APACHE-2.0.txt)) |
| [`reverse-engineering/`](reverse-engineering/SKILL.md) | [juank115/reverse-engineerskill](https://github.com/juank115/reverse-engineerskill) | MIT ([text](licenses/MIT.txt)) |

License texts are in [`licenses/`](licenses/). Copyright remains with the
upstream authors; modifications to the adapted skills are marked in each
skill's frontmatter.
