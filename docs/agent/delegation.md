# Delegation process (long-form)

Long-form companion to the "Delegation & context hygiene" section in
[`AGENTS.md`](../../AGENTS.md) and to the load-on-demand skill
[`skills/agent-delegation/`](../../skills/agent-delegation/SKILL.md), which
holds the paste-ready `agents.spawn` role templates. Rule numbers refer to
AGENTS.md.

## Why

The main context is the scarce resource in a long reverse-engineering
session. Keep it to decisions, summaries, and links; push everything bulky —
disassembly, traces, grep hits, validator logs — into child agents and onto
disk.

## When to delegate

| Work | Role |
|---|---|
| "Which function handles X?" / ROM-wide grep / label lookup | scout |
| Bounded deep-dive: one subsystem, function, or `0x` range | explorer |
| Independent adversarial review of a draft or diff | reviewer |
| Recording finished evidence into a review folder | scribe |
| Verifier / pytest / pipeline-validator runs | any role; only the verdict + a short excerpt returns to chat |

Never delegate: rule interpretation, approvals, commits, PRs, merges.

## Child lifecycle

1. `tools.agents.spawn({ name, message, instructions })` — returns
   immediately. `instructions` is a role template from the skill (a child
   does not inherit the main agent's instructions); `message` is the scoped
   task.
2. `wait` — the child's result arrives as a message.
3. Follow-ups on the same subject go to the same child via
   `tools.agents.send_message` (it keeps its context). Spawn a new child
   only for a new subject.
4. Stuck turn: `tools.agents.interrupt({ agent_path, reason })`; the child
   remains available.
5. `tools.agents.list` shows direct children and their status.

Naming: `<role>-<kebab-slug>`, unique per session (`scout-fuel-pump`,
`review-knock-clamp`).

## Scoping every child

The `message` must state: the task; the exact files/dirs/`0x` ranges in
scope; the hard rules that apply; the return contract — "short summary +
changed files, never push or open a PR".

## Parallelism

No cap on child count, but parallelize by subsystem: independent workstreams
run as separate children on separate work-unit branches (one branch per work
unit). Two children must never edit the same files.

## Compacting long-running children

When a child's transcript grows, have it write progress into the review
folder's `REVIEW_NOTES`, then restart it fresh with that file as its only
input.

## Evidence flow

Evidence lands on disk (review-folder `README` / `REVIEW_NOTES` +
`validation.json`, rule 7); chat gets a few lines with links. Child replies
must never paste disassembly or logs — paths and `0x` addresses only.

## Anti-patterns

- Spawning a child for a one-line lookup.
- Duplicate children for the same subject (reuse via `send_message`).
- Children committing, pushing, or opening PRs.
- Children upgrading evidence labels because a name is "plausible".
- Reading big files whole "for context" instead of grepping.

## Example

```ts
await tools.agents.spawn({
  name: "scout-fuel-pump",
  message: "Which function drives the fuel-pump relay output? Scope: label "
    + "TSVs for 60E15120_N3J1E. Return paths + 0x addresses only.",
  instructions: "<COMMON + scout template from skills/agent-delegation>",
});
await wait({ timeout_ms: 600000 });
```
