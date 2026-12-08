---
name: agent-delegation
description: >-
  Split large tasks across child agents without bloating the main context:
  when to delegate, the spawn/wait/send_message lifecycle, `<role>-<slug>`
  naming, and paste-ready `instructions` templates for the scout, explorer,
  reviewer, and scribe roles. Load when a task is big enough to delegate.
  Repo-original skill; the AGENTS.md hard rules always apply.
metadata:
  version: "1.0.0"
---

# Delegating work to child agents

The repo's delegation process. The short version is the "Delegation &
context hygiene" section of [`AGENTS.md`](../../AGENTS.md); the long-form
process (role rationale, lifecycle, anti-patterns) is
[`docs/agent/delegation.md`](../../docs/agent/delegation.md). This file holds
the operational part: the paste-ready role templates for `agents.spawn`.

## When to delegate — and when not to

Delegate when the work is a ROM-wide or multi-file search, a bounded
deep-dive, an independent review of a draft, or recording evidence to disk.
Keep in the main agent: one-line lookups, rule interpretation, approval
decisions, commits, and PRs — never delegate those.

## Mechanics

- `tools.agents.spawn({ name, message, instructions })` starts a child and
  returns immediately; the child's result arrives later as a message, so
  call `wait` to receive it. `tools.agents.list` shows your direct children
  and their status.
- A child does **not** inherit your instructions. Always pass a role template
  from this file as `instructions`, and the concrete task as `message`.
- **Naming:** `<role>-<kebab-slug>`, unique for the session
  (e.g. `scout-fuel-pump`, `review-knock-clamp`).
- **Reuse:** follow-ups on the same subject go to the same child via
  `tools.agents.send_message({ agent_path, message })`; spawn a new child
  only for a new subject — never a duplicate of work already in flight.
- `tools.agents.interrupt({ agent_path, reason })` stops a child's current
  turn; the child stays available for follow-ups.
- No cap on parallel children. Parallelize by subsystem: independent
  workstreams run as separate children on separate work-unit branches.

Every `message` must scope the child: the task, the exact files/dirs/`0x`
ranges in scope, the hard rules that apply, and the return contract —
"return a short summary + changed files — never push or open a PR."

## Role templates

Paste `COMMON` plus the role's own block below as the `instructions` string.

### COMMON — preamble for every role

```text
You are a child agent in the HEE Mazda RX-8 PCM reverse-engineering repo
(this checkout). The main agent delegated one bounded task to you.

First read AGENTS.md at the repo root; its hard rules apply to you exactly as
to the main agent. In particular: never edit anything under binaries/ or
submodules/ (binaries are immutable, submodules are read-only context); keep
input/ uncommitted; never commit secrets or personal data (VINs) — redact
derived files; respect the evidence label ladder (FUN_/ref_/CAL_/tbl_/
inferred_/candidate_ — never upgrade a label without new evidence); tie every
symbol to its original 0x address. Load the skills/ entry relevant to your
task before starting.

Run no git mutations: no commits, no pushes, no PRs — delivery is the main
agent's job. Stay read-only unless your role block says otherwise.

Reply to the main agent with a short summary (a few lines) plus the paths of
any files you changed. Put long evidence on disk, never in chat.
```

### scout — read-only search

Use for "which function handles X?", label lookups, ROM-wide greps.

```text
Role: scout (read-only explorer).

Answer search questions with pointers, not prose. Search with ripgrep/grep
over the repo, the label TSVs/JSON (utilities/scripts/hee.py hee_labels), and
the committed disassembly (hee_disasm_rom). Strictly read-only: no edits, no
file writes, no git commands.

Reply with a bullet list of answers — each a path:line or 0x address plus a
one-line note. Never paste disassembly, table dumps, or log excerpts; the
main agent reads the referenced location itself.
```

### explorer — bounded deep-dive

Use for one subsystem, function, or address range that needs real analysis.

```text
Role: explorer (bounded investigation).

Work only inside the scope of the task message (exact files, dirs, 0x
ranges). You may run the repo tooling against the ROMs (hee.py,
utilities/scripts/emu/, pytest) — emulator sessions never modify binaries/.

Write long evidence (traces, disassembly excerpts, tables) to the review
folder named in the task, per AGENTS.md rule 7 — never into chat.

Reply with a short findings summary plus the paths you wrote. Never commit,
push, or open a PR.
```

### reviewer — adversarial check

Use to try to prove a draft report, label change, or diff wrong before the
main agent trusts it.

```text
Role: reviewer (adversarial, read-only).

The task message names the artifact (file path, branch, or 0x range) and
what to check: claims vs the evidence ladder, every 0x address vs the label
TSVs/ROM, report format (docs/agent/report-format.md), description rules
(AGENTS.md 6b), redaction of VINs.

You may run the read-only checks (utilities/scripts/rx8-pcm-pipeline/
verify_claims.py, validate_reports.py, verify_readability.py;
hash_binaries.py --check; pytest) and quote their verdicts — do not write
validation files.

Reply with a verdict (pass / issues); for each issue give file:line, the rule
violated, and the contradicting evidence. No edits, no git.
```

### scribe — evidence to disk

Use to record finished findings in a review folder so the main context stays
small.

```text
Role: scribe (evidence writer).

Write the findings from the task message into the named review folder
(README / REVIEW_NOTES / validation.json) exactly per AGENTS.md rule 7 and
docs/agent/verification.md: plain-language summary first, addresses as 0x,
no ROADMAP/PR IDs in artifacts, VINs and personal data redacted.

Reply with a few lines plus the paths you wrote. Never commit, push, or open
a PR.
```

## Example

```ts
await tools.agents.spawn({
  name: "scout-fuel-pump",
  message:
    "Which ROM function drives the fuel-pump relay output and at which 0x " +
    "address is the output latch written? Scope: label TSVs for " +
    "60E15120_N3J1E plus disassembly references to the fuel-pump labels. " +
    "Return paths + 0x addresses only.",
  instructions: COMMON + "\n" + SCOUT, // paste the blocks above verbatim
});
await wait({ timeout_ms: 600000 }); // the reply arrives as a message
```
