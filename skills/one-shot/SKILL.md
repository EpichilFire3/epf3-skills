---
name: one-shot
description: "Hand over a scope and come back to it built. Checks the environment while the user is here (GitHub login, SSH, clean tree, integration branch, onboarding, memory, disk, API keys), then runs the whole pipeline without them: brainstorm in auto mode, to-spec, to-tickets, and the build, where each ticket's chain runs in its own ticket orchestrator and is merged one at a time, in blocking order. Asks nothing after the prereqs: every decision a skill would put to the user takes the recommendation and is logged. Its hooks approve tool calls and keep the session going only while its run ledger reads running. Ends in a report. Also takes a goal of improving one number while a second measure does not get worse. Use when the user types /one-shot."
disable-model-invocation: true
hooks:
  PreToolUse:
    - hooks:
        - type: command
          timeout: 50
          command: "\"$(command -v python3 || command -v python)\" \"$CLAUDE_PROJECT_DIR/.claude/skills/one-shot/hooks/run_guard.py\""
  Stop:
    - hooks:
        - type: command
          timeout: 15
          command: "\"$(command -v python3 || command -v python)\" \"$CLAUDE_PROJECT_DIR/.claude/skills/one-shot/hooks/run_guard.py\""
---

# One-shot

The user hands over a scope. While they are here, the environment is checked and whatever only
they can fix gets fixed. From then on the pipeline this repo already has runs end to end without
them: design, spec, tickets, code, tests, review, merge into the integration branch. The next
thing they read is the report.

## Goals

1. **Ask only what the environment lacks and only a person can supply.** A login, a key, a dirty
   tree that holds their work. Never a design question.
2. **Run the existing pipeline unchanged.** Every stage is the skill that already exists, followed
   as written, with the overrides on this page and nothing else.
3. **Never stop for the user after the prereqs.** Every place a skill would wait for an answer
   takes the recommendation and logs it.
4. **Leave a record they can audit in ten minutes**: the decisions taken on their behalf, the tickets
   built with evidence, and the tickets blocked with what would unblock each one.

## Non-goals

- **Not a new pipeline.** No stage is reimplemented here. A behaviour this page does not override
  is the skill's own.
- **Not a way around the guards.** `guard-git`, `guard-dispatch`, the quarantine guard, the pause
  block and the deny rules in settings all still decide. The run guard passes every denial on.
- **Not a release.** Work lands on the integration branch through `ship`'s merge. `main`, tags and
  deploys stay the user's, through `devops`.
- **Not permanent.** The run's permissions last while its ledger reads `running` in the session that
  started it. Then the session is ordinary again. Never suggest turning permissions off for good:
  not a global bypass setting, not as the answer to a prompt the run met.

## Input

`/one-shot <scope> [--keys KEY,KEY]`. The scope resolves to the first match, in this order:

1. **A run** in `.epf3/oneshot/` with that slug: resume it (see Resume).
2. **A brainstorm ledger** by path, slug, or a case-insensitive match on its `# Brainstorm:` title,
   so `/one-shot phase 1` finds `# Brainstorm: Phase 1 ...`. `Status: open` continues the design
   stage; `greenlit` or `handed off` starts at the spec stage.
3. **A spec** `.epf3/spec/<slug>.md`: no `Tickets:` header line starts at the tickets stage; with one,
   the build stage for its epic.
4. **An epic**: `epic <e>`, or an open issue carrying the `epf3:epic` marker whose title matches.
   Starts at the build stage.
5. **Anything else is the idea itself**: the rest of the command line, plus any free lines below it
   in the same message. The design stage starts from nothing.

Say which one matched in the first line, and the slug. Two matches of the same rank: take the one
modified most recently and name the other. The slug is lower-case kebab case from the scope, at most
40 characters, and the same slug names the run, brainstorm and spec ledgers.

A scope that asks to make one measured number better, such as load time or bundle size, is a number
run: **Improving one number** replaces stages 1 to 3 and the build stage's loop.

