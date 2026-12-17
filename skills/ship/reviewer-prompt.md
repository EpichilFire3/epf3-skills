# Reviewer dispatch

The review contract is not here. It is the system prompt of the `ship-reviewer` subagent, staged
at `agents/ship-reviewer.md` and linked into a repo's `.claude/agents/` by `setup-skills`. This file is only
the message each dispatch carries, and when to send it.

## The dispatch

Two at once, one per axis, blocking. The merge waits on both, so there is nothing to do while
they run. On a visual change whose audit ran, a third goes with them: the visual reviewer
(Visual reviewer, below).

```
Agent(
  subagent_type: ship-reviewer,
  description:   "Ship review #<n> <axis>",
  prompt:        <the payload below, filled in>
)
```

The first review names no model. The agent pins `opus`; a cheaper reviewer is the false saving
here, because the review runs once per branch and a missed finding merges. Only the scoped
re-review steps down, by the row below.

The row, quoted from the model table:

| Row | Role | Named model | Licensed when |
|---|---|---|---|
| review step-down | ship-reviewer | Sonnet | a scoped re-review over a fix diff |

## Payload

```
Review this branch.

Axis:      Standards | Spec
Round:     review | re-review
Ticket:    #<n>  <KEY> · <title>
Repo:      <owner/repo>, checked out at <absolute path>
Target:    <target branch>; range origin/<target>...HEAD
Package:   <absolute path to .epf3/ship/<n>.diff in the main checkout>
Ledger:    <absolute path to .epf3/ship/<n>.md in the main checkout>
Profile:   <the installed skill link, <project dir>/.claude/skills/implement/profiles/core.md>, <stack profile or none>
Evidence:  <absolute path to .epf3/implement/<n>.md or absent>, <absolute path to .epf3/run-tests/<n>.md or absent>, <absolute path to .epf3/diagnose/<n>.md or absent>, all in the main checkout
```

Write the head the review saw and the branch's patch-id into the ledger, as `SKILL.md` step 6
gives them. A later run diffs from that head.

## Re-review

Commit the fix wave first. Run the unslop command (`../implement/unslop-code.md`, One command over
the range) with `R='<reviewed sha>..HEAD'`, which writes `.epf3/ship/<n>.sensors`. Then write the fix
diff, the only part of the branch that is new to the reviewer, with those hits at its end under
`Unslop sensor hits`, unmarked as in the package (after a target move, the variant below):

```bash
SHIP="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.epf3/ship"   # the main checkout's, from any worktree
{ git diff <reviewed sha> HEAD; echo; echo '## Unslop sensor hits'; cat "$SHIP/<n>.sensors"; } > "$SHIP/<n>.fix.diff"
```

Dispatch one fresh `ship-reviewer` per axis that had blocking findings (the target-moved
variant below sends both axes), on Sonnet by the review step-down row. It is never a resume of
the first reviewer, because a resumed agent cannot change model.

```
Agent(
  subagent_type: ship-reviewer,
  model:         sonnet,
  description:   "Ship re-review #<n> <axis>",
  prompt:        <the first review's payload, with Round: re-review, and the lines below>
)
```

```
Model row:    review step-down
First review: <that axis's SHIP REVIEW block from the first review, verbatim>
Rulings:      <the rulings on that axis's findings, verbatim, one per line | none>
Fix diff:     <absolute path to .epf3/ship/<n>.fix.diff in the main checkout>
Fix range:    <reviewed sha>..<head sha>
Findings:     <the blocking findings sent to the fix wave, verbatim, one per line | none>
```

**The target-moved variant** (`moved-target.md`, When the target moved, ticket diff `Different`)
differs in three things: the fix diff, the `Fix range:` line and the axes sent. The fix diff is
the difference between the two ticket diffs, never a range that carries the target's merge, with
each package's sensor section left out of the difference and the new package's hits (step 6 runs
the unslop command over the synced range before writing it) at the end under the same heading:

```bash
SHIP="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.epf3/ship"
{ diff -u <(sed '/^## Unslop sensor hits$/,$d' "$SHIP/<n>.prev.diff") <(sed '/^## Unslop sensor hits$/,$d' "$SHIP/<n>.diff")
  echo; echo '## Unslop sensor hits'; cat "$SHIP/<n>.sensors"; } > "$SHIP/<n>.fix.diff"
```

`Fix range:` reads `ticket diff only: .epf3/ship/<n>.prev.diff -> .epf3/ship/<n>.diff (the target's merged
changes are not in it)`, and both axes that had a review standing are dispatched, whether or not
they had blocking findings, because the target's changes can alter how the ticket reads. The
rest is the dispatch above: it is a scoped re-review over a fix diff, so it runs on Sonnet by the
review step-down row, with the `Model row:` line, in a later run too.

