---
name: run-tests
description: "Run the test suite for implemented and tested GitHub tickets and loop it to green. Runs the test-unslop pass and the suite itself, groups failures into independent domains, has the `test-triager` agent triage each failure against the spec into CODE, TEST, SPEC, HARNESS or FLAKY, routes code fixes to the implementer and test fixes to the test-author, hashes every test file before a code fix, and stops after four rounds or two rounds without progress. Never edits, never trusts a worker's report, never retries a flake away. A green ticket carries on into ship in the same run."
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
- `.implement-tests/<n>.md` is absent and cannot be rebuilt from the branch. The triage needs
  the narrowed spec and the bundle; say so and run `implement-tests` first.

`--without-suite` runs the repo's existing tests on the branch with the same loop; the
`TEST` bucket then routes to the author with the existing test as the finding.

## Install check

Before the first dispatch: `implementer` and `test-author` in `.claude/agents/`, the
`implement-tests` skill linked at `.claude/skills/implement-tests/` (its `hooks/` holds the
three scripts their frontmatter runs), the repo folder trusted by Claude Code (otherwise it skips the agent's frontmatter hooks), and `test-triager` in `.claude/agents/`. Missing pieces are named and the run stops before the first
round. Never fall back to `general-purpose` for any of the three roles: the implementer's
no-test-edit hook, the author's blindness and the triager's read-only tool list are the
mechanisms this loop is built on.

## Ledger

`.run-tests/<n>.md`, gitignored, one per ticket. Header and line formats per
`../implement/ledger.md`, plus `Profile:` and `Tests ledger:` (the `implement-tests` ledger path).
Then one block per round in the grammar below, and the report. The `implement-tests` ledger is
appended to, never rewritten:
every round's findings for the author go there under `## Round <k>`, because that ledger is
the one file the author may read.

```
ROUND <k>/4  <model>  base <sha>  head <sha>
  run        <command>  ->  <summary line verbatim>
  plugin check  pytest-xdist  available | not available  (<command>[; <error line if the check errored>])
  runner     runner could not be read  (<command>)   only for a jest or vitest full command behind a Makefile target or script
  slowest    the 25 slowest tests of the full run (pytest `--durations=25`; jest or vitest the 25 slowest test files)
  suite      <the history script's line, verbatim>
  new-test   <the history script's New-test time line, verbatim>   once per run, from the focused run
  serial rerun  <test id>  passed -> parallel-unsafe, HARNESS | failed -> triage   only after a parallel full run with failures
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
   else `git worktree add .worktrees/<branch> <branch>` after `git fetch origin`. `git pull
   --ff-only` in an existing worktree. Record the head as the base. A new worktree gets its
   dependencies per `../ship/checks.md`, Worktree dependencies.

2. **Read** the `.implement-tests/<n>.md` ledger: the ticket, the narrowed spec, the bundle,
   the matrix. Do not re-narrow the spec. Load `../implement-tests/profiles/core.md` and the
   stack profile the ledger header names, for the commands.

3. **Sensors.** `unslop-tests.md`, next to this file, over every test file on the branch that
   differs from `origin/<integration>`. Findings are `TEST` verdicts with the sensor as the
   authority; they are dispatched with the round's other `TEST` findings, and the round's run
   still happens, because a suite with a `.only` in it tells you nothing about the rest.

4. **Run**, in the checkout, with a timeout: the profile's focused command over the ticket's
   test files, the tests cited on the matrix's `existing` rows, and the files of any test the last full-suite run kept (below), then, only when that
   run has zero failures, the full-suite command once, taken from the profile with its `epf3-slot` wrapper, as the full
   command below says.
   A red focused run is the round's failing set; the full suite waits for a round whose focused
   run is green, because it finds out about the whole tree, not about a failure already in hand.
   Paste the summary line of each run into the ledger. Zero failures on both is green: go to step 10, and so is a full run whose every failure passed the serial rerun (below). A run that does not finish is a
   `HARNESS` finding for the whole suite.

   **New-test time, from the focused run.** The focused run also reports per-test durations (pytest
   `--durations=0` added; jest or vitest `--json --outputFile=.run-tests/<n>.focused.json` added, vitest
   with `--reporter=default --reporter=json`), which change neither what it selects nor that it is serial. When
   the round's focused run is green, take the ticket's own test files, the test files this ticket's `test(` commits
   added, that is, the files that differ from `origin/<integration>` and are not cited on an `existing` row or
   written for another ticket (a repair of such a test does not make it an own file), and run
   `python3 .claude/skills/run-tests/suite-history.py newtime (--durations <saved text> | --json
   .run-tests/<n>.focused.json) --files <those files>`. Only tests in those files count: tests the last full run kept
   and tests cited on `existing` rows, which the run also selects, never do. Copy the `New-test time` line verbatim into the ledger and
   the report beside the `Suite` line. Never sum durations yourself. Nothing fails on it: a large
   new-test time rules the round exactly as a small one does.

   **The full command, and whether it goes parallel.** Focused runs are always serial. The full
   command is the full run row of the Commands table in `../implement-tests/profiles/python-pytest.md`
   for a pytest repo or `typescript-jest.md` for a jest or vitest repo, read for that table alone
   whether or not the detection table loaded that profile, so a core-only run takes it too:
   - jest or vitest: parallel, no plugin check, unless the full command hides its runner behind a
     Makefile target or a script: then it runs unchanged through `epf3-slot --`, no worker cap, no extra
     slots, and the ledger says `runner could not be read` (the profile's paragraph under the Commands table).
   - pytest: before the first full run of this run-tests run, run the profile's xdist check once
     and write `plugin check  pytest-xdist  available | not available  (<command>[; <error line>])` to this
     ticket's ledger, with the check's error line when the check itself errored, which reads as not available. Available: the profile's parallel row. Not available: its serial row. Every
     later full run in the same run-tests run reads that line and does not check again.
   - any other stack, or none: serial, as before.
   A core-only run, with no stack profile, names `epf3-slot --` before whatever full-suite command it uses.
   `ship` uses this same full command and runs the check itself (`../ship/SKILL.md`, step 5).

   **Timing record, after every full run.** Whatever the run's result, and never changing it:
   - The 25 slowest tests go to the ledger's `slowest` line. pytest: add `--durations=25` to the full
     command (when its runner can be read) and copy the runner's slowest-durations block. jest: add `--json
     --outputFile=.run-tests/<n>.times.json` (when its runner can be read). vitest: add
     `--reporter=default --reporter=json --outputFile=.run-tests/<n>.times.json`, which keeps the
     `Duration` line on the terminal. For jest or vitest take
     `python3 .claude/skills/run-tests/suite-history.py slowest --json .run-tests/<n>.times.json`.
     A runner that could not be read has no such block, and the line says so.
   - The runner's summary text (its last lines, saved to a scratch file) goes to the history script with the
     worker count the run actually got (the wrapper sets `$EPF3_SLOTS` only in the command's own
     environment, and a busy machine can give fewer than `--slots N`, so the command writes it out
     itself: `sh -c 'echo "$EPF3_SLOTS" > .run-tests/<n>.workers; <full command>'`, and the agent reads
     that file; `1` for a serial run, `unknown` for a runner that could not be read) and the sha of the
     tree under test, run from the repo under test:
     `python3 .claude/skills/run-tests/suite-history.py record --ticket <n> --sha HEAD --workers <w> --summary <file>`. The script appends the line to the suite history
     (`epf3-suite-history.tsv` in the repo's git directory, never committed), finds the baseline, and
     prints one `Suite` line: the test count change or `no baseline`, and `growth flag` when wall time
     grew more than 10% over the baseline, or `timing unparsed`. Copy that line verbatim into the
     ledger and the report. A line with `unknown` workers is never a baseline and prints `no baseline` itself; a missing
     summary file is recorded as `unparsed`, and so is a runner that crashed before printing any summary:
     the line has `unparsed` wall time and test count, the report says `timing unparsed` with no test
     count change and no growth flag, and the round's outcome is what it would be without the timing
     lines. An `unparsed` line is never a baseline: when every earlier line at this worker count is
     `unparsed`, the next readable run prints `no baseline`. Never compute a percentage or pick a baseline yourself.
   - Nothing fails on the `Suite` line or on a growth flag: a green run with the flag shown is green.
   - A run with failures that then count as green only through parallel-unsafe tests records the
     parallel run's wall time alone: record it from the parallel run's summary, never from the serial
     rerun's and never as the sum of the two.

   **Serial rerun, after a parallel full run with failures.** Run only the failing tests again, once,
   serially, narrowed to those test ids: pytest takes the profile's serial full-run row (no `-n`); jest
   and vitest have no serial full-run row, so they take the focused row with `--maxWorkers=1` added,
   never the runner's default pool. Never the whole suite. A test that passes is a parallel-unsafe test (`docs/CONTEXT.md`): write
   `serial rerun  <test id>  passed -> parallel-unsafe, HARNESS` to the ledger and name it in the report's
   `Parallel-unsafe` line. It is not a failure of the ticket, it is dispatched to no one, and no ticket,
   issue or follow-up is filed for it. A test that fails again is an ordinary failure: it enters the
   failure list below and goes to triage, and this path gives it no `HARNESS` verdict. When every failure
   of the full run was a parallel-unsafe test, the full run counts as green. A serial full run has
   nothing to rerun.

   Parse failures into a list of test ids with their message and the file. From the full
   suite, keep only failures in files the branch changed or in files that exercise the
   ticket's seams; a pre-existing failure elsewhere is listed under `pre-existing` in the
   report, filed as a `bug` ticket if none exists, and never enters the loop.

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
   - Failing set empty: green. Step 10.
   - Round 4 done, or two consecutive rounds with an unchanged failing set: **the breaker.**
     For each open failure the orchestrator adjudicates, in the ledger, one of: park with a
     ruling (the test is right, the code is wrong, and the fix needs a decision or a change
     the ticket does not license: `bug` ticket filed, sub-issue of the epic, which becomes
     `diagnose`'s input once this ticket ships); park as `SPEC`
     (divergence); or park as `HARNESS` with the missing piece named for `setup-skills`.
     Nothing is edited, nothing is skipped, no marker is added. The ticket stays
     `in-progress` with a `blocked` comment naming the parked failures.
   - Otherwise round `k+1`. A domain with a failure that persisted (dispatched in an
     earlier round, still failing), and the round after a failed hash
     check (step 8): read `escalation.md` now. Otherwise, including a failure first seen in round 3 or 4, a `TEST` repair is a fresh
     test-author on `sonnet` with `Model row: repair step-down`, per `triager-prompt.md`. Neither row
     has a once-per-stage limit: the breaker above is the limit. In any other dispatch
     the same implementer is resumed when the harness allows it; the ledger is the memory either way.

10. **Commit state.** Workers commit their own fixes on the branch with `Refs: #<n>`. The
    orchestrator commits nothing except a reverted test file from step 8, and that as
    `test(<scope>): restore <file> weakened in fix round <k>` with `Refs: #<n>`. Nothing is
    pushed: the branch stays local until `ship` merges it.

11. **Report.** Below. A `green` report has no `Next:` line and goes on to step 12; every other
    report ends that ticket's run-tests, and a ticket that stops does not stop the others.

12. **Carry on into ship.** For each ticket that ended `green`, read `../ship/SKILL.md` and follow
    it as `/ship <n>` with no word, in this run, after every ticket of this run has its run-tests
    report. Inside a `/one-shot` run the word is `merge`, as one-shot's stage 4 says. Its ledger is
    `.ship/<n>.md`, apart from this one. Several green tickets go one at a time in blocking order,
    per `ship`'s multi-ticket input. A ticket that ends held, deploy-stopped, `ready`-stopped or
    back to run-tests does not stop the others; `ship`'s input gate skips a ticket whose blocker
    did not merge. A `parked` or `blocked` ticket never carries on. When `ship` sends a ticket
    back with a red suite, the run ends with `ship`'s report and its `Next: /run-tests <n>`: this
    skill does not start again on its own.

## Report

```
TESTS RUN #<n>  <KEY> · <title>

  Status     green | parked | blocked
  Branch     <branch>, local. head <sha>
  Rounds     <k>/4. <n> failing -> <m> failing; escalated at round <r> | none
  Run        <full-suite command>  ->  <summary line verbatim>
  Parallel-unsafe  <test id> ... or none   (rerun serially and passed: HARNESS, reported only)
  Suite      <the history script's line: test count change or no baseline, growth flag when it applies | timing unparsed>
  New-test   <the history script's line: summed seconds over the ticket's own test files | unparsed>, beside the Suite line
  Test-unslop  clean | <n> fixed | <n> open
  Verdicts   CODE <n>  TEST <n>  SPEC <n>  HARNESS <n>  FLAKY <n>
    <test id>  <bucket>  L<level>  "<line>"  -> <fixed in sha | parked: reason>
  Hash check ok every round | CHANGED in round <k>: <file>, reverted
  Parked     <test id>: <ruling>  ...  or none
  Filed      #<m> bug <title> ... or none
  Pre-existing  <n> failures outside the ticket, #<m> filed | none
  Ledger     .run-tests/<n>.md

Next: none
```

A `green` report ends at the `Ledger` line, with no `Next:` line: `ship` runs next in the same run
(step 12) and its report follows. Every other report ends with the one line that applies:
`Next: /clean-room <slug> gap #<n>` for a `SPEC` verdict on a clean-room spec; `Next: none`
otherwise. A `SPEC` verdict leaves the divergence on #<n> to
resolve.

`green` needs both runs at zero failures in the last round (a full run whose only failures were parallel-unsafe tests counts as zero) and every `TEST` fix on disk
re-derived from a quoted spec line. `parked` is the breaker with everything written down.
`blocked` is a harness that never ran.

## Formatting rules

- **Paths yes** in the ledger and the report. **Paths never** in ticket comments.
- **No test bodies and no code bodies** in any payload or in the ledger. A finding is a test
  id, a message, a bucket, a level and a quoted spec line.
- **Runner output is summarised**, never pasted whole. The summary line and the failing
  test's message are the evidence; the rest stays in the checkout.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is
  the one exception.
