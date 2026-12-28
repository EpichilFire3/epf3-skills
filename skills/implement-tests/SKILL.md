---
name: implement-tests
description: "Write the black-box test suite for implemented GitHub tickets. Builds a surface bundle of signatures, docstrings and contracts with no bodies, dispatches a test-author that can read only the test directory, gates the result on collection, and on hygiene when the author's Stop hook did not run it, commits the tests on the ticket branch and reports an evidence matrix. Runs no test. Tests are derived from the ticket and spec, never from what was built."
disable-model-invocation: true
---

# Implement tests

A ticket that `implement` has committed comes in. A committed test suite that could only pass if
the software does what the ticket says goes out. The ticket and the spec are the requirement,
the surface bundle is the only thing the author knows about the code, the profile is how the
tests get written, and the author's own blindness is the proof that nothing was mirrored.

It asks nothing. It runs no test. The tests are designed first, as a matrix in the ledger, and
written second. What runs them is `run-tests`.

Every `gh` command, label, marker and branch rule is in `../manage-tickets/github.md`. Every
ticket write goes through `../manage-tickets/SKILL.md`. Read both once per session before the
first write.

## Goals

1. **Every acceptance criterion and every `Covers` item has a test that would fail if it were
   false**, and the matrix says which test and why.
2. **No test can pass by agreeing with the implementation**, because the author never saw it.
3. **Edge and failure behaviour is tested by construction**: every applicable row of the
   checklist is in the matrix with a status, and `missing` blocks `done`.
4. **The suite is honest on disk before anyone runs it**: no unlicensed skip, no focus, sleep, snapshot,
   suppression, mock of an application module, or test without an assertion.
5. **A fresh session can pick the ticket up** from the ledger and `git log`.

## Non-goals

- **Not a test runner.** `run-tests` runs, triages and loops. This skill's one execution is a
  collect-only gate, run by the orchestrator, never by the author.
- **Not an implementer.** Nothing outside test paths changes. A fixture that needs a seam the
  code lacks is `blocked`, routed by `run-tests`.
- **Not a reviewer of the code.** The author cannot see it, and the orchestrator does not
  judge it. A criterion the code visibly fails is `run-tests`'s to discover.
- **Not a coverage tool.** No percentage is computed or gated. The matrix is the instrument.
- **Not a spec editor.** A criterion that contradicts the spec is a divergence.

## Input

`/implement-tests <n>`, `/implement-tests <n> <m> ...`, or `/implement-tests epic <e>` for
every ticket of the epic that `implement` has committed and this skill has not yet committed
tests for. Ticket numbers on the checkout's repo, and nothing else. Never the conversation.

## Input gate, per ticket

`gh issue view <n> --json number,title,body,state,labels,parent,blockedBy`, then the timeline.
Skip the ticket and say why when any of these holds:

- No `epf3:ticket` marker.
- Closed, or labelled `done`. Tests for merged work are a `bug` ticket the user asks for, or a Noticed item.
- Not labelled `in-progress`, or its claim comment names no branch. `implement` has not
  committed; there is no surface to bundle.
- The branch named in the claim comment does not exist in this clone.
- `Covers` names a spec that is missing or has no `Tickets:` header line.
- The branch already carries a commit with `test(` in its subject and `Refs: #<n>`, and no
  `--again` was given. Say the suite exists and stop; `run-tests` repairs it.

## Install check

Before the first dispatch: `test-author` must be in `.claude/agents/` or `~/.claude/agents/`,
this skill linked at `.claude/skills/implement-tests/` (its `hooks/` holds the agent's two
guards, the one `guards.py` runs and the one its frontmatter runs), and the repo folder trusted by Claude Code (otherwise it skips both). `python3` or `python` must be on the path. If any
is missing, say which and stop: `setup-skills` installs the first two. Do not dispatch `general-purpose`, and do not write the tests in
the main thread: the main thread has the codebase in context and the blindness is the whole
product. See `test-author-prompt.md`.

## Ledger