This is the handover: it stands in for the first reviewer's context, which a fresh agent does not
have. The package goes by its path in the payload above, for context only, and is never pasted
into it. After a fix wave, only an axis that had blocking findings is dispatched; an axis that
approved is not dispatched again. The target-moved variant above is the exception.

The agent reads the fix diff first and the package only for context, so the re-review is scoped:
it checks that each named finding is addressed, which is information gathering, not a second
review. It did not write the fix, so it is still not reviewing its own work. Findings dismissed
with a ruling are not sent: the ruling is in the ledger, and a reviewer asked about a finding
nobody fixed could only answer `not addressed`.

After the re-review, record in the ledger, per axis, `Re-review: fresh (<axis>)` or
`Re-review: not needed (<axis>)` (it approved and was not dispatched), then the new `Reviewed:`
and `Reviewed patch-id:` lines for the branch, as `SKILL.md` step 6 writes them. The next
re-check, the next re-review and the next run all start from that one head and patch-id.

**A later run** with the target unmoved (`resume.md`) is a review of new code, so it names
no model and runs on the pin, not the step-down row, which is for a scoped re-review over a fix
diff with named findings.
It sends the same re-review payload without the `Model row:` line, with the latest review block
of that axis as `First review:`, the rulings still standing as `Rulings:`, the fix range
`<reviewed sha>..HEAD` and, as `Findings`, the blocking findings still open, or `none`. A finding
parked by the breaker stays open until the user resolves it. Resolved by a code change, it is
sent, and the reviewer judges it against the fix range. Resolved by a decision (the divergence
settled in the code's favour, the finding accepted), it gets a ruling in the ledger naming the
user's resolution and is not sent. One the user has not resolved keeps the branch `held`. The
user's own review comments are not sent; they are the user's to check.

Nothing else goes in either payload. No summary of the conversation, no opinion about the code,
no "the implementer chose this because", no instruction to go easy or to skip a check. A payload
that pre-judges a finding is a review that has already been written.

## Visual reviewer

Dispatched with the first review's two axes, once per ship run and never again within it: a
re-review, a second review fix wave and the target-moved variant send only `ship-reviewer` axes.
It is another agent, `visual-reviewer`, and it names no model: it pins `opus`, and
no model-table row applies to it.

```
Agent(
  subagent_type: visual-reviewer,
  description:   "Ship visual review #<n>",
  prompt:        <the payload above, with the changes below>
)
```

The payload is the one above with `Axis:` `Visual`, `Round:` `review`, `Profile:` the installed
link to the visual profile (`<project dir>/.claude/skills/implement/profiles/frontend-visual.md`) in place of
the core and stack profiles, and two lines added:

```
Audit:       <absolute path to the audit's report in .epf3/ship/<n>.visual/, in the main checkout>
Design doc:  <absolute path to the repo's design doc, docs/DESIGN.md, in the ticket's worktree | none>
```

The `Design doc:` line is always sent and reads `none` when the worktree has no `docs/DESIGN.md`;
the reviewer then judges against the visual profile alone and says so in its block.

What comes back is a `VISUAL REVIEW #<n>` block. It goes to the ledger verbatim, and its findings
go to the report as advisory: they start no review fix wave and get no re-review (`visual.md`). An
error, a timeout or no block is sent once more as a fresh dispatch; failing again, the review is
`not run`, which holds nothing. A block whose Status is `blocked` is an answer, not a failed
dispatch: it is not sent again, the Visual review reads `not run: <the reason>`, and nothing is held.

## What comes back

The `SHIP REVIEW` block from the agent, one per axis. They are reported side by side and never
merged or re-ranked: the worst Standards finding and the worst Spec finding are both the user's
to see.

A dispatch or a re-review that errors, times out or returns no `SHIP REVIEW` block did not
review. Send it once more, as a fresh dispatch. If that fails too, the axis is `not run`, which
holds the merge as an open blocking finding does. Never read a missing block as `approved`.

## If the subagent is not installed

The dispatch fails when `ship-reviewer` is not in `.claude/agents/` or `~/.claude/agents/`. Say so
and stop before the merge. A missing `visual-reviewer` stops nothing: the review is `not run`, and
the report names the gap.

Do not fall back to a `general-purpose` reviewer, and do not review in the main thread. A
general-purpose agent can edit, so it fixes instead of reporting and the record of what was wrong
is lost. The main thread is the session that ran the checks and often wrote the code; reviewing
there is confirmation, not review.
