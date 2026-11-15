---
name: implement
description: "Build GitHub tickets published by to-tickets. Reads each ticket and the spec items it covers, follows the core, goal and stack profiles, edits, verifies with the repo's own commands, runs the code-unslop pass, commits on a local ticket branch with the issue trailers, and reports with evidence. Never pushes the branch: ticket branches stay on the machine. Writes no tests, asks no questions. It dispatches one implementer per ticket, a single ticket included, and carries each finished ticket on through implement-tests, run-tests and ship in the same run unless told `only`."
disable-model-invocation: true
---

# Implement

A ticket comes in. A committed local ticket branch with evidence goes out. The ticket is the requirement,
the spec is the authority it was cut from, the profile is how the code gets written, and the
repo's own commands are the proof.

It asks nothing. What the ticket and spec do not settle becomes a ruling, written down. What they
settle wrongly becomes a divergence, filed. What turns up on the way is folded in when tiny, and
otherwise reported as Noticed and not edited, per `../manage-tickets/SKILL.md`, Discovered work.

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

`/implement <n>`, `/implement <n> <m> ...`, or `/implement epic <e>` to take the epic's frontier.
Ticket numbers on the checkout's repo, and nothing else. Never the conversation.

The word `only` after the numbers (`/implement <n> only`) stops the run after the implement stage,
for this run only. Without it each ticket runs the Chain.

Resolve the repo, the default branch and the integration branch per `github.md` before reading a
ticket.

## Input gate, per ticket

`gh issue view <n> --json number,title,body,state,labels,parent,blockedBy`. Skip the ticket and
say why when any of these holds:

- The body has no `epf3:ticket` marker. Not ours; never written to.
- It is closed, or labelled `done`.
- It is labelled `in-progress` and its claim comment names a branch you do not hold. Someone
  else has it. Your own claim with a ledger on disk is a resume, not a conflict: no new claim, and the worker is dispatched to resume (`worker.md`).
- A blocker that is open and not labelled `done`. `blockedBy` carries no labels; read each open
  blocker's labels (`manage-tickets/github.md`, blocker state).
- Its `Covers` line names a spec that is missing or has no `Tickets:` header line. The spec is
  not frozen, so `to-tickets` did not finish.
- A spec `## Open questions` entry blocks one of the Behaviour items it covers. The ticket
  should not exist yet; report it.

**An `origin=minidiff` ticket with no `Covers` line is accepted.** It is a change `minidiff` handed
over on the user's word, and its body (what changes, which files, the pattern, how to verify) is
the authority. The spec checks above do not apply; the claim, blocker and closed checks do.

## Mode

**Dispatched, always.** One `implementer` per ticket, a single ticket included, in the
background, each in its own worktree. See Dispatch. The orchestrator claims, dispatches and reads
reports, and edits nothing itself. There is no inline mode.

**A ticket cut from a clean-room spec** (a `Clean room: clean` header) is dispatched like any
other. `guard-dispatch.py` refuses the dispatch from a session that ran `clean-room`, which is
the check that this session never read the original. The
spec's `Fixtures:` directory is part of the spec: the implementer reads it by absolute path in
the main checkout, like the spec.

## Ledger

`.implement/<n>.md`, gitignored, one per ticket, kept by the worker per `worker.md` and
`ledger.md`. When the implementer escalation row is used, the orchestrator adds one line
`Escalation: implementer escalation, implement, <date>`, the record of the once-per-stage
limit.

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
itself, per Discovered work). A removal ticket the report names (core.md rule 10) is own-job work:
the orchestrator files it without asking.

## Dispatch

Every ready ticket, one included, from the frontier query in `github.md` or from the numbers given.

1. **Check the install.** `implementer` must be in `.claude/agents/` or `~/.claude/agents/`. If
   not, say so and stop. Do not fall back to `general-purpose` and do not run any ticket in
   the main thread. See `implementer-prompt.md` for why.
2. **Sequence the overlaps.** Frontier tickets wait on no blocker, but two of them can still
   touch the same files. Two tickets whose `Covers` lines share a Behaviour item, or that name
   the same entity in `What to build`, run one after the other, not at once. Small same-shape
   tickets (the same field added in four places) are a batch: read `batch.md` now.
3. **Claim each ticket first**, per `manage-tickets`: it checks state, adds `in-progress`, and
   comments with the role (`implement worker`), the key and the branch name
   `<type>/<n>-<slug>`. Record the base SHA (`origin/<integration>` at the claim) and create the
   ledger. Workers never claim. The orchestrator does not create the branch: the worker creates it
   in its own worktree from `origin/<integration>`. A ticket whose
   ledger is already on disk under your own claim is not claimed again: dispatch the worker to
   resume.
4. **Dispatch**, one per ticket, background, worktree-isolated, the payload from
   `implementer-prompt.md`. The payload is the ticket number, the repo, the branch, the
   integration branch, the spec path (none for an `origin=minidiff` ticket), the skill directory and the ledger path. Never a summary
   of the conversation, never the other tickets' history.
5. **Carry on.** Read reports as they arrive. Waiting is bounded; between waits, list the live
   dispatches and chase any that finished without reporting.
6. **Handle the status.**
   - `done`: the ticket enters the Chain, or ends here under `only`.
   - `done with concerns`: read them. Correctness or scope concerns get a re-dispatch with the
     concern named. Observations stay in `.implement/<n>.md`, which ship's review package carries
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

Ship's reviewers read `.implement/<n>.md` through the `Evidence` line of their payload, so the
   implement report's concerns reach them there and nowhere else.

Every stage's report is printed as it arrives, and a passing stage's `Next:` line is dropped: the
next stage is the next step, not a suggestion. A merged ticket ends with all four reports
printed (implement, implement-tests, run-tests, ship); a minidiff ticket prints two (implement, ship).

**A ticket stops at a real stop**: `blocked`, a divergence, red after run-tests' breaker
(`parked`), `held`, a deploy stop, `back to run-tests`, or `ready, awaiting review`. The run ends for that
ticket with the report of the stage that stopped, and that report's own `Next:` line.

**Several tickets chain independently.** A ticket that stops stops only itself.

Worktrees: the `Agent` tool's `isolation: worktree`, or, without it,
`git worktree add .worktrees/<branch> -b <branch> origin/<integration>`. Worktrees are removed
after the merge (`ship`'s after-merge run), not here. Every worktree shares the clone, so the
local branch is visible to `implement-tests`, `run-tests` and `ship` without a push.

## Formatting rules

- **Paths yes** in the ledger and the report. **Paths never** in ticket comments, per
  `to-tickets`; a comment names criteria and commits, not files.
- **Line numbers never.**
- **No code bodies** in the ledger or the report. Signatures and commands are fine.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is
  the one exception, per `github.md`.
