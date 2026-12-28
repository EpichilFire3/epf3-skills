---
name: run-tests
description: "Run the test suite for implemented and tested GitHub tickets and loop it to green. Runs the test-unslop pass and the suite itself (each round the radius run of what changed, the wide run once and only when due), groups failures into independent domains, has the `test-triager` agent triage each failure against the spec into CODE, TEST, SPEC, HARNESS or FLAKY, routes code fixes to the implementer and test fixes to the test-author, hashes every test file before a code fix, and stops after four rounds or two rounds without progress. Never edits, never trusts a worker's report, never retries a flake away. A green ticket carries on into ship in the same run, and a ticket ship sends back with a red suite comes straight back here, taking ship's red result as its round."
disable-model-invocation: true
---

# Run tests

A ticket branch with an implementation and a black-box suite comes in. A green branch, or a
branch with every remaining failure adjudicated and written down, goes out. The spec decides
every disagreement between a test and the code; this skill's discretion is only in reading the
spec correctly, and every ruling it makes says which spec line it rests on.

It asks nothing. It fixes nothing in its own context. It runs the tests itself, every round,
and pastes the runner's summary line into the ledger, because a worker's "all green" is a
claim and the runner's output is evidence.

Every `gh` command, label, marker and branch rule is in `../manage-tickets/github.md`. Every
ticket write goes through `../manage-tickets/SKILL.md`. Read both once per session before the
first write.

## Goals

1. **Every failure is routed to the side the spec says is wrong**, with the spec line quoted,
   and the fix lands on that side only.
2. **No test is weakened to pass.** Test files are hashed before every code fix; a changed
   hash fails the round whatever the suite's colour.
3. **The loop terminates.** Four rounds per ticket, escalation for a failure that persisted, an early stop when
   two rounds leave the same failing set, and a breaker that writes each open failure down
   with a ruling instead of dispatching again.
4. **Independent failures are fixed in parallel; related ones together.** One triage per
   domain, one fix dispatch per side per domain, and never two workers on the same file.
5. **A fresh session can pick the ticket up** from the ledger and `git log`.

## Non-goals

- **Not a test author.** `TEST` and `HARNESS` fixes are a `test-author` dispatch with a
  findings block. The orchestrator never opens a test file to edit it.
- **Not an implementer.** `CODE` fixes are an `implementer` dispatch with a findings block.
- **Not a merger.** It commits locally and reports; it merges nothing itself. On `green` it
  carries on into `ship` in the same run (step 12); `ship` reviews the branch, merges it when its
  merge gate holds, and writes the done comment.
- **Not a spec editor.** A `SPEC` verdict is a divergence on the ticket, and the user
  resolves it with an addendum or a superseding spec.
- **Not a flake hunter.** A test that flips is bucketed by which side is non-deterministic
  and routed. It is never re-run until green.

## Input

`/run-tests <n>`, `/run-tests <n> <m> ...`, or `/run-tests epic <e>` for every ticket of the
epic whose branch carries both an implementation and a `test(` commit with `Refs: #<n>`.
Ticket numbers on the checkout's repo, and nothing else. Never the conversation.

## Input gate, per ticket

`gh issue view <n>` and the timeline, then `git log origin/<integration>..<branch>`.
Skip the ticket and say why when any of these holds:

- No `epf3:ticket` marker; closed; labelled `done`.
- Not `in-progress`, or the claim comment names no branch, or the branch does not exist in this clone.
- The branch has no `test(` commit with `Refs: #<n>` and no `--without-suite` was given. The
  suite does not exist; `implement-tests` is next, not this.
- `.epf3/implement-tests/<n>.md` is absent and cannot be rebuilt from the branch. The triage needs
  the narrowed spec and the bundle; say so and run `implement-tests` first.

`--without-suite` runs the repo's existing tests on the branch with the same loop; the
`TEST` bucket then routes to the author with the existing test as the finding.

## Install check

