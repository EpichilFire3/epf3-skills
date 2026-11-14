---
name: ship
description: "Land a ticket on its target branch. Checks the git state (right branch, local only and never pushed, synced with the target by merge, only this ticket's commits, message format and trailers, tags), runs the repo's hooks and the full verification fresh over the whole range, refreshes the recon map, dispatches two read-only reviewers (Standards and Spec) with one fix wave, one scoped re-review and at most one escalated retry, shapes uncommitted work into revertible commits, runs what CI will run, and, when the merge gate holds, merges the branch into the target (development, or main in a main-only repo) with a --no-ff merge commit, pushes the target and runs the after-merge steps: the build, the done ticket, the branch cleanup. Ticket branches are never pushed and there is no PR. It stops at ready, awaiting review instead on a deploy stop (the push of main runs a deploy) or on `/ship <n> ready`; `/ship <n> merge` passes a deploy stop. Always ends with its report. Never forces, never rewrites a commit on origin."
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
every blocking finding addressed on the re-review, the suite and every other check passed on
this tree (in this run, or in the ship run that recorded this head at a stop, with the target
unchanged since: Resume), no `SPEC` finding open, no CI readiness row that needs the user, and
`checks.md`, Before the merge, passed. This is the one definition; other files point here. Two things stop it at `ready, awaiting review` with the gate held: a
**deploy stop**, when the push of `main` would run a deploy step (step 10), and `/ship <n> ready`.
Review can then come after the merge, so the report carries the revert command
(`../manage-tickets/github.md`, Branch flow). Its target is `development`, except in a
main-only repo, which has no integration branch and targets `main` (`../manage-tickets/github.md`,
Integration branch). Everything is a check with a pass condition, a repair, or a stop.

Every `gh` command, label, marker, trailer and branch rule is in `../manage-tickets/github.md`.
Every ticket write goes through `../manage-tickets/SKILL.md`. Read both once per session before
the first write.

## Goals

1. **Nothing reaches a shared branch unchecked as a whole,** and every check is from this run.
   A worker's "green" is a claim; the runner's summary line from this run is evidence.
2. **The judgement on the diff comes from eyes that did not write it.**
3. **History stays revertible.** One merge per ticket, commits shaped per `commits.md`, nothing
   on origin is rewritten.
4. **The loop ends.** One fix wave, one scoped re-review, at most one escalated retry of a failed
   wave, then a breaker.
5. **The merge does not surprise CI.** What it triggers was run here first, and anything it needs
   from the user was named before it.

## Non-goals

- **Not an implementer or a test author.** Fixes go to `implementer` and `test-author` on their
  fix-round contracts. The one exception is working-tree mode, below.
- **Not a test loop.** A red suite goes back to `run-tests`. `ship` never triages a failure.
- **Not a merger past a person's judgement.** It merges only when the merge gate holds, and a
  deploy stop waits for the user's `merge`. A held ticket waits for the user to resolve it.
- **Not a releaser.** Promotion to `main`, tags, releases and the production deploy
  are `devops` Release.
- **Not a spec or ticket editor.** A `SPEC` finding is a divergence the user resolves.
- **Not a hook.** Per-commit checks are the git hooks; judgement never runs in one.

## Input

`/ship <n>`, `/ship <n> <m> ...`, `/ship epic <e>` for the epic's tickets whose `run-tests`
report is `green`, or `/ship` alone for the current checkout: its branch's ticket, or its
uncommitted work. With no word, it merges when the merge gate holds and no deploy stop applies,
and runs step 13 in the same run. Two words change that, for this run only:

- **`/ship <n> ready`** takes the ticket to `ready, awaiting review` and stops, when the
  merge gate holds. A later `/ship <n>` with no word merges it when the gate holds.
- **`/ship <n> merge`**, or the user saying merge in the session, merges past a deploy stop. On a
  branch already reported ready it merges without re-running the checks when the head and the
  target are unchanged (Resume, After the merge).

Several tickets ship one at a time, in blocking order, because each merge moves the target the
next one syncs with.

## Modes

**Branch.** A local ticket branch from the pipeline. The commits exist; `ship` checks, reviews
and merges them.

