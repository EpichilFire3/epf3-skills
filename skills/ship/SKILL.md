---
name: ship
description: "Land a ticket on its target branch. Checks the git state (right branch, local only and never pushed, synced with the target by merge, only this ticket's commits, message format and trailers, tags), runs the repo's hooks and the verification over the whole range (the suite sized to the change: reused from the green `run-tests` or `diagnose` recorded on the same tree, else the radius run and the wide run when due, and the full run only in a main-only repo, where every merge is into main), refreshes the recon map, dispatches two read-only reviewers (Standards and Spec), and a third, the visual reviewer, after the visual audit on a visual change in a repo with a Preview command, beside testers that use the running app once and block nothing, with up to two review fix waves, static fix waves for lint, type and measured visual failures (five fix waves in all) and a fresh scoped re-review after each review wave, then a breaker that holds on Spec findings and on bugs with a named triggering input and rules on other Standards ones, shapes uncommitted work into revertible commits, runs what CI will run, and, when the merge gate holds, merges the branch into the target (development, or main in a main-only repo) with a --no-ff merge commit, pushes the target and runs the after-merge steps: the build, the done ticket, the branch cleanup. Ticket branches are never pushed and there is no PR. It stops at ready, awaiting review instead on a deploy stop (the push of main runs a deploy) or on `/ship <n> ready`; `/ship <n> merge` passes a deploy stop. Always ends with its report. Never forces, never rewrites a commit on origin."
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
breaker, step 9, counts as addressed), on a visual change in a repo with a Preview command the
audit ran and no measured visual finding is open (`visual.md`; the visual reviewer's findings and
the stress findings are advisory and never hold), the suite and every other check passed on
this tree (in this run, in the ship run that recorded this head at a stop with the target
unchanged since (`resume.md`), or in the `run-tests` or `diagnose` run that recorded this tree
green, step 5; in a main-only repo the suite is a green full run on this tree), no `SPEC` finding open, no CI readiness row that needs the user, and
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

1. **Nothing reaches a shared branch unchecked as a whole,** and every check is from this run, except a suite reused from `run-tests` or `diagnose` on the same tree
   and, on a resume, a check passed on commits that have not changed (`resume.md`, Reuse on resume).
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
  target are unchanged and the stop was not `moved` (`resume.md`, After the merge, a stopped run).

Several tickets ship one at a time, in blocking order, because each merge moves the target the
next one syncs with.

## Modes

**Branch.** A local ticket branch from the pipeline. The commits exist; `ship` checks, reviews
and merges them.

**Working tree.** Uncommitted changes: read `working-tree.md` now.

## Input gate, per ticket

`gh issue view <n> --json number,title,body,state,labels,parent,blockedBy`, then the timeline.
Skip the ticket and say why when any of these holds:

- No `epf3:` marker; closed; labelled `done`.
- A blocker that is open and not labelled `done`: the ticket was built while it was in flight, and
  its merge waits. A ticket merging ahead of its blocker breaks the order the tickets were cut in.
  This is a stop, not a failure: the report's status is `waiting on #<b>`, naming every such
  blocker, and no step below runs. A `done` blocker is already merged into the target, and the
  ticket's first run here syncs with it (step 2, check 8) before any check or review, so the
  reviewers read the diff on top of the merged blocker.
- An unresolved `divergence` comment.
- Branch mode, pipeline ticket: not `in-progress`; the claim comment names no branch or a branch
  that does not exist in this clone; `.epf3/run-tests/<n>.md` is missing or its status does not start
  with `green` (`green at <sha>`). `parked` and `blocked` do not ship. Standalone tickets
  (`origin=minidiff`, `discovered`, `bug`) have no `run-tests` ledger, and `ship` runs the suite
  itself. A `bug` ticket fixed by `diagnose` has `.epf3/diagnose/<n>.md` instead, which goes to both
  reviewers as evidence.

  A missing `.epf3/run-tests/<n>.md` does not skip a pipeline ticket whose branch adds only recorded
  outputs: `git diff --name-only origin/<target>...<branch>` lists no source file and no test file.
  A source file is anything a build or the suite runs or loads as code or
  configuration: code in any language, scripts, and build, dependency, CI and tool config. A test
  file is anything under the repo's test directories or named as a test. What remains is prose
  and data: result tables, manifests, verdicts, documents. A failed command, or a file whose kind
  is unclear, counts as source. Such a ticket gave `implement-tests` and `run-tests` nothing to
  work on, so it takes the standalone route for the rest of the run: `ship` runs the suite
  itself, a red suite stops it `blocked`, and the ledger lists the changed files the route rests
  on. A `.epf3/run-tests/<n>.md` that exists keeps the rule above.

## Install check

- **`ship-reviewer`** in `.claude/agents/` or `~/.claude/agents/`. Missing: say so and stop, per
  `reviewer-prompt.md`. Never a `general-purpose` reviewer, never a main-thread review.
