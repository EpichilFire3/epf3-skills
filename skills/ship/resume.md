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

Either one changed means the run goes on to step 6, A later run (below), with the checks that
Reuse on resume (below) leaves to run; a moved target goes through step 6, When the target moved
(`moved-target.md`).

**A later run** with the target unmoved reviews only what changed. When the ledger holds a
`Reviewed:` head from an earlier run (a hold the user resolved, or a review that asked for
changes), step 6 is a re-review per axis over `<reviewed sha>..HEAD` with the findings still
open, per `reviewer-prompt.md`, Re-review, and each axis stands or falls on it. Code reviewed
once and unchanged since is not reviewed again. It is a full first review instead when that
review was `blocked` or `not run`, or when the change since is over half the branch, by
`git diff --shortstat`. When the target moved, `moved-target.md` decides instead. Steps 7 to 9
follow as usual: up to two review fix waves and five fix waves in all, then the breaker.

**Reuse on resume.** Every resume that runs checks (a hold the user resolved, a ready stop with a
new commit, a return from `run-tests`) reuses what already passed on commits or a tree that have
not changed. Step 5 and each re-check (step 8) write a `Checks passed:` line as soon as their
checks have run, naming the checks that passed, the suite apart, so a red suite or a static
failure elsewhere leaves the rest recorded:

```
Checks passed: <head>  tree <tree>  hooks, commit messages, format, lint, type check, sensors
```

For each check the resumed run takes the last `Checks passed:` line that names it: its `<H>` and
`<T>`, the head and tree recorded. A check is reused when `origin/<target>` has not moved since the
ledger's base and either `<H>` is an ancestor of HEAD (`git merge-base --is-ancestor`), when it
runs over `<H>..HEAD` only, or the tree has not changed, `<T>` equal to `HEAD^{tree}` (a reshape
that kept the tree), when a check that depends only on the tree is reused whole, and the commit
messages of the reshaped commits are checked again. A reshape that changed the tree with `<H>` no
longer an ancestor runs over `git diff --name-only <T> HEAD`. Over `<H>..HEAD`:

- the hooks, both stages (`--from-ref <H> --to-ref HEAD`);
- the commit messages of `git rev-list --no-merges <H>..HEAD`, and the `Closes` trailer from the
  ledger's result unless a new commit carries it;
- the format check, lint and type check, over the files changed in `<H>..HEAD`;
- the per-commit type check of a series, over the new commits;
- the unslop command (`../implement/unslop-code.md`, One command over the range), which
  overwrites the ticket's one `.epf3/ship/<n>.sensors` with its hits for `<H>..HEAD`, unmarked, as every
  run does; nothing is appended, and no per-wave sensor file is written.

The size is recounted over the whole branch, and the suite follows step 5's own rule, never this
one. Nothing is reused for a check no `Checks passed:` line names, for a check whose line records a
failure, or when the target moved: that run takes `moved-target.md` as written above, and its
checks run as they do today. The review is not covered here: it reviews only the change since the
reviewed head, per A later run.

Each check line of a resumed run says what it did and over what, so a reader sees which results
carry over (`ran` carries the date of its run, which a later `reused` line repeats):

```
Check hooks            reused  origin/<target>..<H>   (ran <date>)
Check hooks            ran     <H>..HEAD
Check commit messages  ran     <H>..HEAD
```

A fresh run writes `ran origin/<target>..HEAD` on each line.
