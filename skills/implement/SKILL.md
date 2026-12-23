---
name: implement
description: "Build GitHub tickets published by to-tickets. Reads each ticket and the spec items it covers, follows the core, goal and stack profiles, edits, verifies with the repo's own commands, runs the code-unslop pass, commits on a local ticket branch with the issue trailers, and reports with evidence. Never pushes the branch: ticket branches stay on the machine. Writes no tests, asks no questions. It dispatches one implementer per ticket, a single ticket included, and carries each finished ticket on through implement-tests, run-tests and ship in the same run unless told `only`. `/implement epic <e>` is the epic orchestrator: it runs every wave of the epic through one ticket orchestrator per ticket and merges them itself, one at a time."
disable-model-invocation: true
---

# Implement

A ticket comes in. A committed local ticket branch with evidence goes out. The ticket is the requirement,
the spec is the authority it was cut from, the profile is how the code gets written, and the
repo's own commands are the proof.

It asks nothing. What the ticket and spec do not settle becomes a ruling, written down. What they
settle wrongly becomes a divergence, filed. What turns up on the way inside the ticket's covered
spec items is a typed commit on the ticket; outside them it is folded in when tiny, and otherwise
reported as Noticed and not edited, per `../manage-tickets/SKILL.md`, Discovered work.

Every `gh` command, label, marker, title, trailer and branch rule is in
`../manage-tickets/github.md`. Every ticket write goes through `../manage-tickets/SKILL.md`. Read
both once per session before the first write. Nothing here overrides them.

## Goals

1. **Every acceptance criterion is true at the last commit**, with the command that shows it.
2. **The diff is the smallest one that does that**, written the way the profile says.
3. **Nothing outside the ticket changed.**
4. **The timeline tells the story.** Claim, commits with trailers, blocked or divergence if they
   happened. Nothing else.
5. **A fresh session can pick the ticket up** from the ledger and `git log`, after a compaction
   or a crash.

## Non-goals

- **Not a test author.** `implement-tests` writes tests. This skill runs the ones that exist and
  never edits, skips or deletes one.
- **Not a reviewer.** `ship` reviews with fresh eyes. The self-check here is the unslop pass.
- **Not a merger.** The build ends at a committed ticket branch that never leaves the machine. The
  review, the merge and `manage-tickets` done belong to `ship`, which the Chain runs.
- **Not a spec or ticket editor.** Titles, criteria and spec text stay as written. The done
  comment, with its ticked boxes, is written by whoever merges.
- **Not a cleanup crew.** Pre-existing problems are folded in when tiny, otherwise Noticed
  (`../manage-tickets/SKILL.md`, Discovered work). Two are already parked as
  separate work: the repo-wide sensor run and the cleanup epic it produces.
- **Not the small-change lane.** Work without a ticket goes through `minidiff`, or through
  `manage-tickets` file first.

## Input

`/implement <n>`, `/implement <n> <m> ...`, or `/implement epic <e>` to build the epic's open
tickets and run the epic on until no ticket can start (Epic orchestration). Ticket numbers on the
checkout's repo, and nothing else. Never the conversation: an epic run reads it only to rule on a
referral.

The word `only` after the numbers (`/implement <n> only`) stops the run after the implement stage,
for this run only. Without it each ticket runs the Chain.

Resolve the repo, the default branch and the integration branch per `github.md` before reading a
ticket.

## Input gate, per ticket

`gh issue view <n> --json number,title,body,state,labels,parent`. Skip the ticket and say why when
any of these holds:

- The body has neither an `epf3:ticket` marker nor an `epf3:feedback` marker. Not ours; never
  written to.
- It carries `epf3:feedback` and is not scoped: no `epf3:ticket` marker on its first line, or no
  `## What to build` or no `## Acceptance criteria` section. Say `not scoped yet`; scoping is
  `manage-tickets` scope, and this skill never does it.