`--keys` names credentials the run will need beyond what the repo's env example file declares.

## Stage 0: prereqs, with the user

The only stage that talks to the user. Every command runs from the main checkout's root, the
baseline's wide run apart (step 3). `<integration>` below is the repo's integration branch:
`development`, or `main` in a main-only repo (`../manage-tickets/github.md`, Integration branch).

1. **Check.** `python3 .claude/skills/one-shot/preflight.py [--keys ...]`. One row per check,
   `ok`, `WARN` or `FAIL`, each with its fix. The memory and disk rows are the look at the laptop's
   real memory and disk that comes before any heavy work: under WSL they also read the Windows host's
   free memory and the drive behind the virtual disk, since the figures inside WSL say nothing about
   either. A figure that could not be read is a `WARN` that says so.
2. **Fix what you can, then check again.** Fast-forward `<integration>`, run
   setup for a missing tool. Never fix by weakening: a dirty tree is the user's work, so ask what
   to do with it rather than committing, stashing or discarding it.
3. **Baseline.** Run the repo's verification commands (the CLAUDE.md `## Agent workflow` block,
   otherwise the ones the manifest declares) on `<integration>`, its tests as the wide run and never
   the full run (that belongs to a merge into main). The main checkout's HEAD is not necessarily
   `<integration>`, so each command below names it. Ask the suite history first, from the main
   checkout's root, `python3 .claude/skills/run-tests/suite-history.py result --kind wide
   --at <integration>`, then `--kind full --at <integration>`. A `green` from either means a green
   run is recorded on the integration branch's tree: run no suite, and write the recorded line
   into the ledger's Prereqs, naming it. A `red` from the wide lookup is reused the same way, as
   `../implement/worker.md` step 6 reuses a recorded result green or red: run no suite, name the
   recorded line in the Prereqs, and the baseline is a `FAIL`. A `red` from the full lookup is
   ignored: it says nothing about the wide run, which leaves the slow tests out. Otherwise the
   wide run runs as `../run-tests/SKILL.md` step 4 takes it, in a detached worktree at
   `<integration>` the way `ship`'s merge does (`git worktree add --detach
   .worktrees/baseline-<slug> <integration>`, then at once the line `Worktree: baseline <absolute
   path>` in the run ledger (`../implement/ledger.md`, Body), its dependencies per
   `../ship/checks.md`, Worktree dependencies, removed with `git worktree remove` after the run). Record it from the main checkout's root, `python3
   .claude/skills/run-tests/suite-history.py record --ticket <slug> --sha <integration>
   --workers <w> --summary <file> --kind wide --outcome green|red` (`<w>` and `<file>` as
   `../implement/worker.md` step 6 takes them, the file under the main checkout's `.epf3/oneshot/`),
   so the next start on this tree reuses it. A red baseline is a `FAIL`: once the run starts it
   could not tell its own breakage from what was already there.
4. **Pre-push checks.** The run pushes the integration branch from stage 4. The preflight's
   origin, git identity, ssh and gh login rows are the checks before that push, so a CLAUDE.md need
   not list them.
5. **Ask once, for what is left.** Put every remaining `FAIL` to the user in one message, each with
   the exact fix. A fix longer than one command goes to `/wizard <task>`: name it and let them run
   it. Re-run the preflight until no row fails. `WARN` rows are reported and do not block.
6. **Bind the run.** Write `.epf3/oneshot/<slug>.md` (see Ledger) with `Status: running`, then
   `python3 .claude/skills/one-shot/hooks/run_guard.py start <slug>`. Tell the user one line:
   `Prereqs clear. Run <slug> is going; the next thing from me is the report in .epf3/oneshot/<slug>.md.`
   Then go straight on into the next stage, in the same turn.

Credentials the design might need later cannot be known yet, and asking about them would be a
design question. The design stage handles them (see Stage 1).

## The rules from here on

- **No question reaches the user.** The run guard denies `AskUserQuestion` and refuses to end the
  turn while the ledger reads `running`.
- **These overrides beat the skills' stopping points.** Where a skill says ask the user, tell the
  user and stop, let the user choose, or wait for a greenlight: take the recommended option, or the
  skill's documented default when it gives no recommendation, log it under `## Decisions`, carry on.
