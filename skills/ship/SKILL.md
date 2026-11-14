---
name: ship
description: "Land a ticket on its target branch. Checks the git state (right branch, local only and never pushed, synced with the target by merge, only this ticket's commits, message format and trailers, tags), runs the repo's hooks and the full verification over the whole range (the suite fresh, or reused from `run-tests`' green line on an unchanged tree), refreshes the recon map, dispatches two read-only reviewers (Standards and Spec) with up to two review fix waves, static fix waves for lint and type failures (five fix waves in all) and a fresh scoped re-review after each review wave, then a breaker that holds on Spec findings and rules on Standards ones, shapes uncommitted work into revertible commits, runs what CI will run, and, when the merge gate holds, merges the branch into the target (development, or main in a main-only repo) with a --no-ff merge commit, pushes the target and runs the after-merge steps: the build, the done ticket, the branch cleanup. Ticket branches are never pushed and there is no PR. It stops at ready, awaiting review instead on a deploy stop (the push of main runs a deploy) or on `/ship <n> ready`; `/ship <n> merge` passes a deploy stop. Always ends with its report. Never forces, never rewrites a commit on origin."
disable-model-invocation: true
---

# Ship

A branch that `run-tests` left green, or a working tree that `minidiff` or the user left, comes
in. A checked, reviewed ticket branch merged into the target, and a report with evidence, go
out. Or a branch ready to merge and stopped for the user, when the merge would deploy from `main`
or the user asked to stop at ready. Or, when something is wrong, a held ticket with every reason
written down and nothing to merge. The ticket branch never leaves this machine:
only `development` and `main` live on origin, and the merge is what reaches GitHub
(`../manage-tickets/github.md`, Branch flow).

This is the one place the whole branch is judged: every commit's message, the branch against its
target, the diff against the spec and the standard, and the pipeline the merge will trigger. The
git hooks check each commit as it is made (`hooks.md`); `ship` checks what the commits add up to,
with the same hook config run over the whole range so the two never disagree.

It asks nothing, and it merges on its own when the **merge gate** holds: both axes approved or
every blocking finding addressed on the re-review (a Standards finding given a ruling at the
breaker, step 9, counts as addressed), the suite and every other check passed on
this tree (in this run, in the ship run that recorded this head at a stop with the target
unchanged since (Resume), or in the `run-tests` round that recorded this tree green, step 5), no `SPEC` finding open, no CI readiness row that needs the user, and
`checks.md`, Before the merge, passed. This is the one definition; other files point here.
Three things stop it at `ready, awaiting review` with the gate held: a **deploy stop**, when the
push of `main` would run a deploy step (step 10), `/ship <n> ready`, and a target that moved
again on the retry after a refused push (step 12, reason `moved`).
Review can then come after the merge, so the report carries the revert command
(`../manage-tickets/github.md`, Branch flow). Its target is `development`, except in a
main-only repo, which has no integration branch and targets `main` (`../manage-tickets/github.md`,
Integration branch). Everything is a check with a pass condition, a repair, or a stop.

Every `gh` command, label, marker, trailer and branch rule is in `../manage-tickets/github.md`.
Every ticket write goes through `../manage-tickets/SKILL.md`. Read both once per session before
the first write.

## Goals

1. **Nothing reaches a shared branch unchecked as a whole,** and every check is from this run, except a suite reused from `run-tests` on the same tree.
   A worker's "green" is a claim; the runner's summary line is evidence, from this run or, for the
   reused suite, the runner's own output recorded by `run-tests` on this tree.
2. **The judgement on the diff comes from eyes that did not write it.**
3. **History stays revertible.** One merge per ticket, commits shaped per `commits.md`, nothing
   on origin is rewritten.
4. **The loop ends.** At most two review fix waves, each followed by a scoped re-review, and at
   most five fix waves in all, the rest static; then a breaker.