- It is closed, or labelled `done`.
- It is labelled `in-progress` and its claim comment names a branch you do not hold. Someone
  else has it. Your own claim with a ledger on disk is a resume, not a conflict: no new claim, and the worker is dispatched to resume (`worker.md`).
- Its `Covers` line names a spec that is missing or has no `Tickets:` header line. The spec is
  not frozen, so `to-tickets` did not finish.
- A spec `## Open questions` entry blocks one of the Behaviour items it covers. The ticket
  should not exist yet; report it.

An open blocker is not a skip: a blocker gates the merge, never the build (Chain). The frozen-spec
and open-questions checks stay, because a ticket builds only against a settled contract.

**An `origin=minidiff` ticket with no `Covers` line is accepted.** It is a change `minidiff` handed
over (on the user's word, or as a size pass), and its body (what changes, which files, the pattern, how to verify) is
the authority. The spec checks above do not apply; the claim and closed checks do.

**A scoped feedback issue is accepted the same way.** An issue carrying `epf3:feedback`, with an
`epf3:ticket` marker on its first line and both sections, is itself the ticket: working it never
cuts a second one. Its body and the ruling comments on it are the authority, there is no spec, and
the spec checks above do not apply; the claim and closed checks do, and a blocker gates its merge
like any ticket's. `Closes: #<n>` on the finishing commit closes the feedback issue, and no comment
on any other issue links to it.

## Mode

**`/implement epic <e>`** runs two levels: this thread is the epic orchestrator and each ticket's
chain runs in its own `ticket-orchestrator`. See Epic orchestration; the rest of this skill is the
Chain those orchestrators follow, and nothing of it runs on this thread for an epic run: the
claim, the input gate and the ledger of each ticket belong to its ticket orchestrator.
`/implement <n>` and `/implement <n> <m> ...` dispatch no ticket orchestrator.

**Dispatched, always.** One `implementer` per ticket, a single ticket included, each in
its own worktree, which the orchestrator makes. See Dispatch. The orchestrator
claims, makes the worktree, dispatches and reads reports, and edits nothing itself. There is no
inline mode.

**A ticket cut from a clean-room spec** (a `Clean room: clean` header) is dispatched like any
other. `guard-dispatch.py` refuses the dispatch from a session that ran `clean-room`, which is
the check that this session never read the original. The
spec's `Fixtures:` directory is part of the spec: the implementer reads it by absolute path in
the main checkout, like the spec.

## Ledger

`.epf3/implement/<n>.md` in the main checkout, never in a worktree, gitignored, one per ticket, kept by
the worker per `worker.md` and `ledger.md` and handed to it by absolute path, with the ticket's
worker sidecar `.epf3/implement/<n>.workers` and the visual audit's folder `.epf3/implement/<n>.visual/` beside it. An epic run adds `.epf3/implement/epic-<e>.md`, one per epic (Epic orchestration). When
the implementer escalation row is used, the orchestrator adds one line
`Escalation: implementer escalation, implement, <date>`, the record of the once-per-stage limit.

## Process

Claiming (Dispatch step 3) is the orchestrator's. Everything from the read to the report is the
`implementer` worker's, in `worker.md`: the worker reads it first, the orchestrator does not load
it. A branch reference named in this skill (`escalation.md`, `batch.md`) that
cannot be found is an install gap: stop and report it as
one, the way a missing agent is reported, and do not improvise the branch.

## Report

The worker writes the `IMPLEMENTED` block into the ledger (`worker.md`, Report). The orchestrator
prints that block from the ledger, with the `Status` row from the ledger's line 3 and the `Next:`
line by the rule below.

In the Chain a `done` or `done with concerns` report has no `Next:` line and the next stage
follows. Under `only` it ends with `Next: /implement-tests <n>`, every such ticket listed (a minidiff ticket lists `Next: /ship <n>` instead, as it has no tests stage). A
`blocked` or `divergence` report ends with `Next: none`.

A report's `Noticed` items marked `propose ticket` are put to the user in one batched question,
asked once, after the run's summary line, and it never pauses a stage. Nothing is filed unasked;
`manage-tickets` file runs only for what the user approves (a pauseless `/one-shot` run files them
itself, per Discovered work). A switch's removal ticket (core.md rule 10) is one of these
proposals.

## Dispatch

Every ready ticket, one included, from the frontier query in `github.md` or from the numbers given.

1. **Check the install.** `implementer` must be in `.claude/agents/` or `~/.claude/agents/`. If
   not, say so and stop. Do not fall back to `general-purpose` and do not run any ticket in
   the main thread. See `implementer-prompt.md` for why.
2. **Sequence the overlaps.** Tickets dispatched together, a blocker and its dependent included,
   can touch the same files. Two tickets whose `Covers` lines share a Behaviour item, or that name
   the same entity in `What to build`, run one after the other, not at once. Small same-shape
   tickets (the same field added in four places) are a batch: read `batch.md` now.
3. **Claim each ticket first**, per `manage-tickets`: it checks state, adds `in-progress`, and
   comments with the role (`implement worker`), the key and the branch name
   `<type>/<n>-<slug>`. Record the base SHA (`origin/<integration>` at the claim) and create the
   ledger. Workers never claim. A ticket whose
   ledger is already on disk under your own claim is not claimed again: dispatch the worker to
   resume.
4. **Make the worktree, then dispatch**, one per ticket, background. The orchestrator makes the
   ticket's worktree itself, before the dispatch, from the main checkout:
   `git worktree add -b <branch> .worktrees/<dir> origin/<integration>`, `<dir>` being the branch
   with each `/` replaced by `-`, so branch `fix/100-x` gets the folder `.worktrees/fix-100-x` and
   no parent folder is nested. A
   ticket whose branch `git worktree list` already shows in a worktree (a resume) keeps that one.
   **The epic's first ticket** (the lowest key; key order is dependency order) also takes the
   brainstorm's glossary and ADR edits: read `spec=<slug>` from the epic marker, then
   `.epf3/brainstorm/<slug>.md`. When it names a `Worktree:`, bring that worktree's changes under
   `docs/` into the ticket's worktree (`git -C <brainstorm worktree> diff HEAD -- docs`, untracked
   files included through `git add -N`, piped to `git -C <ticket worktree> apply --3way --index`),
   and commit them there as the branch's first commit, `docs: glossary and ADRs from the <slug>
   brainstorm`, with the trailers the implementer's commits carry (`Refs: #<n>`). Then check that
   the commit carries every path `git -C <brainstorm worktree> diff HEAD --name-only -- docs`
   lists; the changes now live in the commit, so discard the brainstorm worktree's duplicate copy
   of `docs/` only (`git -C <brainstorm worktree> reset -q -- docs`, `checkout HEAD -- docs`,
   `clean -fd -- docs`), remove the worktree with `git worktree remove` and its `docs/<slug>`
   branch with `git branch -d`, never with force, and delete the `Worktree:` line from the
   brainstorm ledger so a resumed first ticket does not run this clause again. Dispatch as usual;
   a worktree with no changes is only removed. A failed apply stops that ticket's dispatch, is
   reported, and leaves the brainstorm worktree as it is; a path the commit lacks, or a removal
   git refuses, leaves the worktree and branch in place and is reported, never forced. Later
   tickets of the epic have no such step.
   Never `isolation: worktree`: Claude Code's worktree lands under `.claude/worktrees/`, outside
   every rule that finds and cleans worktrees, and `guard-dispatch.py` refuses the call. The
   payload is from `implementer-prompt.md`: the ticket number, the repo, the worktree's absolute
   path, the branch, the integration branch, the spec path (none for an `origin=minidiff`
   ticket), the skill directory, and the ledger and worker sidecar paths. Never a summary
   of the conversation, never the other tickets' history.