- **A ticket can stop; the run does not.** Where a skill stops on one ticket (divergence, blocked,
  held), record it in the ticket table and continue with the tickets that do not depend on it.
- **The user's `/one-shot` authorised the chain.** The `(you type)` marks and the lanes' "recommend
  the command and stop" do not apply inside a run. Read each skill at
  `.claude/skills/<name>/SKILL.md` and follow it with the arguments named on this page.
- **Pipeline roles still run only in their own agents**, on the models the session brief's MODELS
  block sets: a pipeline dispatch names a model only by a row of the model table, as its prompt
  file quotes, and an ad hoc dispatch names one by the rubric. A missing agent is a prereq failure.
- **Background work is fine.** While dispatched agents or shells run, the turn may end; their
  results start the next one.
- **The ledger before the next action.** After every stage and every ticket step, update `Stage:`,
  the ticket table and `## Log`. The run ledger and the skills' own ledgers are the run's memory
  across compaction, a restart and `/recover`.
- **Money is piloted and capped.** Anything that spends the user's money runs once on the smallest
  input that shows the result and the price, and never passes a cap written in the ledger.
- **A denial is information.** Never reword a call to get it past a guard or a deny rule. Record
  what it blocked and route around it.

## Stage 1: design, brainstorm in auto mode

Follow `brainstorm` in its auto mode (`../brainstorm/SKILL.md`, Auto mode), ledger at
`.epf3/brainstorm/<slug>.md`. The rules live there and are not restated here. These are the run's own:

- **Rounds go to the ledger only.** The round's blocks are written to the ledger and never shown in
  chat; the user sees only the run's final summary.
- **Missing credentials.** Prefer the option that works with the keys present. Otherwise design a
  seam with a stub behind it and record `Needs: <KEY>` on the decision. Keys declared with `--keys`
  count as present.
- **Scope brake.** Three rounds in a row that open more questions than they settle: move the
  outermost open branch to `## Out of scope` with the reason.
- **The greenlight is the run's.** Frontier empty and the coverage sweep clean: resolve anything
  under `## Open` per Ending it (`resolved by recommendation at greenlight`), set
  `Status: greenlit`, and add `Greenlit by: one-shot run <slug>` under it.

`docs/CONTEXT.md` and ADRs are written as the skill says. They are tracked files, so the report
lists them as not committed.

## Stage 2: spec

Follow `to-spec` with `.epf3/brainstorm/<slug>.md`, `spec-reviewer` included. A finding the skill would
send to the user is ruled with the reading the ledger supports, and the ruling is logged.
`blocked` (the reviewer could not read the ledger) stops the run: `Status: stopped`, with the reason.

Before tickets: a spec `## Open questions` entry that blocks a Behaviour item would stop those
tickets at `implement`'s gate. Take each one back through a design round, then run `to-spec` again.
At most two such loops; whatever still blocks is listed in the report and its tickets are not built.

## Stage 3: tickets

Follow `to-tickets` with `.epf3/spec/<slug>.md`. It publishes the epic and the tickets on GitHub. Copy the
epic number, every ticket and its blocking links into the ledger's ticket table.

## Stage 4: build

The build stage is the epic orchestrator loop of `implement` (`../implement/SKILL.md`, Epic
orchestration), run from this thread, on the epic this run published, with these overrides. Check
the install first, as that section does: `ticket-orchestrator` must be present, and a missing one
is a prereq failure, never a reason to run a chain on this thread.