`.epf3/implement-tests/<n>.md`, gitignored, one per ticket. It is also the surface bundle's home, because
it is the one path outside the test directory the author may read. Header and line formats per
`../implement/ledger.md`, which the orchestrator alone reads (the author's guard denies it, and the
author's prompt carries the lines it writes), plus `Profile:`. Then the ticket text, verbatim (the
author's only view of it), the narrowed spec items, the surface bundle, the author's
plan-and-matrix table, the gate output, and the report.

If `.epf3/implement-tests/` is not ignored, say so in the report. Do not edit `.gitignore`; commit
by path so the ledger never lands.

**Resume.** A ledger on disk means a previous run. Read it, then `git log` on the branch, and
continue from the last progress line (an old layout is read as `../implement/ledger.md` says). The
earlier session's author agent is gone, so a new author is dispatched on the same ledger; the ledger
is the memory. Within one run the author is resumed, never re-dispatched (`test-author-prompt.md`,
Resume payloads).

## Process

1. **Check out the branch.** If `git worktree list` shows the ticket branch checked out at a
   worktree, use that path. Otherwise `git worktree add .worktrees/<dir> <branch>` after
   `git fetch origin`, `<dir>` being the branch with each `/` replaced by `-`. Record the head SHA as the base.

2. **Read**, into the ledger:
   - **The ticket**: `What to build`, `Acceptance criteria`, `Covers`, `Out of scope`.
   - **The spec, narrowed** exactly as `implement` narrows it: the Behaviour and Failure items
     named in `Covers`, the Data flow paths that touch them, `Technical constraints` in full,
     `Rejected options` in full, `Open questions`. Not the rest.
   - **`docs/CONTEXT.md`** for vocabulary, when it exists.
   Nothing from the ticket's `implement` ledger, nothing from the implementer's commits, and
   nothing from the diff. The tests are cut from the requirement.

3. **Build the surface bundle** per `surface-bundle.md`, next to this file, into the ledger.
   Narrow with the map and `Explore` to the files behind each criterion's seam; emit the
   surface with the stack's commands; add the test runner config, the conftest and fixture
   inventory, the app entry point and settings signatures. Then run the bundle check in that
   file: no line of the bundle is a statement. A bundle that fails the check is rebuilt, never
   handed over.

   **A spec with a `Fixtures:` header line** comes from `clean-room`: its cases were captured by
   running the original. Copy the cases whose `covers` names an item in the ticket's `Covers`
   into the branch's test tree, under a `fixtures/<slug>/` directory in the stack's test
   directory, and list them in the bundle's Harness section. They are expected values, not
   statements about the code, so they pass the bundle check. The author asserts every one that
   its criteria reach, and they are committed with the suite.

4. **Load the profile.** `profiles/core.md`, always. Then one stack profile by the detection
   table `implement` uses:

   | Found | Profile |
   | --- | --- |
   | `@nestjs/core` in `package.json` dependencies | `profiles/typescript-jest.md` |
   | `fastapi` in `requirements.txt` or `pyproject.toml` | `profiles/python-pytest.md` |
   | `next` in `package.json` dependencies | `profiles/typescript-react.md`, not written: say so, run on core alone |
   | none of these | core alone, and say so in the report |

   Record the profile in the ledger header; the dispatch names it.

5. **Dispatch the author**, per `test-author-prompt.md`. One dispatch per ticket, background
   at three or more tickets, blocking otherwise. The payload is paths and the profile name.
   Never a summary, never a hint about the implementation, never the diff.

   The author does, in order (its own prompt holds the detail): reads the ledger and the test
   directory; writes the **plan-and-matrix table**, one table with a row per criterion, per
   `Covers` item and per applicable checklist boundary and the columns criterion or Covers item,
   seam, test id, the production change that would fail it, status; then writes the tests, one
   test per `covered` row. Before writing for a criterion it searches the test directory for
   its seam: a test of an earlier ticket that already proves it becomes an `existing` row citing
   that test, and no new test is written. When writing new coverage, no test of another ticket is ever edited.

6. **Handle the status.**
   - `done`, `done with concerns`: continue to step 7.
   - `needs surface`: read `needs-surface.md`, next to this file, now, and follow it. If it is
     missing, stop and report the missing reference as an install gap, the way a missing agent is
     reported; do not improvise the rounds.
   - `blocked`: comment on the ticket through `manage-tickets` blocked. Stop on this ticket.
   - `divergence`: `manage-tickets` divergence with both quotes. Stop on this ticket.

7. **Gate.** Two mechanical checks, by the orchestrator, in the checkout:
   - **Hygiene**: the Stop hook already ran it when the installed `test-author.md` lists
     `check-test-hygiene.py` under `Stop` in its frontmatter and `EPF3_HOOKS` is not `off`
     (`echo "$EPF3_HOOKS"`); then the gate does not run it a second time. Otherwise run
     `python3 <skill dir>/hooks/check-test-hygiene.py <new and changed test files>` (no `--covers`:
     this run reads a skip licence's form only, as the Stop hook does). Findings go
     back to the author as a `needs surface`-style resume with the lines.
   - **Collect**: the stack profile's collect command (`pytest --collect-only -q <files>`, or
     `npx tsc --noEmit -p <test tsconfig>` plus the runner's `--listTests`). This imports the
     modules under test and executes no test. An import error, a missing fixture or a type
     error is a surface fact: paste the error lines, and only those, into the ledger under
     `Gate`, and resume the author with them. Never paste runner output that includes a test
     result. Two failed gates is the third `needs surface` round: read `needs-surface.md`, next to this
     file, now, and follow it.

8. **Matrix check.** Reads the author's one plan-and-matrix table. Every acceptance criterion and every `Covers` item appears as a row; no
   row is `missing` or `unsourced`; every `covered` or `existing` row names a test that exists on disk
   (grep the test id). A failed check resumes the author with the rows named.

9. **Commit.** `git add` each test path by name, never `-A`. Subject
   `test(<scope>): <what the suite covers>`; body one line per seam; `Refs: #<n>`; the
   project's co-author line. Never push: the branch stays local until `ship` merges it.

10. **Report.** Below. Then stop, unless `implement`'s chain reached this stage: then a `done` or
    `done with concerns` report goes on to `run-tests <n>` in the same run, as `run-tests` step 11
    sends green on to step 12. Otherwise the ticket stays `in-progress`; `run-tests` is next.

## Dispatch at three or more tickets

Same as `implement`: each ticket in its own checkout, one background dispatch each, the
orchestrator reads reports as they arrive and waits in bounded stretches. Tickets whose
`Covers` lines share a Behaviour item still run in parallel here, because tests do not
conflict the way code does; two authors writing the same conftest fixture is the one collision,
and the orchestrator resolves it at commit time by keeping the first and resuming the second
author with the merged file as surface.

## Discovered work, divergence, blocked

- **A behaviour the spec states that no ticket covers**: a `Noticed` line in the report, per
  `../manage-tickets/SKILL.md`, Discovered work. File nothing. Do not write a test for it here.
- **A criterion that contradicts a spec item**: divergence. Never choose.
- **No way to boot the app or reach a database from the bundle**: blocked, naming what a
  harness would need. That is usually a `setup-skills` gap and is said so.

## Report

```
TESTS WRITTEN #<n>  <KEY> · <title>

  Status     done | done with concerns | blocked | divergence
  Branch     <branch>, local. <sha> test(<scope>): <subject>
  Base       <sha>
  Files      <path> (<k> tests); ...
  Seams      <route or contract per criterion>
  Matrix     covered <n>  existing <n>  partial <n>  missing 0  ambiguous <n>  unsourced 0
    partial    <row>: <why>
    ambiguous  <row>: <the spec gap, as a question>
  Not written  <criterion> -> <test id cited>, one per `existing` row, or none
  Bundle     <n> symbols, <n> routes, <n> fixtures; rebuilt <n> times
  Gate       collect ok, hygiene by Stop hook | collect ok, hygiene ok | <what failed and was fixed>
  Rulings    <n>, in the ledger
  Ledger     .epf3/implement-tests/<n>.md

Not run.
Next: /run-tests <n>
```

`done with concerns` when a `partial` or `ambiguous` row exists or a seam was judged coarse.
The `ambiguous` rows are the user's to read: each is a question the spec does not answer, and
the tests assert nothing about it until it is answered.

The report ends with the one line that applies: `Next: /run-tests <n>` for `done` and
`done with concerns`, every such ticket listed; `Next: none` for `blocked` and `divergence`.

When `implement`'s chain reached this stage (`../implement/SKILL.md`, Chain), a `done` or
`done with concerns` report has no `Next:` line and `run-tests <n>` follows in the same run, as
`run-tests` does for its handoff into `ship`. `blocked` and `divergence` still end the ticket's
chain with their report.

## Formatting rules

- **Paths yes** in the ledger and the report. **Paths never** in ticket comments.
- **No code bodies** anywhere outside the test files. The bundle carries signatures; the
  ledger carries the matrix; the report carries counts.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is
  the one exception.