5. **Carry on.** Read reports as they arrive. Waiting is bounded; between waits, list the live
   dispatches and chase any that finished without reporting.
6. **Handle the status.**
   - `done`: the ticket enters the Chain, or ends here under `only`.
   - `done with concerns`: read them. Correctness or scope concerns get a re-dispatch with the
     concern named. Observations stay in `.epf3/implement/<n>.md`, which ship's review package carries
     (Chain), and the ticket enters the Chain like `done`.
   - `needs context`: supply it and resume the same agent.
   - `blocked`: the worker already commented on the ticket, unless its report says it could not
     (a missing tracker section): then the orchestrator writes the `blocked` comment, per
     `manage-tickets`, before anything else. Classify and escalate: read `escalation.md` now.
   - `divergence`: the worker already commented. Stop that ticket. Tell the user.
7. **No fix loop here.** Review findings arrive from `ship`, which re-dispatches or bounces.
8. **Report** one block per ticket, as the Report section prints it, plus a summary line:
   `<n> done, <n> with concerns, <n> blocked, <n> divergence`. Under `only` each block ends with
   its `Next:` line; in the Chain it does not. In the Chain each ticket's implement block prints
   when its report arrives, and the summary line prints once, when every ticket has stopped or
   merged.

## Chain

A ticket whose implement report is `done` or `done with concerns` carries on in the same run, with
no `Next:` stop and no wait for the user. An `origin=minidiff` ticket has no spec, so its chain
skips implement-tests and run-tests and goes from implement straight to `ship`; `blocked` stops it,
reported, with nothing built inline. Every other ticket runs:

1. **`implement-tests <n>`**, per `../implement-tests/SKILL.md`.
2. **`run-tests <n>`**, per `../run-tests/SKILL.md`, which carries on into `ship` as its step 12
   says; ordering, gates and the word are that step's. Each chained ticket's run-tests is its
   own run for step 12, so a green ticket does not wait for the slowest.

Ship's reviewers read `.epf3/implement/<n>.md` through the `Evidence` line of their payload, so the
   implement report's concerns reach them there and nowhere else.

Every stage's report is printed as it arrives, and a passing stage's `Next:` line is dropped: the
next stage is the next step, not a suggestion. A merged ticket ends with all four reports
printed (implement, implement-tests, run-tests, ship); a minidiff ticket prints two (implement, ship).

**A blocker gates the merge, not the build.** A ticket whose blocker is open and not `done` runs
the stages above like any other, against the contract its spec defines. After a green `run-tests`
it stops `waiting on #<b>`, every such blocker named, before any ship work: no review package is
built and no reviewer is dispatched, because reviewers must read the final diff, which exists only
once the ticket has synced with its merged blocker. Standalone, that stop is ship's input gate
report (`../ship/SKILL.md`, Input gate), reached from run-tests' step 12; under a ticket
orchestrator it is the status `waiting` (`agents/ticket-orchestrator.md`). Once every blocker is
`done` the ticket enters `/ship <n>` (`/ship <n> ready` under an orchestrator), and ship syncs with
the target first, then runs its checks, then the review.

**A ticket stops at a real stop**: `blocked`, a divergence, red after run-tests' breaker
(`parked`), `held`, a deploy stop, `waiting on #<b>`, or `ready, awaiting review`. The run ends for that
ticket with the report of the stage that stopped, and that report's own `Next:` line. Ship's
`back to run-tests` is not one: run-tests starts again for that ticket at once and takes ship's red
result as its round, per `../run-tests/SKILL.md` step 12, and only its breaker ends that loop.

**Several tickets chain independently.** A ticket that stops stops only itself.