1. **Waves, overlaps, pacing and dispatch** are that section's: one `ticket-orchestrator` per
   ticket, a wave being every open ticket of the epic, blockers `done` or not, because a blocker
   gates a ticket's merge, never its build. A ticket whose blocker is still open reports `waiting`
   after run-tests, and that section's rule resumes it once its blockers are `done`. Each ticket's
   chain runs in its own orchestrator; this thread claims, builds, tests and reviews nothing, and
   merges one ticket at a time with `/ship <n>` once the orchestrator reports `ready` (the
   moved-target check included), so merges go in blocking order. The merge goes into the
   integration branch, is pushed, and runs the after-merge steps that mark the ticket `done`. The
   push is what lets a `waiting` dependent sync with it.
2. **The run ledger is the decision ledger.** No `.epf3/implement/epic-<e>.md` is created. The
   `Decision` entries this thread writes (`Chose`, `Why`, `Rejected`), and the recommendations
   each orchestrator's report carries, go under `## Decisions` here. Each ruling's entry names its
   ticket and the referral it rules on.
   The epic ledger's ticket table is this ledger's `## Tickets`.
3. **Never a referral to the user.** The user-facing branch of the referral rule does not apply.
   A referral this thread can rule on from the run's own record (the brainstorm and spec ledgers
   and the decisions already logged) is ruled, logged and the same orchestrator resumed. Any other
   referral follows the table below: the ticket is held with the referral's reasons verbatim and
   its dependents are skipped. The rest of the wave carries on.
4. **A deploy stop** on `/ship <n>` (`ready, awaiting review`) holds that ticket the same way: its
   dependents are skipped, the rest of the run carries on, and passing the stop stays with the user.
5. **Read each ticket's end.** The last report of its orchestrator, or of its merge, is its
   outcome: merged with the short sha, or the stop and its reason. Write it into the table's Stage
   and Result columns as each ends, not at the end of the wave.
6. **A stop stays with its ticket.** Write the reason into the Result column; the table below says
   what each stop becomes.
7. **Next wave** once every ticket of this one has merged or stopped. No ticket left that can start: stage 5.

| Outcome | In a run |
|---|---|
| ticket orchestrator `blocked` or `divergence` (implement's and implement-tests' stops) | ticket held; Result: the status word and the orchestrator's reasons, quoted verbatim; dependents skipped |
| ticket orchestrator `stopped` (run-tests `parked` or `blocked`, ship `blocked`, a run-tests `SPEC` verdict, a guard denial) | ticket held; Result: `stopped` and the reasons verbatim; dependents skipped. One-shot does not run `run-tests` again |
| ticket orchestrator `held` (ship's breaker stops: a Spec-axis finding, a Standards `Bugs` finding or a `SPEC` divergence at the breaker, a review axis `not run`, a static failure after five fix waves, or a CI readiness row that needs the user) | ticket held; Result: `held` and the reasons verbatim; dependents skipped |
| `/ship <n>` at a deploy stop (`ready, awaiting review`) | ticket held; dependents skipped; the run carries on |
| ticket orchestrator `waiting` (run-tests green, a blocker still open) | not a stop; Stage: `waiting`; Result: `waiting on #<b>`; resumed once every blocker is `done` |
| `implement-tests`: `ambiguous` rows | carry on; the report's ambiguous rows are read from each ticket's `.epf3/implement-tests/<n>.md` ledger at Stage 5 |
| a bug or deviation in a ticket still in flight | a typed commit on that ticket, through its own fix path (`manage-tickets`, Discovered work, item 0); never a new ticket |
| a bug in work already done | filed through `manage-tickets`, as the skill says. Never `diagnose`: it has a user gate |
| a `propose ticket` item | filed through `manage-tickets` file and logged (`manage-tickets`, Discovered work, Exceptions) |
| any skill: "tell the user" | written into the report instead |

A held ticket's dependents are skipped: one not yet dispatched is never dispatched, and one already
`waiting` stays so and ends the run in the report's Blocked line with the status `waiting`.

A blocked or held ticket keeps every artefact. Nothing is reverted, and nothing is retried past the
skill's own caps. The run pushes nothing but the integration branch; `guard-git` refuses anything
else.

## Improving one number

A number run has one number to make better, a second measure that must not get worse, and a target
or a time.

**Before it starts, with the user.** Stage 0 also needs the number and the command that measures
it, the second measure and its command, and a target or a time. With no second measure the run does
not start. Name whatever is missing in the Stage 0 message, while the user is still there, and do
not bind the run until it is given. Do not pick a second measure for them.

**Set up.** File the run's ticket (`manage-tickets` file, standalone, `origin=minidiff`,
`in-progress`), its criteria stating the number, the second measure and the stop. Make its branch,
worktree and ledger as `../implement/SKILL.md` Dispatch steps 3 and 4 do. Measure both values on
the branch's start and write them into the run ledger. Measure the same way every time, several
times when a value varies, and compare the medians: a difference inside the spread of the starting
values is no gain and not worse. The second measure is always compared with its starting value,
never with the last kept one, so small drifts cannot add up.