Before the first dispatch: `implementer` and `test-author` in `.claude/agents/`, the
`implement-tests` skill linked at `.claude/skills/implement-tests/` (its `hooks/` holds the
three scripts `guards.py` and the test-author's frontmatter run), the repo folder trusted by Claude Code (otherwise it skips those hooks), and `test-triager` in `.claude/agents/`. Missing pieces are named and the run stops before the first
round. Never fall back to `general-purpose` for any of the three roles: the implementer's
no-test-edit hook, the author's blindness and the triager's read-only tool list are the
mechanisms this loop is built on.

## Ledger

`.epf3/run-tests/<n>.md`, gitignored, one per ticket. Every file the run writes into `.epf3/run-tests/` (this
ledger, the worker count, the timing files) is written and read by absolute path in the main checkout,
`<main>/.epf3/run-tests/<n>.md`, `<main>` being `dirname "$(git rev-parse --path-format=absolute
--git-common-dir)"`, never by a path relative to the cwd, which for a test run is the ticket's worktree.
Header and line formats per
`../implement/ledger.md`, plus `Profile:` and `Tests ledger:` (the `implement-tests` ledger path).
A ledger that ends green reads `Status: green at <sha> tree <tree>` (step 4). Then one block per
round in the grammar below, and the report. The `implement-tests` ledger is
appended to, never rewritten:
every round's findings for the author go there under `## Round <k>`, because that ledger is
the one file the author may read.

```
ROUND <k>/4  <model>  base <sha>  head <sha>
  ship red   <the history script's `result` line, verbatim>  ->  <n> failing, from .epf3/ship/<n>.md   only for a round that takes ship's red result, in place of the radius and wide rows
  radius     <the radius block, verbatim: base and head, each changed file with its rule and the tests it selected, the always-run tests added, the selection, the command>
             <round 1 only: the tests cited on the matrix's `existing` rows, added>
             <the command's summary line, verbatim>   none when the selection is none or all
  wide       <command>  ->  <summary line verbatim> | not due, covered by <the covering run's recorded line> | not run: the radius run is red
  plugin check  pytest-xdist  available | not available  (<command>[; <error line if the check errored>])
  runner     runner could not be read  (<command>)   only for a jest or vitest wide command that is the full command behind a Makefile target or script
  slowest    the 25 slowest tests of the wide run (pytest `--durations=25`; jest or vitest the 25 slowest test files)
  suite      <the history script's line for the wide run, verbatim>   only when the wide run ran
  new-test   <the history script's New-test time line, verbatim | New-test time  unparsed, when round 1 selected all>   once per run, from the first radius run
  serial rerun  <test id>  passed -> parallel-unsafe, HARNESS | failed -> triage   only after a parallel wide run with failures
  test-unslop  clean | <n> findings: <file:line label> ...
  hashes     <n> test files recorded
  domains    <name> (<k> tests) ...
  triage     <test id>  <bucket>  L<level>  "<quoted line>"
  dispatch   <role> <domain>  ->  <status>  <sha or none>
  hash check ok | CHANGED <file>: round failed
  result     <n> failing -> <m> failing; set unchanged: yes | no
Ruling: <what> - <why> - <cost if wrong>
```

**Resume.** A ledger on disk means a previous run: read `resume.md` now.

## Process

A branch reference named in this skill (`resume.md`, `escalation.md`) that cannot be found is an
install gap: stop and report it as one, the way a missing agent is reported, and do not improvise
the branch.

1. **Check out the branch** as `implement-tests` does: an existing worktree if there is one,
   else `git worktree add .worktrees/<dir> <branch>` after `git fetch origin`, `<dir>` being the
   branch with each `/` replaced by `-`. `git pull
   --ff-only` in an existing worktree. Record the head as the base. A new worktree gets its
   dependencies per `../ship/checks.md`, Worktree dependencies.

2. **Read** the `.epf3/implement-tests/<n>.md` ledger: the ticket, the narrowed spec, the bundle,
   the matrix. Do not re-narrow the spec. Load `../implement-tests/profiles/core.md` and the
   stack profile the ledger header names, for the commands.

3. **Sensors.** `unslop-tests.md`, next to this file, over every test file on the branch that
   differs from `origin/<integration>`. Findings are `TEST` verdicts with the sensor as the
   authority; they are dispatched with the round's other `TEST` findings, and the round's run
   still happens, because a suite with a `.only` in it tells you nothing about the rest.

4. **Run**, in the checkout, with a timeout, serially: the radius run of what changed, then, when it
   is green and the wide run is due, the wide run once. Never the full run: that belongs to a merge
   into main (`devops` Release, a main-only `ship`), not to a round.

   **Ship's red result, when `ship` sent the ticket back.** A `.epf3/ship/<n>.md` whose status reads
   `back to run-tests` holds a suite that `ship` found red after its serial rerun and recorded for its
   tree. This round makes no radius run and no wide run: that result is its run. Read it from the repo
   under test with `python3 .claude/skills/run-tests/suite-history.py result --kind <kind>`
   (`--selection "<the selected test ids>"` for a radius run), the kind and selection being those of the
   ship ledger's `Red run` line.
   `red  <line>` is the result for HEAD's tree: copy the line into the round's `ship red` row, and the
   failing tests with their messages, which the `Red run` line lists, are the round's failing set. Nothing
   of it runs again before triage, a flaky test included: step 6's `FLAKY` verdict covers it. The round is
   numbered on from this ledger's last round under the same four-round cap. A ledger already at round 4
   still sends the result to triage (steps 5 and 6): a `FLAKY` verdict routes as usual (step 7), and any
   other verdict goes to step 9's breaker with no further fix round, so the cap holds. A lookup that prints anything but `red`,
   or a `Red run` line that lists no failing test, takes no result, and the round runs as any round does,
   below.

   **The radius run.** Round 1 runs the radius of the ticket's diff, `origin/<integration>` to HEAD,
   plus the tests cited on the matrix's `existing` rows. A later round runs the radius of the previous
   round's head (the `head` of its `ROUND` line) to the current head, plus the previous round's
   failing set: every test its radius run and its wide run left failing, which includes the tests the
   last wide run kept (below). The selector decides, never judgement:
   - pytest, jest and vitest: `python3 .claude/skills/run-tests/radius.py --base <rev> --head HEAD [--failing <test
     id>...]`, from the repo under test. It prints the radius block and reads the repo's `Always-run
     tests:` line itself. In a jest or vitest repo the block's `Command` is the runner's own related-test
     command, and a change to the runner's configuration, the TypeScript configuration, the package
     manifest, the lockfile or a setup file selects all. Paste the block verbatim into the ledger, add the
     `existing` tests (round 1) to the selection (for jest or vitest, their files to the command's file
     list) and list them in the block as added, and run the profile's radius row: over that selection for
     pytest, the printed command for jest or vitest.
   - any other stack, or none: there is no selector, so the radius is all.
   `Selection  all` is the wide run: no radius run is made, and the wide run below takes its place,
   whatever the history holds, its failures the round's failing set. `Selection  none`, with no `existing` tests to add, runs
   nothing and counts as zero failures.
   Paste the radius run's summary line into the ledger. A red radius run is the round's failing set;
   the wide run waits for a round whose radius run is green, because it finds out about the whole
   tree, not about a failure already in hand.

   **The wide run, when due.** Only after a radius run with zero failures, or in place of one. A
   selection of all always runs the wide run once, with the profile's wide-run row, and never asks
   `covers`: no radius run was made, so a tree changed only in test files since a green wide run would
   otherwise run no test and read green. After a radius run, whether it is due is the history's answer,
   never judgement: `python3 .claude/skills/run-tests/suite-history.py covers`, from
   the repo under test. `yes  <line>` means a green wide run on record covers this tree, because only
   tests and fixtures inside test files have changed since it (the implementer's wide run, an earlier
   round's): no wide run runs, and the ledger writes `wide  not due, covered by <that line>`. `no` means
   a source module, configuration, a data file, a conftest or a test helper module changed since the
   last green wide run, or none is on record: run it once, with the profile's wide-run row, and paste its
   summary line.

   **New-test time, from the first radius run.** The radius run also reports per-test durations (pytest
   `--durations=0` added; jest or vitest `--json --outputFile=<main>/.epf3/run-tests/<n>.radius.json` added, vitest
   with `--reporter=default --reporter=json`), which change neither what it selects nor that it is serial.
   Round 1's radius run is the first, and the only one that selects every test file the ticket added; a
   later round selects only what a fix reached. Whatever that run's result, take the ticket's own test
   files, the test files this ticket's `test(` commits added, that is, the files that differ from
   `origin/<integration>` and are not cited on an `existing` row or written for another ticket (a repair
   of such a test does not make it an own file), and run
   `python3 .claude/skills/run-tests/suite-history.py newtime (--durations <saved text> | --json
   <main>/.epf3/run-tests/<n>.radius.json) --files <those files>`. Only tests in those files count: tests cited on
   `existing` rows and tests the last wide run kept, which the run also selects, never do. Copy the `New-test time` line verbatim into the ledger and
   the report beside the `Suite` line. Never sum durations yourself. Nothing fails on it: a large
   new-test time rules the round exactly as a small one does. A round 1 that selected all made no radius
   run, so no new-test time is parsed from it: the New-test line reads `New-test time  unparsed`. The rule above
   applies when round 1 made a radius run.

   **The wide command, and whether it goes parallel.** Radius runs are always serial. The wide
   command is the wide run row of the Commands table in `../implement-tests/profiles/python-pytest.md`
   for a pytest repo or `typescript-jest.md` for a jest or vitest repo, read for that table alone
   whether or not the detection table loaded that profile, so a core-only run takes it too: the repo's
   `Wide-run command:` line, run as written behind `epf3-slot --`, no slots declared and no flag
   appended, so serial, with no plugin check, no serial rerun and no `runner could not be read` line;
   with no such line, the full command, which is the full run row of the same table:
   - jest or vitest: parallel, no plugin check, unless the full command hides its runner behind a
     Makefile target or a script: then it runs unchanged through `epf3-slot --`, no worker cap, no extra
     slots, and the ledger says `runner could not be read` (the profile's paragraph under the Commands table).
   - pytest: run the profile's xdist check once per run-tests run, before the first wide run that is the full command,
     and write `plugin check  pytest-xdist  available | not available  (<command>[; <error line>])` to this
     ticket's ledger, with the check's error line when the check itself errored, which reads as not available. Available: the profile's parallel row. Not available: its serial row. Every
     later such run in the same run-tests run reads that line and does not check again.
   - any other stack, or none: serial, as before.
   A core-only run, with no stack profile, names `epf3-slot --` before whatever whole-suite command it uses.
   `ship` uses this same full command and runs the check itself (`../ship/SKILL.md`, step 5).

   **Timing record, after every radius run and wide run.** Whatever the run's result, and never changing it:
   - A very slow test is a defect: the report names each one the run shows, with its time, under
     `Noticed`. It never changes the round's outcome.
   - The 25 slowest tests of a wide run go to the ledger's `slowest` line. pytest: add `--durations=25` to the full
     command (when its runner can be read) and copy the runner's slowest-durations block. jest: add `--json
     --outputFile=<main>/.epf3/run-tests/<n>.times.json` (when its runner can be read). vitest: add
     `--reporter=default --reporter=json --outputFile=<main>/.epf3/run-tests/<n>.times.json`, which keeps the
     `Duration` line on the terminal. For jest or vitest take
     `python3 .claude/skills/run-tests/suite-history.py slowest --json <main>/.epf3/run-tests/<n>.times.json`.
     A runner that could not be read, and a `Wide-run command:` that runs as written, have no such block, and the line says so.
   - The runner's summary text (its last lines, saved to a scratch file) goes to the history script with the
     worker count the run actually got (the wrapper sets `$EPF3_SLOTS` only in the command's own
     environment, and a busy machine can give fewer than `--slots N`, so the command writes it out
     itself: `sh -c 'echo "$EPF3_SLOTS" > <main>/.epf3/run-tests/<n>.workers; <full command>'`, and the agent reads
     that file; `1` for a serial run, a radius run and a `Wide-run command:` included, `unknown` for a runner that could not be read), the sha of the
     tree under test, and the run's kind and outcome (`green` at zero failures, `red` otherwise, a wide run with only pre-existing failures included), run from the repo under test:
     `python3 .claude/skills/run-tests/suite-history.py record --ticket <n> --sha HEAD --workers <w> --summary <file> --kind radius|wide --outcome green|red`,
     with `--selection "<the selected test ids>"` for a radius run. The script appends the line to the suite history
     (`epf3-suite-history.tsv` in the repo's git directory, never committed), finds the baseline, and
     prints one `Suite` line: the test count change or `no baseline`, and `growth flag` when wall time
     grew more than 10% over the baseline, or `timing unparsed`. Copy the wide run's line verbatim into the
     ledger and the report; a radius run's line is not copied, because its selection changes from round to round and
     its count and time compare with nothing. A line with `unknown` workers is never a baseline and prints `no baseline` itself; a missing
     summary file is recorded as `unparsed`, and so is a runner that crashed before printing any summary:
     the line has `unparsed` wall time and test count, the report says `timing unparsed` with no test
     count change and no growth flag, and the round's outcome is what it would be without the timing
     lines. An `unparsed` line is never a baseline: when every earlier line at this worker count is
     `unparsed`, the next readable run prints `no baseline`. Never compute a percentage or pick a baseline yourself.
   - Nothing fails on the `Suite` line or on a growth flag: a green run with the flag shown is green.
   - A run with failures that then count as green only through parallel-unsafe tests records the
     parallel run's wall time alone: record it from the parallel run's summary, never from the serial
     rerun's and never as the sum of the two.

   **Serial rerun, after a parallel wide run with failures.** Run only the failing tests again, once,
   serially, narrowed to those test ids: pytest takes the profile's serial full-run row (no `-n`); jest
   and vitest have no serial full-run row, so they take the radius row with `--maxWorkers=1` added,
   never the runner's default pool. Never the whole suite. A test that passes is a parallel-unsafe test (`docs/CONTEXT.md`): write
   `serial rerun  <test id>  passed -> parallel-unsafe, HARNESS` to the ledger and name it in the report's
   `Parallel-unsafe` line. It is not a failure of the ticket, it is dispatched to no one, and no ticket,
   issue or follow-up is filed for it. A test that fails again is an ordinary failure: it enters the
   failure list below and goes to triage, and this path gives it no `HARNESS` verdict. When every failure
   of the wide run was a parallel-unsafe test, the wide run counts as green. A serial wide run has
   nothing to rerun.

   Parse failures into a list of test ids with their message and the file. From the wide
   run, keep only failures in files the branch changed or in files that exercise the
   ticket's seams; a pre-existing failure elsewhere (outside the ticket's radius and failing on the
   ticket's base) is listed under `pre-existing` in the report, filed as a `bug` ticket if none exists,
   and never enters the loop. A radius run's failures are all kept: its selection is what the change
   reaches.

   Zero failures in the radius run and a green wide run covering the tree (run now or covered; a wide run
   whose every failure passed the serial rerun counts, and so does one whose only failures are
   pre-existing, which do not block the ticket) is green: write `Status: green at <sha> tree <tree>` into
   the ledger header, `<sha>` being HEAD and `<tree>` its `git rev-parse HEAD^{tree}`, and go to step 10.
   A wide run with only pre-existing failures is still recorded `--outcome red` for its tree (the timing
   record below), and the green that stands on it says so: a `Ruling:` line in the ledger naming the test
   ids, `green stands on pre-existing failures only`, and the report's `Pre-existing` row. A run that
   does not finish is a `HARNESS` finding for the whole suite.

5. **Group into domains.** Same test file, or same seam, or same error message, is one
   domain. Different files with unrelated messages are separate domains. When unsure, one
   domain: fixing related failures apart wastes rounds; fixing unrelated ones together only
   loses parallelism.

6. **Triage** each domain. One `test-triager` dispatch per domain, one or two
   domains included, in parallel, per `triager-prompt.md`; the main thread does not triage.
   The bucket table and authority order are in `../../agents/test-triager.md`. Every verdict is written to the ledger with its
   authority level and the quoted line. A verdict at level 5 is `SPEC`.

   The orchestrator's own rule for the two buckets that get confused: **a `CODE` verdict
   requires a spec or ticket line the code violates, quoted. A `TEST` verdict requires a spec
   or ticket line the test exceeds or misreads, quoted, or a surface fact the test got wrong,
   named.** With neither, the verdict is `SPEC`. The default when the spec supports the test
   and the code disagrees is `CODE`, and the code changes.

7. **Route.**
   - `SPEC`: `manage-tickets` divergence on the ticket, quoting both readings. Park the
     failure in the ledger. It does not count toward the round cap and it never dispatches.
     When the spec has a `Clean room:` header, the report's next step for it is
     `/clean-room <slug> gap #<n>`, in a session that will not build afterwards: only the
     documenter may consult the original to settle it.
   - `CODE` and `FLAKY`: record `git hash-object` of every test file on the branch into the
     ledger. One `implementer` dispatch per domain, per `triager-prompt.md`, with the
     findings block. Domains touching the same source file go to one dispatch.
   - `TEST` and test-side `HARNESS`: one `test-author` dispatch per domain with the findings
     block appended to the `implement-tests` ledger, after the bundle refresh and the triager's
     surface names are added, per `triager-prompt.md`.
   - Code-side `HARNESS` (a seam the fixture needs does not exist): `implementer`, with the
     finding phrased as the missing surface.
   All dispatches for a round go out together, in the background, and the orchestrator waits
   in bounded stretches. Never two workers on one file; sequence those.

8. **Verify the round.** For every `CODE` dispatch, re-hash the test files. A changed hash
   is `hash check CHANGED`: revert that file to the recorded blob with `git checkout
   <recorded sha> -- <file>` (the blob is in the object store), write the round as failed in
   the ledger, and the domain's next round is an escalation round: read `escalation.md` now.
   Then run again, step 4, and write `result`.

9. **Next round, or stop.** The loop is per ticket, rounds are numbered across all domains.
   - Failing set empty (a wide run's pre-existing failures never enter it): green, as step 4 defines it.
     Step 10.
   - Round 4 done, two consecutive rounds with an unchanged failing set, or a persisted failure
     whose worker is blocked on a limit (`escalation.md`): **the breaker.**
     For each open failure the orchestrator adjudicates, in the ledger, one of: park with a
     ruling (the test is right, the code is wrong, and the fix needs a change outside the
     spec items the ticket covers: `bug` ticket filed, sub-issue of the epic, which becomes
     `diagnose`'s input once this ticket ships; a fix inside them stays this ticket's work,
     parked on it, never a new ticket); park as `SPEC` (a fix that needs a decision)
     (divergence); or park as `HARNESS` with the missing piece named for `setup-skills`.
     Nothing is edited, nothing is skipped, no marker is added. The ticket stays
     `in-progress` with a `blocked` comment naming the parked failures.
   - Otherwise round `k+1`. A domain with a failure that persisted (dispatched in an earlier
     round, still failing), and the round after a failed hash check (step 8): read
     `escalation.md` now. Otherwise, including a failure first seen in round 3 or 4, a `TEST`
     repair is a fresh test-author on `sonnet` with `Model row: repair step-down`, per
     `triager-prompt.md`. Neither row has a once-per-stage limit: the breaker above is the
     limit. In any other dispatch the same implementer is resumed when the harness allows it;
     the ledger is the memory either way.

10. **Commit state.** Workers commit their own fixes on the branch with `Refs: #<n>`. The
    orchestrator commits nothing except a reverted test file from step 8, and that as
    `test(<scope>): restore <file> weakened in fix round <k>` with `Refs: #<n>`. Nothing is
    pushed: the branch stays local until `ship` merges it.

11. **Report.** Below. A `green` report has no `Next:` line and goes on to step 12; every other
    report ends that ticket's run-tests, and a ticket that stops does not stop the others.

12. **Carry on into ship.** For each ticket that ended `green`, read `../ship/SKILL.md` and follow
    it as `/ship <n>` with no word, in this run, after every ticket of this run has its run-tests
    report. Inside a `/one-shot` run the word is `merge`, as one-shot's stage 4 says. Its ledger is
    `.epf3/ship/<n>.md`, apart from this one. Several green tickets go one at a time in blocking order,
    per `ship`'s multi-ticket input. A ticket that ends held, deploy-stopped or `ready`-stopped
    does not stop the others; `ship`'s input gate stops a ticket whose blocker is open and not
    `done` at `waiting on #<b>`, which stops no other ticket either. A `parked` or `blocked`
    ticket never carries on. When `ship` sends a ticket back with a red suite
    (`back to run-tests`), that is no stop: this run prints `ship`'s report without
    its `Next:` line and starts this skill again for that ticket at once, before the next ticket's
    `ship` and with no command from the user. Its round takes `ship`'s red result (step 4) and its green
    carries on into `ship` again, which resumes from its ledger (`../ship/resume.md`, Reuse on resume).
    Rounds count on under the same four-round cap, so only step 9's breaker ends the loop.

## Report

```
TESTS RUN #<n>  <KEY> · <title>

  Status     green | parked | blocked
  Branch     <branch>, local. head <sha>, tree <tree>
  Rounds     <k>/4. <n> failing -> <m> failing; escalated at round <r> | none
  Radius     <the last round's radius command>  ->  <summary line verbatim> | selection none | selection all (the wide run) | ship's red result, taken as the round
  Wide       <command>  ->  <summary line verbatim> | not due, covered by <the covering run's recorded line>
  Parallel-unsafe  <test id> ... or none   (rerun serially and passed: HARNESS, reported only)
  Suite      <the history script's line for the last wide run this run made: test count change or no baseline, growth flag when it applies | timing unparsed | none: no wide run made>
  New-test   <the history script's line: summed seconds over the ticket's own test files | New-test time  unparsed, when round 1 selected all>, beside the Suite line
  Test-unslop  clean | <n> fixed | <n> open
  Verdicts   CODE <n>  TEST <n>  SPEC <n>  HARNESS <n>  FLAKY <n>
    <test id>  <bucket>  L<level>  "<line>"  -> <fixed in sha | parked: reason>
  Hash check ok every round | CHANGED in round <k>: <file>, reverted
  Parked     <test id>: <ruling>  ...  or none
  Filed      #<m> bug <title> ... or none
  Noticed    <very slow test id>  <time> ... or none
  Pre-existing  <n> failures outside the ticket, #<m> filed; green stands on them alone when nothing else failed | none
  Ledger     .epf3/run-tests/<n>.md

Next: none
```

A `green` report ends at the `Ledger` line, with no `Next:` line: `ship` runs next in the same run
(step 12) and its report follows. Every other report ends with the one line that applies:
`Next: /clean-room <slug> gap #<n>` for a `SPEC` verdict on a clean-room spec; `Next: none`
otherwise. A `SPEC` verdict leaves the divergence on #<n> to
resolve.

`green` needs the last round's radius run at zero failures and a green wide run covering the tree, run or
covered (a wide run whose only failures were parallel-unsafe tests counts as zero, and one whose only
failures were pre-existing counts as green, its `Pre-existing` row saying so), written as `green at <sha> tree <tree>`,
and every `TEST` fix on disk re-derived from a quoted spec line. `parked` is the breaker with everything written down.
`blocked` is a harness that never ran.

## Formatting rules

- **Paths yes** in the ledger and the report. **Paths never** in ticket comments.
- **No test bodies and no code bodies** in any payload or in the ledger. A finding is a test
  id, a message, a bucket, a level and a quoted spec line.
- **Runner output is summarised**, never pasted whole. The summary line and the failing
  test's message are the evidence; the rest stays in the checkout.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is
  the one exception.