Worktrees: made by the orchestrator, Dispatch step 4, under `.worktrees/`. They are removed
after the merge (`ship`'s after-merge run, by `../setup-skills/cleanup-policy.md`), not here.
Every worktree shares the clone, so the local branch is visible to `implement-tests`, `run-tests`
and `ship` without a push.

## Epic orchestration

`/implement epic <e>`. This thread is the epic orchestrator. It claims, gates, builds, tests and
reviews nothing itself, and creates no `.epf3/implement/<n>.md`: each ticket's chain (the stages above
and `/ship <n> ready`) runs inside a `ticket-orchestrator` (`agents/ticket-orchestrator.md`), so
none of the stages' output reaches this thread, only the orchestrators' reports. Check the install
first: `ticket-orchestrator` must be in `.claude/agents/` or `~/.claude/agents/`; if not, say so and
stop, and never run a chain here instead. Each ticket orchestrator claims its ticket inside its
implement stage and runs implement's input gate there; this thread only reads the tickets' states on
GitHub.

**The epic ledger.** `.epf3/implement/epic-<e>.md`, gitignored, written by this thread alone; ticket
orchestrators never write it. Header per the epic section of `ledger.md`. Then one table row
per ticket (state: queued, running, waiting, ready, merged, referred, deploy stop, skipped), and the
decisions, each in this shape:

```
Decision  #<n>  <referral, one line>
  Chose:    <what was ruled>
  Why:      <the conversation line or spec item that answers it>
  Rejected:
    - <option>. <why it lost>
    - <option>. <why it lost>
```

The recommendations a ticket orchestrator took come back in its report (`Recommendations taken`);
write each under its ticket in the same ledger, as they arrive.

**The wave loop.** One-shot's build stage (`../one-shot/SKILL.md`, Stage 4) runs this loop with its
own overrides. A wave is every open ticket of the epic with no state label, blockers `done` or not:
a blocker gates a ticket's merge, never its build, so a blocked ticket builds while its blocker is
still in flight (most of its chain can run before the blocker lands, above all when the spec
defines the contract) and only its merge waits. The input gate's frozen-spec and open-questions
checks still apply, in each ticket's own orchestrator.

1. **Order the overlaps** the way Dispatch step 2 does for a whole wave. An epic run has no batches:
   each ticket gets its own ticket orchestrator. A ticket that overlaps another of the wave is not
   dispatched until the ticket it overlaps has merged.
2. **Read the machine level** before each dispatch: `epf3-slot --status`, the `level` line. While
   it reads `strained`, dispatch nothing new and read the level again after each wait; when
   `calm` or `busy`, dispatch. That is the only pacing: no cap on how many orchestrators run at
   once, every ticket of the wave minus the overlap-sequenced ones.
3. **Dispatch** one `ticket-orchestrator` per ticket, never claiming it, with the ticket number,
   in the background, and nothing else in the payload but a time-box override the user's ruling for
   this run set (its default boxes and run discipline are its own text). The ticket orchestrator claims inside its
   implement stage, and its pipeline agents are its own to dispatch.
