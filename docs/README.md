# docs/

Documentation, investigations, architecture maps, and references.

| Path | Contents |
|---|---|
| `investigations/` | One folder per ROM ID (e.g. `60E15120_N3J1E/`): subsystem/logic `*_report.md` files at the root with `reviews/` evidence, `backups/`, and the labeling investigations under `labeling/` (`cross_ecu/`, `source_review/`, `math_units/`, `lookup_family/`, `readability/`, `comment_merge/`, `defs-merge/`, `rx8defs-analysis/`). See [`investigations/README.md`](investigations/README.md). |
| `architecture/` | `hardware/` (pinout, `pcm_connections.tsv`, wiring review), `design/` (firmware design doc + graph stats), plus memory maps. |
| `references/` | Reference PDFs with trust notes, upstream repository links. See [`references/README.md`](references/README.md). |
| [`learnings.md`](learnings.md) | Session know-how: SH-2E encoding facts, pipeline pitfalls, patcher patterns. Read before starting analysis. |
| `agent/` | Long-form agent rules moved out of `AGENTS.md` (repo map, rule 7 verification, rule 8 report format, rule 11 deliverables). See [`agent/README.md`](agent/README.md). |

## Rules

- Investigations are organized per ROM (`docs/investigations/<rom-id>/`); within a
  ROM, follow the per-folder READMEs. New ROMs get a new folder.
- Reports under `docs/investigations/` follow the 10-section format of AGENTS.md rule 8 (template:
  [`investigations/60E15120_N3J1E/fueling_control_report.md`](investigations/60E15120_N3J1E/fueling_control_report.md));
  shared-logic subsystem reports in [`subsystem-logic/`](subsystem-logic/README.md) use the human-first
  [`subsystem-logic/TEMPLATE.md`](subsystem-logic/TEMPLATE.md).
- Reference external material by link + access date; commit PDFs only in
  `references/` with a trust note; quote them by table/section in reports.
- Keep [`learnings.md`](learnings.md) updated with artifact-backed lessons.