**Working tree.** Uncommitted changes: `minidiff`'s output, the user's edits, or changes sitting on
a ticket branch. `ship` puts them on the ticket branch, commits them per `commits.md`, then goes
on as branch mode. With no ticket, `manage-tickets` file comes first: no ticket, no commit. The
author of these changes is usually this session, so the fix wave is made here and the re-review is
what keeps it honest.

## Input gate, per ticket

`gh issue view <n> --json number,title,body,state,labels,parent,blockedBy`, then the timeline.
Skip the ticket and say why when any of these holds:

- No `epf3:` marker; closed; labelled `done`.
- A blocker that is open and not labelled `done`. A ticket merging ahead of its blocker breaks the
  order the tickets were cut in. A `done` blocker is already merged into the target.
- An unresolved `divergence` comment.
- Branch mode, pipeline ticket: not `in-progress`; the claim comment names no branch or a branch
  that does not exist in this clone; `.run-tests/<n>.md` is missing or its status is not
  `green`. `parked` and `blocked` do not ship. Standalone tickets (`origin=minidiff`, `discovered`, `bug`) have no
  `run-tests` ledger, and `ship` runs the suite itself. A `bug` ticket fixed by `diagnose` has
  `.diagnose/<n>.md` instead, which goes to both reviewers as evidence.

## Install check

- **`ship-reviewer`** in `.claude/agents/` or `~/.claude/agents/`. Missing: say so and stop, per
  `reviewer-prompt.md`. Never a `general-purpose` reviewer, never a main-thread review.
- **prek**, or pre-commit, on the path. Missing: install prek per `hooks.md`; it is one binary.
- **`guard-git.py`** wired in `.claude/settings.json`. Missing: continue, and the report names it
  as a `setup-skills` gap. `ship` itself never bypasses a hook; the guard is for everyone
  else.
- **`implementer`** and **`test-author`** only when the fix wave needs them. A missing one stops
  that route, not the run.

## Ledger

`.ship/<n>.md`, gitignored, one per ticket, beside the review package `.ship/<n>.diff`. Header:
ticket, branch, target, base SHA (`origin/<target>` at the start), mode, skill directory. Then
the ticket text, verbatim from `gh issue view <n> --json title,body`, and the spec items it
covers, if any: the reviewers read the ticket here and nowhere else, and stop without it. Then
the check results, the hook run, every verification command with its summary line, the size, the
CI readiness table, the reviewed head and patch-id, both review blocks verbatim, the fix
wave, the fix diff `.ship/<n>.fix.diff`, the re-review, the rulings, the line
`Escalation: implementer escalation, ship, <date>` when the row was used (the record of the
once-per-stage limit), the commits, the hand-over (the head SHA, and the stop reasons when the run stopped), the merge SHA,
the post-merge build and the report.

If `.ship/` is not ignored, say so in the report and never stage it. `.gitignore` is not this
skill's to edit.

**Resume.** A ledger on disk means a previous run. Read it, `git log` the branch, and continue
from the last line.

**After the merge.** Whenever `/ship <n>` starts, first `git fetch origin` and look for the
ticket's merge on the target:
`git log origin/<target> --merges --format='%H %s' --grep='^Refs: #<n>$'`, or, for a branch
merged some other way, `git merge-base --is-ancestor <head> origin/<target>` with the head SHA the
ledger recorded at the hand-over, which holds commits the ledger's base lacks. A branch with no commits of
its own is an ancestor of its base and never counts. Merged means skip steps 1 to 12 and run step 13 only, ledger or not; the merge commit's body carries the
criteria evidence. A ledger whose last hand-over records stop reasons and names the branch's current head means a
run stopped at `ready, awaiting review`. When the head is still the one reported ready and
`origin/<target>` has not moved since, the checks of that run stand for this exact tree, and:

- with `merge`, merge per step 12 without re-running them;
- with no word, merge per step 12 when the recorded reason is `ready` alone; report `ready,
  awaiting review` again and stop when it includes `deploy`, which only `merge` passes (a run
  where both applied records both);
- with `ready`, report `ready, awaiting review` again and stop.

Either one changed means the run starts from the beginning: every check, then step 6, A later run.

## Process

