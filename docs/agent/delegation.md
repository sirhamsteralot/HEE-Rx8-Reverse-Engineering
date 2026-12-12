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

1. `tools.agents.spawn({ name, message, config_name })` — returns
   immediately. `config_name` is a named subagent profile from
   [`.vibe/agents/`](../../.vibe/agents/) (`scout`, `explorer`, `reviewer`,
   `scribe`): the profile carries the role's `instructions` plus its model
   and thinking level, so spawn with it whenever the profiles are available
   (the subagent list is fixed at session start — restart the session after
   adding or changing a profile). Fallback when they are not: spawn with
   `instructions` instead, pasting a role template from the skill (a child
   does not inherit the main agent's instructions). Either way `message` is
   the scoped task.
2. `wait` — the child's result arrives as a message.
3. Follow-ups on the same subject go to the same child via
   `tools.agents.send_message` (it keeps its context). Spawn a new child
   only for a new subject.
4. Stuck turn: `tools.agents.interrupt({ agent_path, reason })`; the child
   remains available.
5. `tools.agents.list` shows direct children and their status.

Naming: `<role>-<kebab-slug>`, unique per session (`scout-fuel-pump`,
`review-knock-clamp`).

## Subagent profiles and model assignment

Each role also has a spawnable profile in [`.vibe/agents/`](../../.vibe/agents/)
(`agent_type = "subagent"`) that pins its model and thinking level — chosen
from 2026-12 benchmark and list-price data so cheap, high-volume roles (scout,
scribe) run on the cheapest adequate model at low thinking while deep or
adversarial roles (explorer, reviewer) run on the agentic leader at high/max
thinking. The assignment table and rationale live in the skill's "Model and
thinking assignments" section; the role `instructions` are mirrored between
the skill templates and the profiles — keep them in sync.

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
  config_name: "scout", // profile from .vibe/agents/; fallback: instructions: "<COMMON + scout template from skills/agent-delegation>"
});
await wait({ timeout_ms: 600000 });
```
