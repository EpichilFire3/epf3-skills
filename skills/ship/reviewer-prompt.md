# Reviewer dispatch

The review contract is not here. It is the system prompt of the `ship-reviewer` subagent, staged
at `agents/ship-reviewer.md` and linked into a repo's `.claude/agents/` by `setup-skills`. This file is only
the message each dispatch carries, and when to send it.

## The dispatch

Two at once, one per axis, blocking. The merge waits on both, so there is nothing to do while
they run.

```
Agent(
  subagent_type: ship-reviewer,
  description:   "Ship review #<n> <axis>",
  prompt:        <the payload below, filled in>
)
```

Do not name a model. The agent pins `opus`; a cheaper reviewer is the false saving here, because
the review runs once per branch and a missed finding merges.

## Payload

```
Review this branch.

Axis:      Standards | Spec
Round:     review | re-review
Ticket:    #<n>  <KEY> · <title>
Repo:      <owner/repo>, checked out at <absolute path>
Target:    <target branch>; range origin/<target>...HEAD
Package:   <absolute path to .ship/<n>.diff>
Ledger:    <absolute path to .ship/<n>.md>
Profile:   <absolute path to skills/implement/profiles/core.md>, <stack profile or none>
Evidence:  <absolute path to .implement/<n>.md or absent>, <absolute path to .run-tests/<n>.md or absent>, <absolute path to .diagnose/<n>.md or absent>
```

For `re-review`, add:

```
Findings:  <the blocking findings from the first review, verbatim, one per line>
Fix range: <sha before the fix wave>..<sha after>
```

Nothing else. No summary of the conversation, no opinion about the code, no "the implementer
chose this because", no instruction to go easy or to skip a check. A payload that pre-judges a
finding is a review that has already been written.

## What comes back

The `SHIP REVIEW` block from the agent, one per axis. They are reported side by side and never
merged or re-ranked: the worst Standards finding and the worst Spec finding are both the user's
to see.

A dispatch that errors, times out or returns no `SHIP REVIEW` block did not review. Send it once
more. If that fails too, the axis is `not run`, which holds the merge as an open blocking finding
does. Never read a missing block as `approved`.

## If the subagent is not installed

The dispatch fails when `ship-reviewer` is not in `.claude/agents/` or `~/.claude/agents/`. Say so
and stop before the merge.

Do not fall back to a `general-purpose` reviewer, and do not review in the main thread. A
general-purpose agent can edit, so it fixes instead of reporting and the record of what was wrong
is lost. The main thread is the session that ran the checks and often wrote the code; reviewing
there is confirmation, not review.
