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
  run_in_background: true
)
```

One dispatch per ticket, or one per batch of small same-shape tickets. Dispatch it with
`run_in_background: true`; the orchestrator has other tickets to claim and reports to read. No `isolation` parameter:
`guard-dispatch.py` refuses `isolation: worktree`. The orchestrator makes the worktree before the
dispatch (`SKILL.md`, Dispatch step 4) and the payload names it.

Name no model. `agents/implementer.md` pins `sonnet`, and difficulty is not a reason to leave
it. The one way up is the row in `escalation.md`. The rubric is in the session brief and the model table is
`MODEL_TABLE` in `skills/setup-skills/hooks/guard-dispatch.py`; this file does not restate
them. Never a cheaper model.

## Payload

```
Implement this ticket.

Ticket:       #<n>  <KEY> · <title>
Repo:         <owner/repo>
Worktree:     <absolute path of the worktree under .worktrees/>
Branch:       <type>/<n>-<slug>, checked out in the worktree, made from origin/<integration>
Integration:  <integration branch>
Spec:         <absolute path to .epf3/spec/<slug>.md in the main checkout>
Skill dir:    <the installed skill link, <project dir>/.claude/skills/implement>
Ledger:       <absolute path to .epf3/implement/<n>.md in the main checkout>
Sidecar:      <absolute path to .epf3/implement/<n>.workers in the main checkout>
Claimed:      yes, by the orchestrator. Do not claim.
```

The worker starts in the main checkout, not in the worktree, because the Agent tool starts a
subagent in its parent's directory: it runs each shell command from the worktree (`cd <worktree>
&& ...`) and gives the file tools absolute paths inside it. The ledger, the sidecar and the visual
folder (the ledger's stem and `.visual`) are what it may write outside the worktree, at these
paths and no others; the file-writing tools
refuse every path outside that worktree, the main checkout's own files and the other worktrees
included. The hook learns the worktree from the first ledger path the payload names, which the
dispatch journal records, so the `Ledger:` line stays above any other ledger path in it.

An `origin=minidiff` ticket has no spec: the `Spec:` line reads `none, the ticket body is the
authority`, and the worker builds from the four design parts in the body.

For a batch, the ticket list and branch are per `batch.md`. A `one-shot` number run adds its
`Try <k>: <the one change>` line (`agents/implementer.md`, Number-run tries). Nothing else goes in the
payload.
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