1. **Resolve and check out.** `checks.md` Setup. Branch mode: the ticket's worktree when `git
   worktree list` shows one, otherwise `git worktree add .worktrees/<branch> <branch>` after
   its dependencies per `checks.md`, Worktree dependencies. Working-tree mode: in place. `manage-tickets` file when there is no ticket,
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
   - the full suite, once;
   - `../implement/unslop-code.md` over the range, each result marked `fixed`, `finding` or
     `needs judgement` for the Standards reviewer;
   - the size (`checks.md`, Size);
   - each commit stands alone, for a series (`commits.md`, step 5).

   A red suite stops here: `Next: /run-tests <n>`, and the ticket stays `in-progress`. A lint or
   type failure in the diff is a `CODE` finding for the fix wave.

6. **Review.** Write the package, then dispatch both axes at once per `reviewer-prompt.md`:

   ```bash
   { git log --oneline origin/<target>..HEAD; echo; git diff --stat origin/<target>...HEAD; echo;
     git diff -U10 origin/<target>...HEAD; } > .ship/<n>.diff
   ```

   Both blocks go to the ledger verbatim and to the report side by side, never merged or re-ranked.
   The ledger also takes the head they reviewed and the patch-id of the ticket's own diff, one of
   each for the branch:

   ```bash
   echo "Reviewed: $(git rev-parse --short HEAD)"
   echo "Reviewed patch-id: $(git diff origin/<target>...HEAD | git patch-id --stable | cut -d' ' -f1)"
   ```

   **A later run** reviews only what changed. When the ledger holds a `Reviewed:` head from an
   earlier run (a hold the user resolved, or a review that asked for changes), this step is a
   re-review per axis over `<reviewed sha>..HEAD` with the findings still open, per
   `reviewer-prompt.md`, Re-review, and each axis stands or falls on it. Code reviewed once and
   unchanged since is not reviewed again. It is a full first review instead when the base moved
   since that review (the diff would carry the target's changes), when that review was `blocked`
   or `not run`, or when the change since is over half the branch, by `git diff --shortstat`.
   Steps 7 to 9 follow as usual: one fix wave, one re-review, and the escalation when licensed.

7. **Act on the findings, once.** Before acting on a blocking finding, open what it cites: the
   existing helper, the sibling, the profile rule, the spec line. A finding whose evidence does not
   hold is dismissed with `Ruling: <what> - <why> - <cost if wrong>`. A reviewer's output is a
   hypothesis until its citation is read. Then route every surviving finding:
   - `CODE`: one `implementer` dispatch with all of them as its `Findings` block, on the ticket
     branch, per its fix-round contract. Hash the test files first and check them after, as
     `run-tests` step 7 does. Working-tree mode: fixed here instead.
   - `TEST`: one `test-author` dispatch with the findings appended to its ledger, as `run-tests`
     routes `TEST`.
   - `SPEC`: `manage-tickets` divergence quoting both readings. It parks, and the ticket does not
     merge while it is open.
   - `SHAPE`: the commits are reshaped per `commits.md`; none is on origin before the merge.
   - Advisory: into the report. Pre-existing: `manage-tickets` file, `discovered`, and left alone.

   This is the fix wave. All of it goes out together, and there is no second one apart from the
   escalation in step 8. Its `implementer` dispatch names no model: the pin is Sonnet. A fix-wave
   implementer that returns `blocked` is handled per `../implement/implementer-prompt.md`,
   Escalation.

8. **Re-verify, then re-review.** Step 5 again in full, because the fix changed the tree. A red
   suite now goes to `run-tests`. Then one re-review per axis that had blocking findings, scoped to
   those findings and the fix range, once the fix wave is committed and the fix diff written:
   always a fresh dispatch carrying the handover, never a resume, per `reviewer-prompt.md`,
   Re-review. The ledger then records `Re-review: <axis> fresh | not needed` per axis and the new
   `Reviewed:` head and `Reviewed patch-id:`.

   **A failed fix wave** (a `CODE` finding the re-review reports `not addressed` or `disputed`)
   is handled per `../implement/implementer-prompt.md`, Escalation: one escalated fix dispatch,
   once per ticket in this stage, then step 8 runs once more over the new fix range. Already used
   or working-tree mode: step 9 holds the ticket, and the report tells the user.

9. **The breaker.** Any blocking finding `not addressed` or `disputed` after the re-review (and
   after the escalation, when it was licensed), or any open `SPEC` finding: no merge. Each one
   gets a ruling in the ledger: parked with a `bug` or `discovered` ticket filed, or a
   divergence. The branch stays local and is not pushed, the ticket gets a `blocked` comment
   naming what is parked, and the status is `held`. A later `/ship <n>`, after the user resolves
   it, reviews the change since, per step 6, A later run.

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
    what could not run here, and the deploy steps left for the user. `Refs: #<n>` is the last
    line, never `Closes`: the commits carry it, and it fires only on the default branch. Then
    `checks.md`, Before the merge. Record the head SHA in the ledger.