- **prek**, or pre-commit, on the path. Missing: install prek per `hooks.md`; it is one binary.
- **`guard-git.py`**, run by `guards.py`, wired in `.claude/settings.local.json`, where `setup-skills` writes it, or in
  `.claude/settings.json`, which Claude Code reads too. Missing from both: continue, and the report
  names it as a `setup-skills` gap. `ship` itself never bypasses a hook; the guard is for everyone
  else.
- **`visual-reviewer`**, only on a visual change that runs the audit. Missing: the review is `not
  run` and the report names the install gap; it holds nothing, since its findings are advisory.
- **`ui-tester`**, only on a visual change that runs testers. Missing: the testers line is `not
  run`, naming the gap; it holds nothing.
- **`implementer`** and **`test-author`** only when a fix wave needs them. A missing one stops
  that route, not the run.

## Ledger

`.epf3/ship/<n>.md`, gitignored, one per ticket, beside the review package `.epf3/ship/<n>.diff`, which a
target move rewrites (step 6), keeping the old one as `.epf3/ship/<n>.prev.diff`. Header and line formats
per `../implement/ledger.md`, plus `Target:` and `Mode:`; `Base:` is `origin/<target>` at the start,
and `Status:` takes the report's status. Then the ticket text, verbatim from `gh issue view <n>
--json title,body`, and the spec items it covers, if any: the reviewers read the ticket here and
nowhere else, and stop without it. Then the check results, the hook run, every verification command
with its summary line, the size, the CI readiness table, the reviewed head and patch-id, both review
blocks verbatim, each fix wave numbered with its kind, each fix diff `.epf3/ship/<n>.fix.diff`, each
re-review, the rulings (the breaker's included), the line `Escalation: implementer escalation, ship,
<date>` when the row was used (the record of the once-per-stage limit), the check lines and the
`Checks passed:` line (`resume.md`, Reuse on resume, which holds their formats: a check line is
`Check <name>  ran|reused  <range>`, its result on the verification command's own line, and the
`ran` line carries the date), the `Red run` line of a suite sent back to `run-tests` (step 5), the audit's counts and the `VISUAL REVIEW` block verbatim (`visual.md`), the
commits, the hand-over
(the head, and the stop reasons when the run stopped), the merge SHA, the post-merge build and the
report.

A `Red run` line is `Red run  <kind>  <selected test ids>  ->  <test id>  "<message>" ...`: `<kind>` is
`radius`, `wide` or `full`, the selected test ids belong to a radius run alone (the field is left out
for the other kinds), and each failing test that keeps the suite red is one `<test id>  "<message>"`
pair after the arrow. `run-tests` reads it at its step 4.

If `.epf3/ship/` is not ignored, say so in the report and never stage it. `.gitignore` is not this
skill's to edit.

**Where ship files go.** The ledger and the files beside it (`<n>.diff`, `<n>.prev.diff`,
`<n>.fix.diff`, `<n>.sensors`, `<n>.merge.md`, and the folders `<n>.visual/` and `<n>.testers/`)
are written in the main checkout's `.epf3/ship/`, whatever directory the step runs in. A step often
runs in the ticket's worktree, and a `.epf3/ship/` written there is a folder no later stage reads. Prose in this skill and its branch files names a
file by its short path; a command that writes or reads one by a redirect or a `-F` path sets
`SHIP` first, in the same Bash call, and names it `"$SHIP/<n>.<ext>"`:

```bash
SHIP="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.epf3/ship"
```

The reviewed head is written once, beside its patch-id. The hand-over's head is that same value
when no commit followed the review, and then it points to the `Reviewed:` line; after a later
commit it is a different head and is written. Any step that needs the head reads it from the
hand-over, or from the `Reviewed:` line the hand-over points to.

**Resume.** A ledger on disk means a previous run: read `resume.md` now.

**After the merge.** Whenever `/ship <n>` starts, first `git fetch origin` and look for the ticket's
merge on the target: `git log origin/<target> --merges --format='%H %s' --grep='^Refs: #<n>$'`, or,
for a branch merged some other way, `git merge-base --is-ancestor <head> origin/<target>` with the
head the ledger's hand-over gives (read through its pointer to `Reviewed:` when it has one), which
holds commits the ledger's base lacks. A branch with no commits of its own is an ancestor of its
base and never counts. Merged means skip steps 1 to 12 and run step 13 only, ledger or not; the
merge commit's body carries the criteria evidence. A ledger whose last hand-over records stop
reasons and gives the branch's current head means a run stopped at `ready, awaiting review`: read
`resume.md` now.

## Process

A branch reference named in this skill (`working-tree.md`, `resume.md`, `moved-target.md`,
`deploy-stop.md`, `visual.md`, `testers.md`) that cannot be found is an install gap: stop and report it as one, the way a
missing agent is reported, and do not improvise the branch.

1. **Resolve and check out.** `checks.md` Setup. Branch mode: the ticket's worktree when `git
   worktree list` shows one, otherwise `git worktree add .worktrees/<dir> <branch>` (`<dir>` is
   the branch with each `/` replaced by `-`), then
   its dependencies per `checks.md`, Worktree dependencies. Working-tree mode: read `working-tree.md` now. Record the base.

2. **Git state.** `checks.md` checks 1 to 10, in order, with the repairs and stops written there.
   Behind the target means sync: merge `origin/<target>` in, resolve on the ticket branch, or stop.

3. **Commit the working tree,** when there is one: `working-tree.md`, read now.

4. **Refresh the map.** When `docs/ARCHITECTURE.md` exists, `recon` Refresh over
   `git diff origin/<target>...HEAD`. Its change is committed per `commits.md` Apart rule 6.
   `.epf3/recon/index.md` is regenerated and never committed. No `docs/ARCHITECTURE.md`: skip, and say so.
   This is the refresh `recon` decision 5 put in the pre-commit hook; it runs here, once per
   branch, so the reviewers see it and every commit stays fast.
   A refresh that reports a divergence, a change that contradicts an invariant of the map, is held as
   a divergence (`manage-tickets` divergence quoting the invariant and the changed lines, status
   `held`); ship never edits the map to fit.

5. **Verify, fresh.** All of it, in the checkout, with timeouts, each command and summary line in
   the ledger, each check line saying `ran` or `reused` with its range (`resume.md`, Reuse on
   resume, which a resumed run applies to the checks below except the suite):
   - the hooks over the range, both stages (`checks.md`, Hooks over the range);
   - every commit message in the range (`checks.md`, Commit messages);
   - the stack profile's format check, lint and type check, picked by the detection table in
     `../implement/worker.md` step 3;
   - the suite, sized to the change (The suite, below): a result recorded for this tree is reused,
     else the radius run and the wide run when due, and in a main-only repo the full run before the
     merge;
   - `../implement/unslop-code.md`, One command over the range, run once; it writes its output
     to `.epf3/ship/<n>.sensors`, the file step 6 reads. That output goes into the review package
     (step 6) under `Unslop sensor hits`, unmarked: ship never marks, fixes or judges a hit. No
     hits is `none`. A run that fails prints one `SENSOR RUN FAILED` line, which is recorded there
     as it is; ship judges no sensor output in that case either;
   - the size (`checks.md`, Size);
   - each commit stands alone, for a series (`commits.md`, step 5);
   - on a visual change (`git diff --name-only origin/<target>...HEAD` names a component, markup or
     stylesheet file), the visual audit, after the suite: read `visual.md` now, whatever the repo
     declares. It writes its report and tiles to `.epf3/ship/<n>.visual/`, whatever the
     implementer reported. A diff that is not a visual change has no Visual axis and never opens
     `visual.md`: its Visual line reads `not run: not a visual change`. A visual change in a repo
     whose `## Agent workflow` block has no `Preview command` line reads `not run: no Preview
     command`.

   **No verification run the skill does not name.** Ship, and any orchestrator running it, makes
   the checks above and no other. Forbidden by name: a suite run on an intermediate commit (the
   series check is the type check, or a collect-only run where the repo has none, never a test
   run: `commits.md`, step 5), and a coverage run to prove a criterion. A criterion no named check
   shows is reported unverified, never proven by an extra run. Two suites never run at once,
   whichever skill started them: every suite goes through `epf3-slot`, which makes the second wait.

   The ledger gets a `Checks passed:` line for the head, naming each check above, the suite
   apart, that passed, as soon as the checks of this step have run: a failed check stays off the
   line, and a red suite, or a static failure that goes to a fix wave, does not stop the passed
   ones from being recorded (`resume.md`, Reuse on resume).

   **The suite** costs what the change can break, and a result recorded for this tree is never
   computed again. Each lookup below calls `python3 .claude/skills/run-tests/suite-history.py`
   (`same-tree`, `result` or `covers`) from the repo under test, and every run ship makes is recorded with its
   tree, kind and outcome (Timing record, below). A repo with an integration branch gets no full
   run from ship: a merge into it is not a merge into `main`.

   1. **A recorded green stands for its tree.** A pipeline ticket's `.epf3/run-tests/<n>.md`, or the
      `.epf3/diagnose/<n>.md` of a bug ticket `diagnose` fixed, has the status `green at <sha> tree
      <tree>`. When `suite-history.py same-tree <tree>` prints `yes`, HEAD's tree is that tree by
      the rule `result` and `covers` apply too (the architecture map document aside, which the
      refresh commit of step 4 changes), no radius or wide run is made here: the ledger quotes the
      green line and names the ledger, and the `Suite` line of that ledger stands. `<sha>` is not
      compared, so commits reshaped to the same tree keep the result. That run is the suite source
      for the merge gate, and step 9 still asks whether a green wide run covers the head that
      merges. Every other case takes item 2: a standalone ticket, a green line with no tree, and
      any tree `same-tree` answers `no` for: a target sync that merged new commits or any other
      change of tree, a tree that is missing or malformed (not hex, or a name such as `HEAD` that
      merely resolves), and a command that fails.
   2. **Otherwise the radius run of the ticket's diff against the target, then the wide run when
      due.** The selector, the profile's radius row, the serial run, the radius block and the `all`
      and `none` answers are `../run-tests/SKILL.md` step 4's, with no `existing` rows to add and no
      failing set to carry: `radius.py --base origin/<target> --head HEAD`, its block pasted into the
      ledger verbatim, then the command's summary line. Ask the history for the printed selection
      first: `result --kind radius --selection "<the selected test ids>"` prints `<outcome>  <line>`
      for a result recorded on this tree and that selection, or `none`, and a green or a red is
      reused, not run again. A sync with a moved target adds the radius run of the incoming diff
      and the wide run, which follows whether or not one is due (`checks.md`, Sync with the target);
      the radius run of the ticket's own diff is still made. The wide run comes only after a
      radius run with zero failures, or in place of one that answered `all`, and only when due:
      `covers --at HEAD` prints `yes  <line>` when a green wide
      run recorded on this tree, or on an earlier tree of the branch that only tests and fixtures
      inside test files have changed since (the implementer's, `run-tests`', an earlier check of this
      run), covers it, and the ledger writes `wide  not due, covered by <line>`. `no` runs it once,
      the wide command `../run-tests/SKILL.md` step 4 gives (its `Wide-run command:` line as
      written, else the full command with item 3's plugin check). A sync and a selection of `all`
      skip that question and ask `result --kind wide --at HEAD`: `green` is reused, anything else
      runs the wide run. A wide result recorded red is never reused, whichever lookup finds it,
      because the suite history does not tell a pre-existing red from a real one: `run-tests`
      records a wide run whose only failures are pre-existing as red for its tree and calls the
      ticket green on it, so ship runs the wide run again before the merge (step 9) and judges that
      run's failures itself (Pre-existing failures, below). A recorded green is reused, and so is a
      recorded red radius result. A main-only repo makes no wide run: item 3.
   3. **The full run, in a main-only repo only.** Every merge there is a merge into `main`, so the
      merge needs a green full run on the tree, in place of the wide run, and never a wide-run
      green. It runs once, on the head that merges (step 9): a sync or a re-check on the way runs
      its radius run and leaves the wide run to it, and a green `run-tests` result does not stand in
      for it (item 1 spares the radius and wide runs, not this). `result --kind full --at HEAD`
      prints `green`, which is reused, or `red` or `none`, which runs it (a recorded red is not
      reused, as for the wide run it replaces) with the same full command `run-tests` uses
      (`../run-tests/SKILL.md`, step 4, The wide command, and whether it goes parallel): through `epf3-slot`, parallel under the same conditions
      (a jest or vitest runner hidden behind a Makefile target or script runs unchanged, with `runner could not be read` in the ledger), by the
      `implement-tests` stack profile's full run rows. For pytest, the xdist check runs once
      through the full command's own runner prefix, the full command as it stands after the fix wave,
      and its result goes to this ledger as `plugin check  pytest-xdist  available | not available
      (<command>[; <error line>])`, the error line present when the check itself errored, which reads as not available. Every later run of this ship run that is the full command reuses it.

   **Timing record.** Each wide or full run ship makes records itself as `../run-tests/SKILL.md`
   step 4 says (the 25 slowest tests to this ledger, then `python3 .claude/skills/run-tests/suite-history.py record` with
   this ticket, the head's sha, the worker count the run actually got, read as `../run-tests/SKILL.md` says, and `--kind wide|full --outcome green|red`), and its `Suite` line goes in this
   ledger. A radius run records the same way with `--kind radius --selection "<the selected test
   ids>"` and copies no `Suite` line. A suite that stands on a recorded green makes no run and carries that run's `Suite`
   line from `.epf3/run-tests/<n>.md` or `.epf3/diagnose/<n>.md`; a wide or full run after a fix wave carries its own, which replaces that
   one. The line is a report line only: it never fails, holds or sends back a ticket. A summary that cannot
   be read, a crash included, is `timing unparsed` and changes nothing else; a parallel run that is green
   only through parallel-unsafe tests records the parallel run's wall time alone, not the serial rerun's.

   **Serial rerun.** A parallel full run (or wide run) of ship's own with failures gets `../run-tests/SKILL.md`
   step 4's Serial rerun paragraph, unchanged, writing to this ledger: each test that passes
   serially is a parallel-unsafe test, recorded as a `HARNESS` verdict here and named in ship's
   report, and it does not fail the ticket. Only a failure still failing on the rerun, or a rerun
   that itself crashes, makes the suite red. A parallel run with zero failures has no rerun. The
   same applies to step 9's run on HEAD.

   **Pre-existing failures.** A wide run of ship's own, or the full run that takes its place in a
   main-only repo, judges its failures by `run-tests`' rule (`../run-tests/SKILL.md` step 4): a
   failure outside the ticket's radius that also fails on the ticket's base is pre-existing, and
   pre-existing failures do not make the suite red. The run is still recorded `--outcome red` for
   its tree (Timing record), the ledger names the test ids and writes `green stands on pre-existing
   failures only`, the report's `Pre-existing` row lists them, and the suite does not hold the
   merge. Any other failure, after the serial rerun, stays red.

   A red radius, wide or full run (after the serial rerun, and for a wide or full run once the
   pre-existing failures are set aside) stops here, and the ticket stays `in-progress`. A pipeline ticket goes back:
   the status is `back to run-tests`. The red run is recorded in the suite history for HEAD's tree
   with its kind and `--outcome red` (Timing record), and a `Red run` line in this ledger names that
   kind, the selection of a radius run, and every failing test with its message: `run-tests` takes
   that result as its next round and runs no suite (`../run-tests/SKILL.md`, step 4), and its green
   carries on into ship, which resumes (`resume.md`, Reuse on resume). `run-tests` starts at once,
   with no user command. The run that called ship starts it (`run-tests` carrying on into ship, or the
   ticket orchestrator, which `/implement epic` and one-shot's build stage run). A `/ship <n>` typed by
   hand starts it itself, the way `../run-tests/SKILL.md` step 12 carries on into ship: after this report, read
   `../run-tests/SKILL.md` and follow it as `/run-tests <n>`, in this run, as its own skill with its own ledger
   and four-round cap, never running its steps inline here. Only `run-tests`' breaker ends that loop.
   A standalone ticket has no `run-tests` ledger, which cannot take it:
   the report is `blocked`, names the failing tests, and says `Next: fix the failing suite on
   <branch>, then /ship <n>`. A hooks,
   format, lint or type failure in the diff is a `CODE` finding for the first fix wave; a first
   wave carrying only such failures is a static fix wave (step 8).

6. **Review.** Write the package, then dispatch both axes at once per `reviewer-prompt.md`, and the
   visual reviewer with them when the audit ran (`visual.md`), and, once per ticket, the testers
   (`testers.md`):

   ```bash
   SHIP="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.epf3/ship"
   { git log --oneline origin/<target>..HEAD; echo; git diff --stat origin/<target>...HEAD; echo;
     git diff -U10 origin/<target>...HEAD; echo; echo '## Unslop sensor hits'; cat "$SHIP/<n>.sensors"; } > "$SHIP/<n>.diff"
   ```

   `.epf3/ship/<n>.sensors` is the ticket's one sensor file, overwritten by every run: step 5's sensor
   output, or `none`, or the `SENSOR RUN FAILED` line.

   Every block goes to the ledger verbatim and the two axes' to the report side by side, never merged or re-ranked.
   The ledger also takes the head they reviewed and the patch-id of the ticket's own diff, one of
   each for the branch:

   ```bash
   echo "Reviewed: $(git rev-parse --short HEAD)"
   echo "Reviewed patch-id: $(git diff -U0 origin/<target>...HEAD | git patch-id --stable | cut -d' ' -f1)"
   ```

   **When the target moved** since the review, read `moved-target.md` now.

   **A later run** with a `Reviewed:` head in the ledger from an earlier run: read `resume.md` now.

7. **Act on the findings: the first review fix wave.** Before acting on a blocking finding, open
   what it cites: the
   existing helper, the sibling, the profile rule, the spec line. A finding whose evidence does not
   hold is dismissed with `Ruling: <what> - <why> - <cost if wrong>`. A reviewer's output is a
   hypothesis until its citation is read. Then route every surviving finding:
   - `CODE`: one `implementer` dispatch with all of them as its `Findings` block, on the ticket
     branch, per its fix-round contract. Hash the test files first and check them after, as
     `run-tests` step 7 does.
   - `TEST`: one `test-author` dispatch with the findings appended to its ledger, as `run-tests`
     routes `TEST`, after the bundle entries for the source files changed since the ledger's
     `Bundle at:` commit (whatever the change came from) are refreshed per
     `../implement-tests/surface-bundle.md` (Refreshing it after a code change).
   - `SPEC`: `manage-tickets` divergence quoting both readings. It parks, and the ticket does not
     merge while it is open.
   - `SHAPE`: the commits are reshaped per `commits.md`; none is on origin before the merge.
   - Advisory: into the report. The visual reviewer's findings are all advisory: no wave, no
     re-review. A measured audit finding is `CODE`, and rides a static fix wave (`visual.md`).
     Pre-existing inside the ticket's covered spec items: a `CODE`
     finding, fixed in the wave as a typed commit on this ticket. Pre-existing outside them: a
     `Noticed` line (`manage-tickets`, Discovered work), and left alone; never a ticket.

   This is the first review fix wave: a fix wave that carries reviewer findings. All of it goes out
   together. Its `implementer` dispatch names no model: the pin is Sonnet. A fix-wave implementer
   that returns `blocked` is handled per `../implement/escalation.md`. The
   ledger numbers every fix wave and its kind: `Fix wave <k>: review | static`.

8. **Re-check, re-review, and the waves after the first.** After each fix wave:

   - **Re-check.** The radius run of the reviewed head to HEAD, then the wide run when due, as
     step 5 gives both: `radius.py --base <reviewed head> --head HEAD`, the head of the ledger's
     `Reviewed:` line. A fix wave that changed only tests and fixtures inside test files is covered
     by its radius run: `covers` answers `yes`, and no wide run is made. One that changed a source
     module, configuration, a data file, a conftest or a test helper module gets the wide run too,
     once, after a green radius run. After a target sync the re-check adds the incoming diff's radius
     run and the wide run (`checks.md`, Sync with the target). In a main-only repo it is the radius
     run alone: the full run waits for the head that merges (step 9). The hooks over
     `<reviewed sha>..HEAD`, the commit messages of the new commits,
     the format check, lint and type check over the files changed in that range, the visual audit
     again whenever the Visual axis ran, whichever files the range touches, and the size
     over the whole branch. The unslop command over that range runs when the re-review's fix diff
     is written (`reviewer-prompt.md`, Re-review), which carries its hits, unmarked as in step 5; a
     static fix wave has no re-review to read them, and ship judges none itself. Each check of this
     re-check that passes is written to a `Checks passed:` line for the new head, as step 5 does
     (`resume.md`, Reuse on resume), so a later resume does not run it again. Code that was
     checked and has not changed is not checked again. A red suite goes to `run-tests`, or for a
     standalone ticket stops `blocked` as in step 5.
   - **Static failures.** A hooks, format, lint or type failure in the re-check, or a measured
     visual finding, is a `CODE` finding. After a review fix wave it waits for that wave's re-review. If a second review fix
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
     fix wave: its dispatch is the escalation per `../implement/escalation.md`,
     when the row is unused in this stage; otherwise it runs on the pin. There is no
     third review fix wave.
   - **The cap.** Five fix waves in all, review and static together. A static failure still open
     when the five are spent goes to step 9.

9. **The breaker.** After the last re-review, each blocking finding still open (`not addressed`
   or `disputed`, or raised new by that re-review inside the last fix range) is decided by its axis:
   - **Spec axis**, or any open `SPEC` finding: held. The finding is parked as a divergence, or
     as a ticket the user approves. A wrong call here would mark a ticket `done` with
     a criterion it does not meet, so a person decides.
   - **A Standards `Bugs` finding** (it names the input that triggers it): held, as a Spec finding
     is. A ruling never merges a known bug.
   - **Standards axis**, any other finding: `ship` rules on it, `Ruling: <what> - <why> - <cost if wrong>`, files
     nothing, and lists it under `Review first` in the report and
     in the merge message. It counts as addressed for the merge gate: a wrong Standards call is
     one revert away.
   - **A static failure**, a measured visual finding included, still open after five fix waves:
     held, and the report names the check.

   When anything holds, there is no merge: the branch stays local and is not pushed, the ticket
   gets a `blocked` comment naming what is parked, and the status is `held`. A later `/ship <n>`,
   after the user resolves it, reviews the change since, per step 6, A later run (`resume.md`).

   When nothing holds, the head that merges has its suite result before the merge, because this is
   the tree that merges and this run is the last check before a merge nobody asked for. In a repo
   with an integration branch that is a green wide run covering HEAD: `covers --at HEAD` prints
   `yes` and nothing runs, or `no`, because a source module, configuration, a data file, a conftest
   or a test helper module changed since the last green wide run or because the only wide result
   recorded is red (step 5, item 2), and the wide run runs now. In a main-only repo it is a green
   full run on HEAD (step 5, item 3), the one full run of this ship run. A green result already
   recorded on HEAD's tree, in this run or before, is not run again. A red suite goes to `run-tests`, or for
   a standalone ticket stops `blocked`, as in step 5; a run whose only failures are pre-existing is
   not red, and merges with those failures on the report's `Pre-existing` row.

10. **CI readiness.** `checks.md`, CI readiness: what the merge, a push of the target, will trigger,
    every step of those pipelines that can run here, and the deploy readiness table. A row that
    needs the user fails the merge gate: the status is `held`, with the step named, and `merge`
    does not pass it, because the step has to be done first. A deploy step that a push of `main`
    triggers is a deploy stop (`checks.md`, Deploy stop); one that a push of `development`
    triggers is not.

11. **Hand over.** Nothing is pushed: the ticket branch stays on this machine
    (`../manage-tickets/github.md`, Branch flow). Write the merge message to
    `"$SHIP/<n>.merge.md"`, with a quoted heredoc. Its subject is
    `Merge branch '<branch>' into <target>`. Its body is what a PR body would have been: the agent
    line `> *AI agent: ship | <KEY or #n> | <branch>*`, what the change is in plain words, each
    acceptance criterion with the command that showed it, both review statuses and the rulings,
    a `Review first` section listing each Standards finding overruled at the breaker with its
    ruling (so it stays in the target's history after the ledger is gone), what could not run
    here, the latest `Suite` line (the growth line of the step 5 timing record), and the deploy steps left for the user. `Refs: #<n>` is the last
    line, never `Closes`: the commits carry it, and it fires only on the default branch. Then
    `checks.md`, Before the merge. The hand-over takes the head (Ledger, above).

12. **Merge on the gate, or stop.** The merge gate holds (see the intro) and:
    - a deploy stop applies and the user has not said `merge`, or the user gave `ready`: do not
      merge, and read `deploy-stop.md` now.
    - otherwise: merge and push with `merge.py`, beside this file, in one call. It merges in a
      detached worktree at the target, so no checkout is disturbed, and writes that worktree's
      `Worktree: merge` line to the ledger:

    ```bash
    python3 <this skill's directory>/merge.py <n> <branch> <target>
    ```

    It prints the merge SHA. Exit 3: the push was refused because the target moved. Exit 1: anything
    else, nothing pushed; resolve what git printed.

    Never squash, never rebase, never fast-forward: one merge commit per ticket is its revert
    handle. On exit 3 read `moved-target.md` now. Once pushed, step 13
    in this run.

13. **After the merge** (the after-merge run, started by the After the merge paragraph above). `git fetch origin`, then
    `git merge-base --is-ancestor <head> origin/<target>`, the head read from the hand-over (Ledger,
    above): the branch's head must be on the target, or stop. Then `checks.md`, After the merge: the
    build the merge triggered, read to its result. `manage-tickets` done, ticking each criterion
    with the evidence in the merge commit's body, as one Bash call. Then the local cleanup, by
    `../setup-skills/cleanup-policy.md`, one Bash call too, under the prelude of
    `manage-tickets/github.md`, One call per operation, with `cleanup` as its name and a one-line
    summary. Each item is skipped when absent, never `--force` and never `-D`. A worktree is found
    by what it holds, never by its folder name: every worktree git lists on the branch (a diagnosis
    worktree switched to the branch included), and the merge worktree, which holds none, by the
    path the ledger recorded when it was made. A worktree is removed only when it is clean and no
    live session works in it (`sweep.py live` answers `free`). A refusal, whether the policy's or
    git's (a live session, a dirty or locked worktree, a branch `git branch -d` will not delete),
    is no error: it goes on the `left` list, the rest of the cleanup runs, and the call prints the
    list. The prelude's `ERR` trap would end the call at a bare refusal, so each command that can
    refuse is tested. The ticket's derived ship files, its visual folder included, go here and its ledgers stay:

    ```bash
    SHIP="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.epf3/ship"
    left=
    drop_worktree() {
      [ -d "${1}" ] || return 0
      if [ "$(python3 .claude/skills/setup-skills/hooks/sweep.py live "${1}")" != free ]; then
        left="$left worktree ${1} (a live session, or the process table is unreadable);"
      elif ! msg=$(git worktree remove "${1}" 2>&1); then
        left="$left worktree ${1} (${msg//$'\n'/ });"
      fi
    }
    while IFS= read -r wt; do drop_worktree "$wt"; done < <(
      git worktree list --porcelain | awk -v ref=refs/heads/<branch> \
        '/^worktree /{n++; p=substr($(0), 10)} n > 1 && $(0) == "branch " ref {print p}')
    if [ "$(git branch --show-current)" = <branch> ]; then   # working-tree mode
      git switch <target>; git merge --ff-only origin/<target>
    fi
    merge_wt=$(sed -n 's/^Worktree: merge //p' "$SHIP/<n>.md" | tail -n 1)
    if git show-ref -q --verify refs/heads/<branch> && [ -d "$merge_wt" ]; then   # its HEAD holds the merge
      if ! msg=$(git -C "$merge_wt" branch -d <branch> 2>&1); then
        left="$left branch <branch> kept (${msg//$'\n'/ });"
      fi
    fi
    drop_worktree "$merge_wt"
    if git ls-remote --exit-code --heads origin <branch> >/dev/null; then   # pushed before check 6
      git push origin --delete <branch>
    fi
    rm -f "$SHIP/<n>.diff" "$SHIP/<n>.prev.diff" "$SHIP/<n>.fix.diff" "$SHIP/<n>.sensors" "$SHIP/<n>.merge.md"
    rm -rf "$SHIP/<n>.visual"
    echo "cleanup: left in place:${left:- nothing}"
    ```

    An open PR for a branch pushed before this rule is closed with a comment naming the merge SHA.

14. **Report.** Below. Then stop. Every run ends with the report block, whatever stopped it: a
    merge, a hold, a deploy stop, a `ready` stop, a ticket sent back to `run-tests`, a skipped
    ticket. Never end on prose in its place. No list of unlikely risks goes in the report
    or after it: a real defect is fixed or named where the block has a row for it, and a
    speculative one is left out.

## Report

```
SHIPPED #<n>  <KEY> · <title>

  Status     done after merge | ready, awaiting review | held | blocked | back to run-tests | waiting on #<b>
  Stopped    merge triggers a deploy: <pipeline and step> | ready, as asked | target kept moving   (ready only)
  Branch     <branch> (local) -> <target>. head <sha>. merge <sha> | not merged yet
  Revert     git revert -m 1 <merge sha>   (merged only)
  Not undone  <what the revert leaves behind: migrated or written data, a published package, a changed external service>
             (merged only, and only when the change touched data or something outside the repo; otherwise no such row)
  Commits    <k>: <sha> <subject> ...  (<k> made by ship)
  Git        branch ok; local only; synced by merging <target> at <sha> | already level; tags none
  Messages   <k> checked, pass | <sha> <what>, reworded
  Hooks      prek over the range, both stages: pass | <hook>: <what>
  Verified   <command>  ->  <summary line>   (this run | reused from .epf3/run-tests/<n>.md or .epf3/diagnose/<n>.md, green at <sha> tree <tree> | recorded on this tree: <history line>)
  Suite      <the latest `Suite` line: run-tests' when the suite is reused, this run's otherwise>
  Parallel-unsafe  <test id> ... or none   (rerun serially and passed: HARNESS, reported only)
  Pre-existing  <test id> ... outside the ticket's radius, failing on its base: the suite is green on them alone | none
  Size       <a> added, <d> deleted, <f> files; budget 500 and 10: within | over: <reason>
  Map        docs/ARCHITECTURE.md refreshed in <sha> | unchanged | no map
  Reviewed   whole branch | change since <sha>, <k> lines | target moved, ticket diff unchanged (patch-id) | target moved, ticket diff changed: scoped | <reason it fell back to whole branch>
  Standards  approved | <k> blocking, <k> advisory | not run
  Spec       approved | <k> blocking, <k> advisory | not run
  Visual     audit <k> findings, <e> exceptions | review <k> advisory | not run: <reason>
             (<reason>: `not a visual change`, `no Preview command`, or what the audit said when a declared preview failed)
             Testers: <k> broke, <k> confusing | not run: <reason>, then the Broke and Confusing lists (`testers.md`; only when the audit ran)
  Visual notes  <stress finding> ... | none   (`visual.md`; advisory, nothing is held for them)
  Fix waves  <k> review, <k> static (cap 2 and 5). CODE <k>  TEST <k>  SPEC <k>  SHAPE <k>  dismissed <k>  ->  re-review: <k> addressed, <k> ruled, <k> parked
  Review first  <Standards finding> - <ruling> ... | none
  CI         triggers <pipelines>. ran here: <steps>. not run here: <steps>
  Deploy     env to add: <names> | none. manual steps: <steps> | none
  Build      <job> #<b> <result> on <sha> | no pipeline | not reachable
  Cleanup    <worktrees and branches removed> | left in place: <worktree path or branch, and why> ...   (merged only)
  Rulings    <k>, in the ledger
  Filed      #<m> <kind> <title> ... | none
  Gaps       <hooks not installed | guard not wired | .epf3/ship/ not ignored> | none
  Ledger     .epf3/ship/<n>.md

Review     git diff origin/<target>...<branch>   (or .epf3/ship/<n>.diff, or the merge commit once merged)
Merging    ready only: say merge or run /ship <n> merge (a ready stop also merges on /ship <n>).
           Merging deploys: <what the pipeline deploys from <target> | nothing>.

Next: <none, merged | devops promotes development to main | review the branch, then /ship <n> merge | resolve #<n> | fix the failing suite on <branch>, then /ship <n> (standalone) | /ship <n> once #<b> is merged>
```

The report ends with the one that applies. `back to run-tests` ends with no `Next:` line: `run-tests`
starts at once (step 5).

`Not undone` comes from the diff and the ledgers: a migration, a data write, a call that changes an
outside service, a published artefact, a setting on a host. A change with none of these prints no
`Not undone` row and no text about it.

`ready, awaiting review` needs the merge gate to hold and a deploy stop, a `ready` word or a
`moved` stop to stop the merge. Never with a parked finding. `done after merge` needs the merge
gate to have held, the merge SHA on `origin/<target>` and the done comment written. A merge gate
that fails ends `held`, `blocked` or `back to run-tests`, never merged.

## Formatting rules

- **Paths yes** in the ledger, the report and the merge message. **Paths never** in ticket comments.
- **No code bodies** in the ledger, the report or a payload. Signatures, commands and SHAs are fine.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is the
  one exception.
