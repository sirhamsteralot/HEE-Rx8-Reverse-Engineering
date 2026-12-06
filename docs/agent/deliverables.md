# Rule 11 — deliverables in reader-facing form, not backlog form

Full text moved from [`AGENTS.md`](../../AGENTS.md) (hard rule 11). Load when planning
or delivering a labeling/analysis work unit.

Big labeling/analysis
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