**One try at a time.** Each try is one change, built by an `implementer` dispatched with
`../implement/implementer-prompt.md`'s payload and one added line, `Try <k>: <the one change>`. What
that line asks of the implementer is its own text (`agents/implementer.md`, Number-run tries). Then
measure both values on its head.

- **Kept** when the number is better than at the last kept commit, the second measure is no worse
  than its starting value, and the tests pass (the implementer reports them green).
- **Otherwise undone**: in the ticket's worktree, `git reset --hard <last kept sha>`, then
  `git clean -fd`, so the try's uncommitted and new files go too; before the first kept try, that sha
  is the branch's start. A dependency link the clean removed is made again (`../ship/checks.md`,
  Worktree dependencies). The branch is local and the worktree is the run's own, so nothing shared or
  of the user's is lost.

Write the row before the next try: `| <k> | <change> | <number> | <second> | <tests> | kept <sha> or
undone |`, under `## Tries` in the run ledger. While tries run, the ledger reads `Stage: try <k>`. A
resume that finds it so first undoes whatever sits past the last kept sha, committed or not, as above,
logs it, and continues after the last row. At any other stage a resume undoes nothing: once the run
has moved on to ship, what sits past that sha is ship's own work.

**Stop** at the first of: the target reached, the time the user gave, or five tries in a row with no
gain. The run stops at that time, not after it: start no try past it, and beside each dispatch start
a background shell that sleeps until it. When the shell ends first, stop the implementer (`TaskStop`)
and undo the try; a try not yet judged at that time is never kept.

**End.** With at least one try kept, set `Stage: ship` before anything else; the result then lands
through `/ship <n>` like any ticket, with the stops of Stage 4's table. With none kept, nothing has
changed: ship nothing, close the ticket as not planned with a `kind=closed` comment
(`manage-tickets`, file), and remove the worktree and its branch with `git worktree remove` and `git
branch -d`. Either way the report lists every try with its result.

The run asks for nothing more and may do nothing more than any other run.

## Stage 5: report and end

Write `## Report` into the ledger, set `Status: done` (or `stopped` when the run ended early, with
the reason), run `python3 .claude/skills/one-shot/hooks/run_guard.py end`, then print the report:

```
ONE-SHOT  <slug>  done | stopped
  Scope: <what was asked, one line>
  Ran: <start> to <end>, <k> build waves
  Review first:
    - <decision>  <why it needs eyes>  [.epf3/brainstorm/<slug>.md]
  Built:    #<n> <title>  <orchestrator status>  merged <short sha>
  Tries:    <k> <change>  <number>  <second measure>  <tests>  kept | undone   (a number run, every try)
  Blocked:  #<n> <title>  <orchestrator status>  <reason>  -> <the command that picks it up>
  Skipped:  #<n> <title>  blocked by #<m>
  Ambiguous: #<n> <row>  [.epf3/implement-tests/<n>.md]
  Needs:    <KEY> for <decision>
  Not committed: <tracked files the design stage changed>
  Ledgers: .epf3/oneshot/<slug>.md  .epf3/brainstorm/<slug>.md  .epf3/spec/<slug>.md

Next: <the one command worth typing first, or none>
```

