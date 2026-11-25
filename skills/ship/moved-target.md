# Ship, a moved target

Read from `SKILL.md` (step 6, step 12), `checks.md`, `reviewer-prompt.md`, `deploy-stop.md` and
`resume.md` when the target moved since the review, and not before: a
re-sync before the merge, a later run that finds the target ahead, or a refused push. A run whose
target has not moved never reads it.

**When the target moved** since the review (a later run, a re-sync before the merge, or a
refused push in step 12), this governs, a later run included. The sync merges the target in,
and the ticket's own diff decides what is reviewed again, never the target's changes:

```bash
git diff -U0 origin/<target>...HEAD | git patch-id --stable | cut -d' ' -f1   # against Reviewed patch-id
```

Zero lines of context (`-U0`), so a target edit beside a ticket hunk hashes the same; only the
ticket's own added and removed lines count. A recorded patch-id taken with context reads
`Different` once: one scoped re-review, which records a zero-context patch-id.

- **A review that was `blocked` or `not run`** on either axis is a full first review of that
  axis, whatever the patch-id says; an `Identical` result never carries a `not run` axis across.
- **Identical:** no re-review; the earlier review stands. The step 8 re-check runs over the
  files changed between the reviewed head and HEAD, with the runs of a sync added (`checks.md`,
  Sync with the target): the radius run of the incoming diff and the wide run, because the target's
  new code can still interact with the ticket and the suite is what catches that.
- **Different:** keep the old package as `.epf3/ship/<n>.prev.diff`, write the new package after
  the unslop command has run over the synced range (step 5 did, in a later run; the
  refused-push retry runs it here), and send the target-moved re-review per
  `reviewer-prompt.md`, Re-review, which owns the fix diff (the difference between the two
  ticket diffs), the fix range and which axes go. It is a full first
  review instead when the change to the ticket's own diff is over half the branch: the count
  `diff "$SHIP/<n>.prev.diff" "$SHIP/<n>.diff" | grep -c '^[<>]'` (`SHIP` as in `SKILL.md`, Ledger) over half the added plus deleted
  lines of `git diff --shortstat origin/<target>...HEAD`, the ticket's own diff after the sync,
  never a range that carries the target's merge. The re-review is not itself a fix wave. Its
  blocking findings go to the run's next review fix wave when one of the two is left, and to
  the breaker (step 9) when both are spent.

Either way the ledger records the new `Reviewed:` head and `Reviewed patch-id:`, and steps 7 to
11 follow as they apply.

**A refused push** (step 12) means the target moved. Retry once, in this run:
`git worktree remove` the merge worktree (the path its `Worktree: merge` ledger line records), sync
the ticket branch (step 2), then step 6, When
the target moved (above), and on through steps 7 to 11 as they apply (fix waves and the breaker
included, the step 8 re-check, the merge message and head rewritten for the synced tree), the
merge gate checked again, `checks.md`, Before the merge, then step 12's merge block again. A second
refused push stops the run: remove the merge worktree, record the stop reason `moved` beside
the current head in the hand-over, and report `ready, awaiting review` with
`Stopped  target kept moving`. Once pushed, step 13 in this run.
