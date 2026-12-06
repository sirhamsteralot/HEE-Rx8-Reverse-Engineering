# Rule 8 — human-first subsystem report format and placement

Full text moved from [`AGENTS.md`](../../AGENTS.md) (hard rule 8). Load when writing or
reviewing a subsystem report. Template:
[`docs/subsystem-logic/TEMPLATE.md`](../subsystem-logic/TEMPLATE.md); reports still
under `docs/investigations/` keep the older 10-section layout —
[`fueling_control_report.md`](../investigations/60E15120_N3J1E/fueling_control_report.md)
is the reference — until migrated.

Reports follow the human-first subsystem format: header with an applicable-ROMs table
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
the matching `reviews/<subsystem>/` folder; link upstream/downstream reports in
the proof section's related-reports list instead of re-deriving their content.
Validation proves what it lists — never write "verified working" beyond what a
validation artifact covers. **Cross-reference everywhere**: link every mentioned
`.md` file, never leave it as a bare code span. **Scope discipline**: neighboring
items mapped while tracing (other outputs on the same port bank, inputs read by the
same expander, …) stay out of the report body, memory map and label record
— record
them in §4.6 Limits with their key `0x` addresses, add a ROADMAP item for
the subsystem they belong to if none exists, and cross-link; corrections to other
documents go in §4.3 and are folded back into the source document in the same
change. **Placement**: a subsystem report
whose logic is shared between ROM bins — assumed shared until proven otherwise —
goes in [`docs/subsystem-logic/`](../subsystem-logic/README.md) (written against
reference ROM `60E15120_N3J1E`) and links the per-ROM difference documents in
`docs/investigations/<rom-id>/`; a report inside an investigations ROM folder
covers only what is specific to that ROM. If a dependency is missing, mark
the report FURTHER INVESTIGATION NEEDED at the top and add a ROADMAP item.