The Built and Blocked lines carry the status the ticket orchestrator reported; the Skipped line has
no status slot, as a skipped ticket never had an orchestrator. The Ambiguous lines are the
`ambiguous` rows read from each built ticket's `.epf3/implement-tests/<n>.md` ledger, one per row.
The Review first lines are the brainstorm ledger's decisions marked `Review first: yes`. Drop a line
that would be empty.

## Ledger

`.epf3/oneshot/<slug>.md` in the main checkout, gitignored. The run guard reads its `Status:` line;
nothing else in it is machine-read.

```markdown
# One-shot: <scope>

Status: running | done | stopped
Stage: prereqs | design | spec | tickets | build wave <k> | try <k> | ship | report
Started: <timestamp>
Brainstorm: .epf3/brainstorm/<slug>.md
Spec: .epf3/spec/<slug>.md
Epic: #<e>

## Prereqs

<the preflight rows at the start, and what was fixed>

## Tickets

| # | Title | Blocked by | Stage | Result |
|---|---|---|---|---|

## Decisions

- <stage>: <what was decided for the user>. Chose <X> over <Y>: <why>. [review first]

Decision  #<n>  <the referral this thread ruled on, one line>
  Chose:    <what was ruled>
  Why:      <the brainstorm or spec line or logged decision that answers it>
  Rejected:
    - <option>. <why it lost>

The Decision block is for a ruling on a referral. The one-line shape is for the run's other
decisions and for each recommendation a ticket orchestrator took (`Recommendations taken`), written
under its ticket.

## Log

- <time> <stage>: <one line>

## Report
```

## Resume

`/one-shot <slug>` on a ledger that reads `running`, typically after a restart: run the prereqs
again (only `FAIL` rows block), then `run_guard.py start <slug> --take-over` when the run is bound
to a session that is gone. The user typing the command is the say-so. Continue from `Stage:` and
the skills' own ledgers, which each resume from their last line. In the build stage the epic
orchestrator's restart rule (`../implement/SKILL.md`, Epic orchestration) applies with the run
ledger as the decision ledger: a ticket the ledger records as held stays held and is not
re-dispatched, and its skipped dependents stay skipped; each other `in-progress`, unmerged
ticket gets a fresh `ticket-orchestrator`, a `waiting` one only once its blockers are `done`.
When the session brief lists unfinished dispatches, `/recover` comes first.

`done`: print the report again. `stopped`: say why; once the cause is fixed, the resume continues
where it stopped.

## The run guard

`hooks/run_guard.py`, wired by this file's frontmatter. Claude Code registers it when the user
types `/one-shot` and keeps it for the rest of that session; it acts only while
`.epf3/oneshot/active.json` names this session and the ledger reads `running`.

- **Approves tool calls**, so the run never waits on a permission prompt, after asking guard-git,
  guard-dispatch and the quarantine guard and passing on any denial they give. The quarantine
  guard's marker commands, and dispatches while the session is paused, are left to those guards. Deny and ask rules in settings still
  apply, and so do the few actions no permission mode auto-approves.
- **Denies** `AskUserQuestion`, and a short floor of credential and destructive commands (the
  machine's git config, the GitHub login, repository deletion, writes under `~/.ssh`). Force pushes
  are guard-git's.
- **Keeps the turn going** while the ledger reads `running`, except while background work is in
  flight or the session is paused. Claude Code ends the turn after eight continuations in a row
  with no tool call, which is the stall stop.

To end a run early, the user interrupts and says so: set `Status: stopped` with their reason, then
`run_guard.py end`. `run_guard.py status` shows what is bound.

## Formatting rules

- **Paths yes** in the ledger and the report.
- **No code bodies** in the ledger or the report. Commands, SHAs and ticket numbers are fine.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes.
