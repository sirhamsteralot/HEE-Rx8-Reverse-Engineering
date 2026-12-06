# Rule 7 — binary-level verification and write-time citation

Full text moved from [`AGENTS.md`](../../AGENTS.md) (hard rule 7). Load when running or
reviewing an analysis/labeling pass.

**Binary-level verification is mandatory** before claiming a review pass done:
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
