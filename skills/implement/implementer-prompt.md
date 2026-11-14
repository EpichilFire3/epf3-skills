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
it. The one way up is the row below. The rubric and the model table are in the session brief and
`skills/setup-skills/hooks/guard-dispatch.py`; this file does not restate them. Never a cheaper
model.

## Escalation

The row, quoted from the model table:

| Row | Role | Named model | Licensed when |
|---|---|---|---|
| implementer escalation | implementer | Opus | the same ticket, in the same stage, got a `blocked` report or a failed fix wave |

Read each `blocked` report for what would unblock the ticket.

- **A decision** (a design choice the ticket and the spec do not make): the design is unsettled.
  The ticket stops, the user is told, and the design is settled upstream by an addendum or a
  superseding spec. Nothing is escalated.
- **Anything else** (a missing fact now supplied, a tool, an access, a failure the worker could
  not get past): dispatch once on the row.

The escalation is a fresh dispatch, never a resume, because a resumed agent cannot change model.
It names `model: opus`, no effort, and carries these two things added to the payload:

```
Model row: implementer escalation
Failed report: <the blocked report, verbatim, with its ledger path>
```

At most once per ticket per stage (implement, ship). When the Opus attempt is also `blocked`,
the ticket stays `blocked` with both reports on it, no third attempt is dispatched, and the user
is told in the stage's report.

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

For a batch, list every ticket under `Ticket:` and one branch. Nothing else goes in the payload.
No summary of the conversation, no other ticket's history, no hint about the approach. An
escalation adds only the two lines above. The
ticket and the spec carry everything the build needs. If the worker needs a fact that is in
neither, the right outcome is a `needs context` report, not a fuller payload.

## What comes back

Under fifteen lines: the status, the commits, one line of evidence, the concerns, the ledger
path. The full report is in the ledger. The orchestrator handles each status per `SKILL.md`'s
Dispatch section.

## If the subagent is not installed

The dispatch fails when `implementer` is not in `.claude/agents/` or `~/.claude/agents/`. Say so
and stop.

Do not fall back to a `general-purpose` dispatch, and do not run three tickets in the main
thread. A general-purpose agent carries none of the build contract, can dispatch agents of its
own, can push to the default branch, and will claim tickets. A main-thread run of several tickets
mixes their diffs and their ledgers and defeats the fresh context per ticket that the profile
depends on.