5. **The merge does not surprise CI.** What it triggers was run here first, and anything it needs
   from the user was named before it.

## Non-goals

- **Not an implementer or a test author.** Fixes go to `implementer` and `test-author` on their
  fix-round contracts, in every mode, working-tree mode included.
- **Not a test loop.** A red suite goes back to `run-tests`, or stops a standalone ticket `blocked`. `ship` never triages a failure.
- **Not a merger past a person's judgement.** It merges only when the merge gate holds, and a
  deploy stop waits for the user's `merge`. A held ticket waits for the user to resolve it.
- **Not a releaser.** Promotion to `main`, tags, releases and the production deploy
  are `devops` Release.
- **Not a spec or ticket editor.** A `SPEC` finding is a divergence the user resolves.
- **Not a hook.** Per-commit checks are the git hooks; judgement never runs in one.

## Input

`/ship <n>`, `/ship <n> <m> ...`, `/ship epic <e>` for the epic's tickets whose `run-tests`
status starts with `green`, or `/ship` alone for the current checkout: its branch's ticket, or its
uncommitted work. With no word, it merges when the merge gate holds and no deploy stop applies,
and runs step 13 in the same run. Two words change that, for this run only:

- **`/ship <n> ready`** takes the ticket to `ready, awaiting review` and stops, when the
  merge gate holds. A later `/ship <n>` with no word merges it when the gate holds.
- **`/ship <n> merge`**, or the user saying merge in the session, merges past a deploy stop. On a
  branch already reported ready it merges without re-running the checks when the head and the
  target are unchanged and the stop was not `moved` (Resume, After the merge).

Several tickets ship one at a time, in blocking order, because each merge moves the target the
next one syncs with.

## Modes

**Branch.** A local ticket branch from the pipeline. The commits exist; `ship` checks, reviews
and merges them.

**Working tree.** Uncommitted changes: `minidiff`'s output, the user's edits, or changes sitting on
a ticket branch. `ship` puts them on the ticket branch, commits them per `commits.md`, then goes
on as branch mode. With no ticket, `manage-tickets` file comes first: no ticket, no commit. The
changes are committed first, then the main checkout is released (`git switch --detach`) and the
branch gets its own worktree `.worktrees/<branch>`, as in branch mode. A fix wave is an
`implementer` dispatch in that worktree, with a stub `.implement/<n>.md` in the grammar of
`../implement/ledger.md` (`# implement #<n>`, `Status:`, the five header keys) that `ship` writes
in the main checkout first; the main thread
makes no fix itself.

## Input gate, per ticket

`gh issue view <n> --json number,title,body,state,labels,parent,blockedBy`, then the timeline.
Skip the ticket and say why when any of these holds:

- No `epf3:` marker; closed; labelled `done`.
- A blocker that is open and not labelled `done`. A ticket merging ahead of its blocker breaks the
  order the tickets were cut in. A `done` blocker is already merged into the target.
- An unresolved `divergence` comment.
- Branch mode, pipeline ticket: not `in-progress`; the claim comment names no branch or a branch
  that does not exist in this clone; `.run-tests/<n>.md` is missing or its status does not start
  with `green` (`green at <sha>`). `parked` and `blocked` do not ship. Standalone tickets
  (`origin=minidiff`, `discovered`, `bug`) have no `run-tests` ledger, and `ship` runs the suite
  itself. A `bug` ticket fixed by `diagnose` has `.diagnose/<n>.md` instead, which goes to both
  reviewers as evidence.

## Install check

- **`ship-reviewer`** in `.claude/agents/` or `~/.claude/agents/`. Missing: say so and stop, per
  `reviewer-prompt.md`. Never a `general-purpose` reviewer, never a main-thread review.
- **prek**, or pre-commit, on the path. Missing: install prek per `hooks.md`; it is one binary.
- **`guard-git.py`** wired in `.claude/settings.json`. Missing: continue, and the report names it
  as a `setup-skills` gap. `ship` itself never bypasses a hook; the guard is for everyone
  else.