4. **Handle each report as it arrives**; print it, the referrals and the rulings as they arrive.
   Write its recommendations to the epic ledger.
   - `ready`: read whether the target moved since the ticket went ready, per ship's check before a
     merge: the target's current head is not an ancestor of the ticket's head
     (`git merge-base --is-ancestor origin/<target> <branch>`, after a `git fetch`; the target's
     current head is the reference, the commit ship's sync merged in), so a commit that landed
     after that sync counts as moved, whether it came before or after the `ready` report.
     **Unmoved**: run
     `/ship <n>` with no word, which merges a `ready` stop without re-running the checks, pushes
     and runs the after-merge steps. **Moved**: resume that ticket orchestrator (never
     re-dispatch it) with the word that the target moved; it runs `/ship <n> ready` again and
     reports again; merge when the report is `ready` and the target is then unmoved, by the same
     check.
   - **One merge at a time.** Merges run one after another from this thread, never in parallel,
     and no ticket orchestrator merges or pushes. A ticket that reported `ready` while another
     merge was running waits its turn, and its moved check runs when its turn comes.
   - `waiting`: the report names the open blockers. Record the ticket `waiting` in the epic ledger.
     It is no referral and nothing is merged. After each merge of this thread, and again before
     the run ends, read the blockers of every `waiting` ticket (`../manage-tickets/github.md`,
     blocker state). When all of a ticket's blockers are `done`, resume its ticket orchestrator
     (never re-dispatch it) with the word that its blockers are done. It runs `/ship <n> ready`:
     sync with the target first, then the checks, then review, so the reviewers see the diff on
     top of the merged blocker. Its next report is handled like any other, a `ready` included.
   - `held`, `blocked`, `divergence`, `stopped`: a referral (next paragraph).
   - **A deploy stop** on `/ship <n>`: ship reports `ready, awaiting review`. Record it as a deploy
     stop and carry on. Passing it (`/ship <n> merge`) stays with the user; this run never does.
5. **Next wave** once every ticket of the current wave has merged or stopped; it holds the tickets
   that overlap sequencing or a strained machine kept back. A ticket with an open referral, at a
   deploy stop or `waiting` counts as stopped: the next wave goes ahead, and only the tickets
   overlap-sequenced behind it wait to start; they start once the answer lets it merge, in this
   run if that happens before the run ends. Its blocker-dependents are not held back: they build,
   and only their merge waits.
6. **The run ends** when no ticket of the epic can start and no orchestrator is live. Print the
   summary line `<n> merged, <n> waiting, <n> referred, <n> deploy stop, <n> skipped`, set the
   ledger `Status`, and say which tickets wait on the user and for what, and which on a blocker.

**The check-in.** At the run's start, before the first dispatch, schedule a recurring 30-minute
check-in with CronCreate (session-only; it fires while this thread is idle, which is where it waits
for reports). CronDelete it when the run ends (step 6), and when the run stops. Each check-in reads
the last line of every stage ledger (`.epf3/<stage>/<n>.md`) of each live ticket, one that is
dispatched and has not ended, and reports to the user each ticket whose last line has not changed
since the previous check-in or whose stage's `Started:` line is older than that stage's time box
(`agents/ticket-orchestrator.md`, Time boxes and runs): the ticket, the stage, the last line, the
minutes since the stage started. It rules and resumes nothing; the stall is the user's to read. It
is an instruction because Claude Code fires hooks on events, never on a timer. Where CronCreate is
unavailable, the same check runs each time a report arrives and before each dispatch.

**A referral.** The report's `Referral` is a brainstorm-format question. Rule on it yourself when
the conversation already answers it: write the `Decision` entry to the epic ledger, print the
ruling with a pointer to its entry (`.epf3/implement/epic-<e>.md`, `#<n>`), then resume the same
ticket orchestrator with the ruling. Otherwise put the question to the user in brainstorm
format (the situation, the options, a recommendation, the trade-off), and resume the same
orchestrator with the answer, then write the answer as a `Decision` too. Never decide a stop the
conversation does not answer, and never rule by taking the recommendation unasked. While the
referral is open the rest of the wave carries on.

**Restart.** After a restart the run continues when the user runs `/implement epic <e>` again
(one-shot's build stage continues by `/one-shot <slug>`, its Resume). Recompute the wave from the
tickets' states on GitHub (`done`, `in-progress`, open blockers) and the epic ledger, and
dispatch one fresh `ticket-orchestrator` for each `in-progress` ticket that has not merged and
that the ledger does not record as `referred`, `deploy stop` or `waiting`; it resumes from its
stage ledgers and runs no finished stage again. A `waiting` ticket is dispatched the same way once
all its blockers are `done`, and not before. A ticket whose referral was open is not dispatched: read the
referral from the stop in its stage ledgers, rule on it or put it to the user again as a
referral above says, and only then resume or re-dispatch that ticket with the answer. Tickets
the ledger records as `merged` are not touched.

## Formatting rules

- **Paths yes** in the ledger and the report. **Paths never** in ticket comments, per
  `to-tickets`; a comment names criteria and commits, not files.
- **Line numbers never.**
- **No code bodies** in the ledger or the report. Signatures and commands are fine.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is
  the one exception, per `github.md`.
