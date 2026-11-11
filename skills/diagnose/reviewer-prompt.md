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
Package:   <absolute path to .diagnose/<id>.diff>
Ledger:    <absolute path to .diagnose/<id>.md>
Fixing:    <absolute path to the diagnose skill directory>/fixing.md
Mistakes:  <absolute path to docs/MISTAKES.md in the worktree | none>
Profile:   <absolute path to skills/implement/profiles/core.md>, <stack profile | none>
```

Before a `re-review`, copy the first package to `.diagnose/<id>.1.diff` and write the new one in
its place. Then add:

```
Findings:  <the blocking findings from the first review, verbatim, one per line>
Previous:  <absolute path to .diagnose/<id>.1.diff>
```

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
