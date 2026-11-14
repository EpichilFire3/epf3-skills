# Ship, resume

Read from `SKILL.md` (Ledger, After the merge, step 6, step 9), `deploy-stop.md`, `reviewer-prompt.md`
and `moved-target.md` when a ledger for this ticket is already on
disk, and not before. A fresh run has no ledger and never reads it.

**Resume.** A ledger on disk means a previous run (an old layout is read as `../implement/ledger.md`
says). Read it, `git log` the branch, and continue from the last line.

**After the merge, a stopped run.** A ledger whose last hand-over records stop
reasons and gives the branch's current head means a run stopped at `ready, awaiting review`. A
recorded `moved` stop never merges on that run's checks, whatever the word (`merge`, `ready` or
none) and even with the target unchanged since the stop: the target had already moved past the tree
those checks saw. The run starts from the beginning: the sync and every check, then step 6, When the
target moved (`moved-target.md`, read now). For any other stop, when the head is still the one reported ready and
`origin/<target>` has not moved since, the checks of that run stand for this exact tree, and:

- with `merge`, merge per step 12 without re-running them;
- with no word, merge per step 12 when the recorded reason is `ready` alone; report `ready,
  awaiting review` again and stop when it includes `deploy`, which only `merge` passes (a run
  where both applied records both);
- with `ready`, report `ready, awaiting review` again and stop.

Either one changed means the run starts from the beginning: every check, then step 6, A later
run (below); a moved target goes through step 6, When the target moved (`moved-target.md`).

**A later run** with the target unmoved reviews only what changed. When the ledger holds a
`Reviewed:` head from an earlier run (a hold the user resolved, or a review that asked for
changes), step 6 is a re-review per axis over `<reviewed sha>..HEAD` with the findings still
open, per `reviewer-prompt.md`, Re-review, and each axis stands or falls on it. Code reviewed
once and unchanged since is not reviewed again. It is a full first review instead when that
review was `blocked` or `not run`, or when the change since is over half the branch, by
`git diff --shortstat`. When the target moved, `moved-target.md` decides instead. Steps 7 to 9
follow as usual: up to two review fix waves and five fix waves in all, then the breaker.
