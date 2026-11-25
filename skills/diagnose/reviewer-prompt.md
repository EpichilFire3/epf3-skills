# Fix review dispatch

The review contract is the Fix axis of `ship-reviewer`, staged at `agents/ship-reviewer.md`. This
file holds only the message the dispatch carries, and when to send it.

## The dispatch

One dispatch, blocking. Send it after step 8's verification passes and step 9's mistakes change
is on disk, so the reviewer sees both.

```
Agent(
  subagent_type: ship-reviewer,
  description:   "Fix review <#n>",
  prompt:        <the payload below, filled in>
)
```

Do not name a model. The agent pins `opus`.

```
Review this fix.

Axis:      Fix
Round:     review | re-review
Ticket:    #<n>  <title>
Repo:      <owner/repo>, worktree at <absolute path>
Target:    <integration branch>; the diff is the worktree against origin/<integration>
Package:   <absolute path to .epf3/diagnose/<id>.diff in the main checkout>
Ledger:    <absolute path to .epf3/diagnose/<id>.md in the main checkout>
Fixing:    <the installed skill link, <project dir>/.claude/skills/diagnose>/fixing.md
Mistakes:  <absolute path to docs/MISTAKES.md in the worktree | none>
Profile:   <the installed skill link, <project dir>/.claude/skills/implement/profiles/core.md>, <stack profile | none>
```

Write the returned agent id into the ledger header beside the debugger's. The re-review resumes it.

Before a `re-review`, copy the first package to `.epf3/diagnose/<id>.1.diff` and write the new one in
its place. Then send it to the reviewer that raised the findings, which has already read the
ledger, `fixing.md` and the first package:

```
SendMessage(to: <reviewer id>, message: <the payload below>)
```

```
Re-review this fix.

Axis:      Fix
Round:     re-review
Package:   <absolute path to .epf3/diagnose/<id>.diff in the main checkout>
Previous:  <absolute path to .epf3/diagnose/<id>.1.diff in the main checkout>
Findings:  <the blocking findings sent to the debugger, verbatim, one per line>
```

Findings dismissed with a ruling are not sent. When the reviewer cannot be resumed, dispatch a
fresh one with the first review's payload (the dispatch, above) with `Round: re-review`, plus the
`Findings` and `Previous` lines.

Nothing else goes in the payload: no summary of the gate, no defence of the plan, no instruction to
go easy. The plan is in the ledger, as a claim to be checked.

## What comes back

A `SHIP REVIEW` block on the Fix axis, with a `Verdict` line. Its routes:
- `CODE`: to the debugger;
- `SPEC`: a divergence;
- `DESIGN`: back to the gate.

A dispatch that errors, times out or returns no `SHIP REVIEW` block did not review. Send it once
more. If that fails too, the review is `not run` and the fix is held, as with an open finding.
Never read a missing block as `approved`.

## If the subagent is not installed

Stop before the commit, with the fix left on disk in the worktree and the report saying so.

Never use a `general-purpose` reviewer, and never review in the main thread. The main thread
approved the plan the fix follows, so a review there is confirmation, not review.