12. **Merge on the gate, or stop.** The merge gate holds (see the intro) and:
    - a deploy stop applies and the user has not said `merge`, or the user gave `ready`: do not
      merge. Record the stop reasons beside the head SHA in the ledger's hand-over: `deploy`,
      `ready`, or both, since `ready` on a deploying push is still a deploy stop for the later
      bare `/ship <n>`. The ticket stays `in-progress`. Report `ready, awaiting review`, with the reason line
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
    handle. A refused push means the target moved: `git worktree remove .worktrees/merge-<n>`
    and run `/ship <n>` again. Then step 13 in this run.

13. **After the merge** (the after-merge run, see Resume). `git fetch origin`, then
    `git merge-base --is-ancestor <head sha> origin/<target>`: the branch's head must be on the
    target, or stop. Then `checks.md`, After the merge: the build the merge triggered, read to its
    result. `manage-tickets` done, ticking each criterion with the evidence in the merge commit's
    body. Then the local cleanup, where each exists on this machine, never `--force` and never
    `-D`: `git worktree remove .worktrees/<branch>`; when the main checkout has the branch checked
    out (working-tree mode), `git switch <target>` there (git creates it from `origin/<target>`
    when absent) and `git merge --ff-only origin/<target>`;
    `git -C .worktrees/merge-<n> branch -d <branch>` (its HEAD holds the merge, so `-d` sees the
    branch merged); `git worktree remove .worktrees/merge-<n>`. A branch pushed to origin before
    this rule (`checks.md`, check 6) is deleted there too, `git push origin --delete <branch>`,
    and any open PR for it is closed with a comment naming the merge SHA.

14. **Report.** Below. Then stop. Every run ends with the report block, whatever stopped it: a
    merge, a hold, a deploy stop, a `ready` stop, a ticket sent back to `run-tests`, a skipped
    ticket. Never end on prose in its place.

## Report

```
SHIPPED #<n>  <KEY> · <title>

  Status     done after merge | ready, awaiting review | held | blocked | back to run-tests
  Stopped    merge triggers a deploy: <pipeline and step> | ready, as asked   (ready only)
  Branch     <branch> (local) -> <target>. head <sha>. merge <sha> | not merged yet
  Revert     git revert -m 1 <merge sha>   (merged only)
  Commits    <k>: <sha> <subject> ...  (<k> made by ship)
  Git        branch ok; local only; synced by merging <target> at <sha> | already level; tags none
  Messages   <k> checked, pass | <sha> <what>, reworded
  Hooks      prek over the range, both stages: pass | <hook>: <what>
  Verified   <command>  ->  <summary line>   (this run)
  Size       <a> added, <d> deleted, <f> files; budget 500 and 10: within | over: <reason>
  Map        docs/ARCHITECTURE.md refreshed in <sha> | unchanged | no map
  Reviewed   whole branch | change since <sha>, <k> lines | <reason it fell back to whole branch>
  Standards  approved | <k> blocking, <k> advisory | not run
  Spec       approved | <k> blocking, <k> advisory | not run
  Fix wave   CODE <k>  TEST <k>  SPEC <k>  SHAPE <k>  dismissed <k>  ->  re-review: <k> addressed, <k> parked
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

Next: <none, merged | devops promotes development to main | review the branch, then /ship <n> merge | resolve #<n> | /run-tests <n>>
```

The report ends with the one that applies.

`ready, awaiting review` needs the merge gate to hold and a deploy stop or a `ready` word to
stop the merge. Never with a parked finding. `done after merge` needs the merge gate to have held,
the merge SHA on `origin/<target>` and the done comment written. A merge gate that fails ends
`held`, `blocked` or `back to run-tests`, never merged.

## Formatting rules

- **Paths yes** in the ledger, the report and the merge message. **Paths never** in ticket comments.
- **No code bodies** in the ledger, the report or a payload. Signatures, commands and SHAs are fine.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is the
  one exception.
