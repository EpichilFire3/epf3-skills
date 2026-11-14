# Implementer dispatch

The build contract is not here. It is the system prompt of the `implementer` subagent, staged at
`agents/implementer.md` and linked into a repo's `.claude/agents/` by `setup-skills`. This file is only the
message that dispatch carries, and when to send it.

## The dispatch

```
Agent(
  subagent_type:     implementer,
  description:       "Implement #<n> <KEY>",
  prompt:            <the payload below, filled in>,
  isolation:         worktree,
  run_in_background: true
)
```

One dispatch per ticket, or one per batch of small same-shape tickets. Background, always; the
orchestrator has other tickets to claim and reports to read.

Name no model. `agents/implementer.md` pins `sonnet`, and difficulty is not a reason to leave
it. The one way up is the row in `escalation.md`. The rubric is in the session brief and the model table is
`MODEL_TABLE` in `skills/setup-skills/hooks/guard-dispatch.py`; this file does not restate
them. Never a cheaper model.

## Escalation

The one way up is the implementer escalation row, in `escalation.md`, read when a `blocked`
report is handled.

## Payload

```
Implement this ticket.

Ticket:       #<n>  <KEY> · <title>
Repo:         <owner/repo>, checked out at <absolute path of the worktree>
Branch:       <type>/<n>-<slug>, to be created from origin/<integration>
Integration:  <integration branch>
Spec:         <absolute path to .spec/<slug>.md>
Skill dir:    <absolute path to skills/implement>
Ledger:       <absolute path to .implement/<n>.md>
Claimed:      yes, by the orchestrator. Do not claim.
```

An `origin=minidiff` ticket has no spec: the `Spec:` line reads `none, the ticket body is the
authority`, and the worker builds from the four design parts in the body.

For a batch, the ticket list and branch are per `batch.md`. Nothing else goes in the payload.
No summary of the conversation, no other ticket's history, no hint about the approach. The
ticket and the spec carry everything the build needs. If the worker needs a fact that is in
neither, the right outcome is a `needs context` report, not a fuller payload.

## What comes back

Under fifteen lines: the status, the commits, one line of evidence, the concerns, the ledger
path. The full report is in the ledger. The orchestrator handles each status per `SKILL.md`'s
Dispatch section.

## If the subagent is not installed

The dispatch fails when `implementer` is not in `.claude/agents/` or `~/.claude/agents/`. Say so
and stop.

Do not fall back to a `general-purpose` dispatch, and do not run any ticket in the main
thread. A general-purpose agent carries none of the build contract, can dispatch agents of its
own, can push to the default branch, and will claim tickets. A main-thread run mixes their diffs and their ledgers and defeats the fresh context per ticket that the profile
depends on.