- **`implementer`** and **`test-author`** only when a fix wave needs them. A missing one stops
  that route, not the run.

## Ledger

`.ship/<n>.md`, gitignored, one per ticket, beside the review package `.ship/<n>.diff`, which a
target move rewrites (step 6), keeping the old one as `.ship/<n>.prev.diff`. Header and line formats
per `../implement/ledger.md`, plus `Target:` and `Mode:`; `Base:` is `origin/<target>` at the start,
and `Status:` takes the report's status. Then the ticket text, verbatim from `gh issue view <n>
--json title,body`, and the spec items it covers, if any: the reviewers read the ticket here and
nowhere else, and stop without it. Then the check results, the hook run, every verification command
with its summary line, the size, the CI readiness table, the reviewed head and patch-id, both review
blocks verbatim, each fix wave numbered with its kind, each fix diff `.ship/<n>.fix.diff`, each
re-review, the rulings (the breaker's included), the line `Escalation: implementer escalation, ship,
<date>` when the row was used (the record of the once-per-stage limit), the commits, the hand-over
(the head, and the stop reasons when the run stopped), the merge SHA, the post-merge build and the
report.

If `.ship/` is not ignored, say so in the report and never stage it. `.gitignore` is not this
skill's to edit.

The reviewed head is written once, beside its patch-id. The hand-over's head is that same value
when no commit followed the review, and then it points to the `Reviewed:` line; after a later
commit it is a different head and is written. Any step that needs the head reads it from the
hand-over, or from the `Reviewed:` line the hand-over points to.

**Resume.** A ledger on disk means a previous run (an old layout is read as `../implement/ledger.md`
says). Read it, `git log` the branch, and continue from the last line.

**After the merge.** Whenever `/ship <n>` starts, first `git fetch origin` and look for the ticket's
merge on the target: `git log origin/<target> --merges --format='%H %s' --grep='^Refs: #<n>$'`, or,
for a branch merged some other way, `git merge-base --is-ancestor <head> origin/<target>` with the
head the ledger's hand-over gives (read through its pointer to `Reviewed:` when it has one), which
holds commits the ledger's base lacks. A branch with no commits of its own is an ancestor of its
base and never counts. Merged means skip steps 1 to 12 and run step 13 only, ledger or not; the
merge commit's body carries the criteria evidence. A ledger whose last hand-over records stop
reasons and gives the branch's current head means a run stopped at `ready, awaiting review`. A
recorded `moved` stop never merges on that run's checks, whatever the word (`merge`, `ready` or
none) and even with the target unchanged since the stop: the target had already moved past the tree
those checks saw. The run starts from the beginning: the sync and every check, then step 6, When the
target moved. For any other stop, when the head is still the one reported ready and
`origin/<target>` has not moved since, the checks of that run stand for this exact tree, and:

- with `merge`, merge per step 12 without re-running them;
- with no word, merge per step 12 when the recorded reason is `ready` alone; report `ready,
  awaiting review` again and stop when it includes `deploy`, which only `merge` passes (a run
  where both applied records both);
- with `ready`, report `ready, awaiting review` again and stop.

Either one changed means the run starts from the beginning: every check, then step 6, A later
run; a moved target goes through step 6, When the target moved.

## Process

1. **Resolve and check out.** `checks.md` Setup. Branch mode: the ticket's worktree when `git
   worktree list` shows one, otherwise `git worktree add .worktrees/<branch> <branch>` after
   its dependencies per `checks.md`, Worktree dependencies. Working-tree mode: in place until the commit, then released to its own worktree (Modes). `manage-tickets` file when there is no ticket,
   then the ticket branch: `git switch -c <type>/<n>-<slug> origin/<target>` carries the changes
   when they apply to the target; when git refuses, `git switch -c <branch>` from HEAD, and step
   2's sync merges the target in. Record the base.

2. **Git state.** `checks.md` checks 1 to 10, in order, with the repairs and stops written there.
   Behind the target means sync: merge `origin/<target>` in, resolve on the ticket branch, or stop.

3. **Commit the working tree,** when there is one: `commits.md`, Committing a working tree, steps
   1 to 4. The commits stay local until the merge, so they can still be reshaped.

4. **Refresh the map.** When `docs/ARCHITECTURE.md` exists, `recon` Refresh over
   `git diff origin/<target>...HEAD`. Its change is committed per `commits.md` Apart rule 6.
   `.recon/index.md` is regenerated and never committed. No `docs/ARCHITECTURE.md`: skip, and say so.
   This is the refresh `recon` decision 5 put in the pre-commit hook; it runs here, once per
   branch, so the reviewers see it and every commit stays fast.

5. **Verify, fresh.** All of it, in the checkout, with timeouts, each command and summary line in
   the ledger:
   - the hooks over the range, both stages (`checks.md`, Hooks over the range);
   - every commit message in the range (`checks.md`, Commit messages);
   - the stack profile's format check, lint and type check, picked by the detection table in
     `../implement/SKILL.md` step 3;
   - the full suite, once, unless it stands on `run-tests`' result (below);
   - `../implement/unslop-code.md`, One command over the range, run once; it writes its output
     to `.ship/<n>.sensors`, the file step 6 reads. That output goes into the review package
     (step 6) under `Unslop sensor hits`, unmarked: ship never marks, fixes or judges a hit. No
     hits is `none`. A run that fails prints one `SENSOR RUN FAILED` line, which is recorded there
     as it is; ship judges no sensor output in that case either;
   - the size (`checks.md`, Size);
   - each commit stands alone, for a series (`commits.md`, step 5).

   **The suite stands on `run-tests`' result** when a pipeline ticket's `.run-tests/<n>.md`
   status reads `green at <sha>`, `<sha>` is a hex commit id (as `run-tests` writes it) and passes
   `git merge-base --is-ancestor <sha> HEAD`, and `git rev-list <sha>..HEAD` lists no commit, or
   exactly one: the refresh commit this run made in step 4 (ship knows its sha), which touches only
   `docs/ARCHITECTURE.md` (`git diff-tree --no-commit-id --name-only -r <refresh sha>`). Then no suite runs;
   the ledger quotes the green line and names the ledger. That round is the suite source for the
   merge gate. Every other case runs the suite: a target sync that merged new commits, any other
   commit after `<sha>`, a standalone ticket, a green line with no head, and a head that is
   missing, rewritten away (not an ancestor of HEAD) or malformed (not hex, or a name such as
   `HEAD` or a branch that merely resolves), and any commit in `<sha>..HEAD` other than that
   refresh commit: an empty commit, a docs-only commit, a sync merge. A failed command is never
   read as no changes. A fix wave's re-check
   (step 8) runs the suite regardless.

   A red suite stops here, and the ticket stays `in-progress`. A pipeline ticket goes back:
   `Next: /run-tests <n>`. A standalone ticket has no `run-tests` ledger, which cannot take it:
   the report is `blocked`, names the failing tests, and says `Next: fix the failing suite on
   <branch>, then /ship <n>`. A hooks,
   format, lint or type failure in the diff is a `CODE` finding for the first fix wave; a first
   wave carrying only such failures is a static fix wave (step 8).

6. **Review.** Write the package, then dispatch both axes at once per `reviewer-prompt.md`:

   ```bash
   { git log --oneline origin/<target>..HEAD; echo; git diff --stat origin/<target>...HEAD; echo;
     git diff -U10 origin/<target>...HEAD; echo; echo '## Unslop sensor hits'; cat .ship/<n>.sensors; } > .ship/<n>.diff
   ```

   `.ship/<n>.sensors` holds step 5's sensor output, or `none`, or the `SENSOR RUN FAILED` line.

   Both blocks go to the ledger verbatim and to the report side by side, never merged or re-ranked.
   The ledger also takes the head they reviewed and the patch-id of the ticket's own diff, one of
   each for the branch:

   ```bash
   echo "Reviewed: $(git rev-parse --short HEAD)"
   echo "Reviewed patch-id: $(git diff origin/<target>...HEAD | git patch-id --stable | cut -d' ' -f1)"
   ```

   **When the target moved** since the review (a later run, a re-sync before the merge, or a
   refused push in step 12), this governs, a later run included. The sync merges the target in,
   and the ticket's own diff decides what is reviewed again, never the target's changes:

   ```bash
   git diff origin/<target>...HEAD | git patch-id --stable | cut -d' ' -f1   # against Reviewed patch-id
   ```

   - **A review that was `blocked` or `not run`** on either axis is a full first review of that
     axis, whatever the patch-id says; an `Identical` result never carries a `not run` axis across.
   - **Identical:** no re-review; the earlier review stands. The step 8 re-check runs over the
     files changed between the reviewed head and HEAD, the suite in full, because the target's
     new code can still interact with the ticket and the suite is what catches that.
   - **Different:** keep the old package as `.ship/<n>.prev.diff`, write the new package after
     the unslop command has run over the synced range (step 5 did, in a later run; the
     refused-push retry runs it here), and send the target-moved re-review per
     `reviewer-prompt.md`, Re-review, which owns the fix diff (the difference between the two
     ticket diffs), the fix range and which axes go. It is a full first
     review instead when the change to the ticket's own diff is over half the branch: the count
     `diff .ship/<n>.prev.diff .ship/<n>.diff | grep -c '^[<>]'` over half the added plus deleted
     lines of `git diff --shortstat origin/<target>...HEAD`, the ticket's own diff after the sync,
     never a range that carries the target's merge. The re-review is not itself a fix wave. Its
     blocking findings go to the run's next review fix wave when one of the two is left, and to
     the breaker (step 9) when both are spent.

   Either way the ledger records the new `Reviewed:` head and `Reviewed patch-id:`, and steps 7 to
   11 follow as they apply.

   **A later run** with the target unmoved reviews only what changed. When the ledger holds a
   `Reviewed:` head from an earlier run (a hold the user resolved, or a review that asked for
   changes), this step is a re-review per axis over `<reviewed sha>..HEAD` with the findings still
   open, per `reviewer-prompt.md`, Re-review, and each axis stands or falls on it. Code reviewed
   once and unchanged since is not reviewed again. It is a full first review instead when that
   review was `blocked` or `not run`, or when the change since is over half the branch, by
   `git diff --shortstat`. When the target moved, the section above decides instead. Steps 7 to 9
   follow as usual: up to two review fix waves and five fix waves in all, then the breaker.

7. **Act on the findings: the first review fix wave.** Before acting on a blocking finding, open
   what it cites: the
   existing helper, the sibling, the profile rule, the spec line. A finding whose evidence does not
   hold is dismissed with `Ruling: <what> - <why> - <cost if wrong>`. A reviewer's output is a
   hypothesis until its citation is read. Then route every surviving finding:
   - `CODE`: one `implementer` dispatch with all of them as its `Findings` block, on the ticket
     branch, per its fix-round contract. Hash the test files first and check them after, as
     `run-tests` step 7 does.
   - `TEST`: one `test-author` dispatch with the findings appended to its ledger, as `run-tests`
     routes `TEST`.
   - `SPEC`: `manage-tickets` divergence quoting both readings. It parks, and the ticket does not
     merge while it is open.
   - `SHAPE`: the commits are reshaped per `commits.md`; none is on origin before the merge.
   - Advisory: into the report. Pre-existing: `manage-tickets` file, `discovered`, and left alone.

   This is the first review fix wave: a fix wave that carries reviewer findings. All of it goes out
   together. Its `implementer` dispatch names no model: the pin is Sonnet. A fix-wave implementer
   that returns `blocked` is handled per `../implement/implementer-prompt.md`, Escalation. The
   ledger numbers every fix wave and its kind: `Fix wave <k>: review | static`.

8. **Re-check, re-review, and the waves after the first.** After each fix wave:

   - **Re-check.** The full suite again, because this run is the last check before a merge nobody
     asked for. The hooks over `<reviewed sha>..HEAD`, the commit messages of the new commits,
     the format check, lint and type check over the files changed in that range, and the size
     over the whole branch. The unslop command over that range runs when the re-review's fix diff
     is written (`reviewer-prompt.md`, Re-review), which carries its hits, unmarked as in step 5; a
     static fix wave has no re-review to read them, and ship judges none itself. Code that was
     checked and has not changed is not checked again. A red suite goes to `run-tests`, or for a
     standalone ticket stops `blocked` as in step 5.
   - **Static failures.** A hooks, format, lint or type failure in the re-check is a `CODE`
     finding. After a review fix wave it waits for that wave's re-review. If a second review fix
     wave goes out, the failure rides in it; only otherwise does it go out alone as a **static fix
     wave**: one `implementer` dispatch on the pin, with the test
     files hashed before and checked after as in step 7, then this re-check again, and no
     re-review, since no axis raised it. Static fix waves do not count toward the two review fix
     waves, and waves past the second review fix wave carry only static failures.
   - **Re-review,** after a review fix wave only: one per axis that had blocking findings, per
     `reviewer-prompt.md`, Re-review, which owns the dispatch, the handover and the ledger lines.
   - **The second review fix wave.** When the first re-review leaves a blocking finding `not
     addressed` or `disputed`, or raises one inside the first fix range, those findings, and only
     those, go out as the second review fix wave, routed as step 7 routes them (their citations are opened first, and a finding whose evidence
     does not hold is dismissed with a ruling), then the re-check
     and a re-review scoped to the second fix range and the findings sent to it. When it carries a
     `CODE` finding the first re-review reported `not addressed` or `disputed`, that is a failed
     fix wave: its dispatch is the escalation per `../implement/implementer-prompt.md`,
     Escalation, when the row is unused in this stage; otherwise it runs on the pin. There is no
     third review fix wave.
   - **The cap.** Five fix waves in all, review and static together. A static failure still open
     when the five are spent goes to step 9.

9. **The breaker.** After the last re-review, each blocking finding still open (`not addressed`
   or `disputed`, or raised new by that re-review inside the last fix range) is decided by its axis:
   - **Spec axis**, or any open `SPEC` finding: held. The finding is parked with a `bug` or
     `discovered` ticket, or it is a divergence. A wrong call here would mark a ticket `done` with
     a criterion it does not meet, so a person decides.
   - **Standards axis**: `ship` rules on it, `Ruling: <what> - <why> - <cost if wrong>`, files it
     through `manage-tickets` as `discovered`, and lists it under `Review first` in the report and
     in the merge message. It counts as addressed for the merge gate: a wrong Standards call is
     one revert away.
   - **A static failure** still open after five fix waves: held, and the report names the check.

   When anything holds, there is no merge: the branch stays local and is not pushed, the ticket
   gets a `blocked` comment naming what is parked, and the status is `held`. A later `/ship <n>`,
   after the user resolves it, reviews the change since, per step 6, A later run.

10. **CI readiness.** `checks.md`, CI readiness: what the merge, a push of the target, will trigger,
    every step of those pipelines that can run here, and the deploy readiness table. A row that
    needs the user fails the merge gate: the status is `held`, with the step named, and `merge`
    does not pass it, because the step has to be done first. A deploy step that a push of `main`
    triggers is a deploy stop (`checks.md`, Deploy stop); one that a push of `development`
    triggers is not.

11. **Hand over.** Nothing is pushed: the ticket branch stays on this machine
    (`../manage-tickets/github.md`, Branch flow). Write the merge message to
    `.ship/<n>.merge.md`, with a quoted heredoc. Its subject is
    `Merge branch '<branch>' into <target>`. Its body is what a PR body would have been: the agent
    line `> *AI agent: ship | <KEY or #n> | <branch>*`, what the change is in plain words, each
    acceptance criterion with the command that showed it, both review statuses and the rulings,
    a `Review first` section listing each Standards finding overruled at the breaker with its
    ruling (so it stays in the target's history after the ledger is gone), what could not run
    here, and the deploy steps left for the user. `Refs: #<n>` is the last
    line, never `Closes`: the commits carry it, and it fires only on the default branch. Then
    `checks.md`, Before the merge. The hand-over takes the head (Ledger, above).

12. **Merge on the gate, or stop.** The merge gate holds (see the intro) and:
    - a deploy stop applies and the user has not said `merge`, or the user gave `ready`: do not
      merge. Record the stop reasons beside the head in the ledger's hand-over: `deploy`
      or `ready`, or both, since `ready` on a deploying push is still a deploy stop for the later
      bare `/ship <n>`; the refused-push retry below records `moved`, the third reason. The
      ticket stays `in-progress`. Report `ready, awaiting review`, with the reason line
      (`Stopped  merge triggers a deploy: <pipeline and step>`, or `Stopped  ready, as asked`; when
      both apply, write the deploy line),
      the review command (`git diff origin/<target>...<branch>`, or `.ship/<n>.diff`) and what
      merging deploys, and stop. The worktree and the branch stay in case review asks for
      changes; a commit made after this needs a fresh `/ship <n>`, which re-runs every check and
      reviews the change since, per step 6, A later run.
    - otherwise: merge, in a detached worktree at the target so no checkout is disturbed:

    ```bash
    git fetch origin
    git worktree add --detach .worktrees/merge-<n> origin/<target>
    git -C .worktrees/merge-<n> merge --no-ff <branch> -F "$PWD/.ship/<n>.merge.md"
    git -C .worktrees/merge-<n> push origin HEAD:refs/heads/<target>
    ```

    Never squash, never rebase, never fast-forward: one merge commit per ticket is its revert
    handle. A refused push means the target moved. Retry once, in this run:
    `git worktree remove .worktrees/merge-<n>`, sync the ticket branch (step 2), then step 6, When
    the target moved, and on through steps 7 to 11 as they apply (fix waves and the breaker
    included, the step 8 re-check, the merge message and head rewritten for the synced tree), the
    merge gate checked again, `checks.md`, Before the merge, then the block above again. A second
    refused push stops the run: remove the merge worktree, record the stop reason `moved` beside
    the current head in the hand-over, and report `ready, awaiting review` with
    `Stopped  target kept moving`. Once pushed, step 13 in this run.

13. **After the merge** (the after-merge run, see Resume). `git fetch origin`, then
    `git merge-base --is-ancestor <head> origin/<target>`, the head read from the hand-over (Ledger,
    above): the branch's head must be on the target, or stop. Then `checks.md`, After the merge: the
    build the merge triggered, read to its result. `manage-tickets` done, ticking each criterion
    with the evidence in the merge commit's body, as one Bash call. Then the local cleanup, one Bash
    call too, under the prelude of `manage-tickets/github.md`, One call per operation, with
    `cleanup` as its name and a one-line summary. Each item is skipped when absent, never `--force`
    and never `-D`:

    ```bash
    if [ -d .worktrees/<branch> ]; then git worktree remove .worktrees/<branch>; fi
    if [ "$(git branch --show-current)" = <branch> ]; then   # working-tree mode
      git switch <target>; git merge --ff-only origin/<target>
    fi
    if git show-ref -q --verify refs/heads/<branch>; then
      git -C .worktrees/merge-<n> branch -d <branch>   # its HEAD holds the merge
    fi
    if [ -d .worktrees/merge-<n> ]; then git worktree remove .worktrees/merge-<n>; fi
    if git ls-remote --exit-code --heads origin <branch> >/dev/null; then   # pushed before check 6
      git push origin --delete <branch>
    fi
    ```

    An open PR for a branch pushed before this rule is closed with a comment naming the merge SHA.

14. **Report.** Below. Then stop. Every run ends with the report block, whatever stopped it: a
    merge, a hold, a deploy stop, a `ready` stop, a ticket sent back to `run-tests`, a skipped
    ticket. Never end on prose in its place.

## Report

```
SHIPPED #<n>  <KEY> · <title>

  Status     done after merge | ready, awaiting review | held | blocked | back to run-tests
  Stopped    merge triggers a deploy: <pipeline and step> | ready, as asked | target kept moving   (ready only)
  Branch     <branch> (local) -> <target>. head <sha>. merge <sha> | not merged yet
  Revert     git revert -m 1 <merge sha>   (merged only)
  Commits    <k>: <sha> <subject> ...  (<k> made by ship)
  Git        branch ok; local only; synced by merging <target> at <sha> | already level; tags none
  Messages   <k> checked, pass | <sha> <what>, reworded
  Hooks      prek over the range, both stages: pass | <hook>: <what>
  Verified   <command>  ->  <summary line>   (this run | reused from .run-tests/<n>.md, green at <sha>)
  Size       <a> added, <d> deleted, <f> files; budget 500 and 10: within | over: <reason>
  Map        docs/ARCHITECTURE.md refreshed in <sha> | unchanged | no map
  Reviewed   whole branch | change since <sha>, <k> lines | target moved, ticket diff unchanged (patch-id) | target moved, ticket diff changed: scoped | <reason it fell back to whole branch>
  Standards  approved | <k> blocking, <k> advisory | not run
  Spec       approved | <k> blocking, <k> advisory | not run
  Fix waves  <k> review, <k> static (cap 2 and 5). CODE <k>  TEST <k>  SPEC <k>  SHAPE <k>  dismissed <k>  ->  re-review: <k> addressed, <k> ruled, <k> parked
  Review first  <Standards finding> - <ruling> ... | none
  CI         triggers <pipelines>. ran here: <steps>. not run here: <steps>
  Deploy     env to add: <names> | none. manual steps: <steps> | none
  Build      <job> #<b> <result> on <sha> | no pipeline | not reachable
  Rulings    <k>, in the ledger
  Filed      #<m> <kind> <title> ... | none
  Gaps       <hooks not installed | guard not wired | .ship/ not ignored> | none
  Ledger     .ship/<n>.md

Review     git diff origin/<target>...<branch>   (or .ship/<n>.diff, or the merge commit once merged)
Merging    ready only: say merge or run /ship <n> merge (a ready stop also merges on /ship <n>).
           Merging deploys: <what the pipeline deploys from <target> | nothing>.

Next: <none, merged | devops promotes development to main | review the branch, then /ship <n> merge | resolve #<n> | /run-tests <n> | fix the failing suite on <branch>, then /ship <n> (standalone)>
```

The report ends with the one that applies.

`ready, awaiting review` needs the merge gate to hold and a deploy stop, a `ready` word or a
`moved` stop to stop the merge. Never with a parked finding. `done after merge` needs the merge
gate to have held, the merge SHA on `origin/<target>` and the done comment written. A merge gate
that fails ends `held`, `blocked` or `back to run-tests`, never merged.

## Formatting rules

- **Paths yes** in the ledger, the report and the merge message. **Paths never** in ticket comments.
- **No code bodies** in the ledger, the report or a payload. Signatures, commands and SHAs are fine.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is the
  one exception.
