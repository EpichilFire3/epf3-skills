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
settle wrongly becomes a divergence, filed. What turns up on the way becomes a discovered ticket,
filed and left alone.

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
- **Not a cleanup crew.** Pre-existing problems become tickets. Two are already parked as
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
  else has it. Your own claim with a ledger on disk is a resume, not a conflict.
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

`.implement/<n>.md`, gitignored, one per ticket. Header and line formats per `ledger.md`, next to
this file (`Spec:` is `none` for an `origin=minidiff` ticket). Then the plan, the rulings, one progress line per step, the commands run
with their output summarised, and the report. When the implementer escalation row is used, one
line `Escalation: implementer escalation, implement, <date>`, the record of the once-per-stage
limit.

If `.implement/` is not ignored, say so in the report. Do not edit `.gitignore`; it belongs to
`setup-skills`. Commit by path (below), so an unignored ledger never lands in a commit.

**Resume.** A ledger for this ticket already on disk means a previous run (an old layout is read as
`ledger.md` says). Read it, then
`git log origin/<integration>..<branch>`, and continue from the last progress line. Trust the
ledger and the log over memory.

## Process

The `implementer` worker runs these steps, one ticket per worker; the orchestrator runs only
Dispatch. Step 1 is done by the orchestrator before the dispatch.

1. **Claim.** `manage-tickets` claim: it checks state, adds `in-progress`, and comments with the
   role (`implement worker`), the key and the branch. Branch
   `<type>/<n>-<slug>` from `origin/<integration>`. Record the base SHA. Create the ledger.

2. **Read**, in this order, and write what was found to the ledger.
   - **The ticket**: `What to build`, `Acceptance criteria`, `Covers`, `Out of scope`.
   - **The spec, narrowed.** An `origin=minidiff` ticket has none; skip this item, the body is the
     authority. Otherwise the Behaviour and Failure items named in `Covers`, the Data flow
     paths that touch them, `Technical constraints` in full, `Rejected options` in full, and
     `Open questions`. Not the rest. The ticket is what gets built; the spec says how the
     behaviour must hold and what was already thrown away. Never re-slice it.
   - **`docs/CONTEXT.md`** for names, when it exists. Glossary terms exactly.
   - **The map.** `docs/ARCHITECTURE.md` and `.recon/index.md` per `recon`'s read rules: narrow, then
     read the real files. When locating takes more than a couple of reads, search with your own tools (the trail map tools, Grep, Glob); a fact the repo does not reveal is a `needs context` report.
   - **The neighbours.** For every kind of file the change will touch, the two nearest siblings,
     in full. This is the rule the profile emphasises and it happens before any planning.
   - **The helpers.** Search by name and in the shared folders for anything you are about to
     write. Record what exists and what you checked.

3. **Load the profiles.** Three layers, in this order, all next to this file.

   `profiles/core.md`, always. How code is written, in any language.

   Then the goal profile, by what the change the ticket asks for runs on:

   | The change runs | Goal profile |
   | --- | --- |
   | on a server: request handlers, services, queries, migrations, jobs, auth | `profiles/backend.md` |
   | in a browser: pages, components, hooks, client state, styles | `profiles/frontend.md` |
   | both, because the repo holds both halves or the ticket crosses | both, backend first |
   | neither: a script, a CLI, a library with no caller outside itself | neither, and say so in the report |

   Then exactly one stack profile, by detection:

   | Found | Profile |
   | --- | --- |
   | `@nestjs/core` in `package.json` dependencies | `profiles/typescript-nestjs.md` |
   | `fastapi` in `requirements.txt` or `pyproject.toml` | `profiles/python-fastapi.md` |
   | `next` in `package.json` dependencies | `profiles/typescript-nextjs.md` |
   | `vite` in `package.json` and no `next` | `profiles/typescript-react-vite.md` |
   | none of these | core and the goal profile alone, and say so in the report |

   The goal profile says what backend or frontend work has to get right whatever the framework.
   The stack profile says how this framework does it, and wins where the two are specific about
   the same thing. Neither overrides a security or correctness rule in the goal profile.

   Repo-local rules under `.claude/rules/` load on their own when a matching file is read. The
   ticket says what, the profile says how. Where the profile and the repo's existing code
   disagree, the profile wins for the code you write, and the disagreement becomes a discovered
   ticket. The repo decides only where the profile is silent, by its majority pattern.

4. **Plan the diff.** Into the ledger, before the first edit.

   ```
   PLAN #<n>
     Touch    <path>   <what changes>
     Add      <path>   why a method on <existing file> did not do; sibling copied: <path>
     Reuse    <helper> from <path>
     Schema   <migration yes/no; generated files to regenerate>
     Idioms   <framework APIs in the profile's docs-first list, and the version checked>
     Verify   <commands>
     Budget   ~<lines>, <files>. Over 500 lines or 10 files: said here, never split silently.
   ```

   Ambiguity gets a ruling, not a question: `Ruling: <what> - <why> - <cost if wrong>`. The
   only stops are an irreversible operation, a security-sensitive action, a side effect outside
   the worktree, and a ticket so broken that every path is a guess. Those become blocked.

5. **Edit.** Follow the plan and the profile. A deviation from the plan is written to the ledger
   as a ruling before it is made. Nothing outside the plan.

6. **Verify.** The stack profile's commands: format, lint, type check, focused tests for what
   changed, the regeneration command for any generated file. With no stack profile, only the
   format, lint and type commands the repo defines itself (its `package.json` scripts, the tool
   config in `pyproject.toml`, a Makefile), run as written; none defined, none run, and the
   report says so. Never add a rule flag the repo's config does not set (`--select`, `--ignore`,
   `--max-line-length`). The full suite once at the end,
   never after every edit. Summarise output into the ledger. A wrong test is a divergence, not an
   edit. "Not verifiable" is a legal line in the report, with the reason.

7. **Unslop.** `unslop-code.md`, next to this file, over `git diff <base>...HEAD` and the
   working tree. Fix what the diff introduced. Report what it did not.

8. **Commit.** Shaped per `../ship/commits.md`: one logical change per commit, a
   refactor before the behaviour it enables, each commit building on its own. Subject in the
   repo's style; a body that says why;
   `Refs: #<n>` on every commit and `Closes: #<n>` on the one that finishes the ticket; the
   co-author line the project conventions require. Commit by path, never `git add -A` or
   `git add .`. `git status --porcelain` is empty before the closing commit except for the
   ledger directory. Never push the branch: it stays local until `ship` merges it into the
   integration branch (`../manage-tickets/github.md`, Branch flow). Never squash or rebase.

9. **Report.** Below. Then stop. The ticket stays `in-progress` until `ship` merges the branch and its after-merge run marks it done.

## Discovered work, divergence, blocked

- **Something wrong that the ticket did not ask about**: `manage-tickets` file, `discovered`,
  a sub-issue of the epic. Do not fix it. This includes every place where the code you read
  disagrees with the profile.
- **The ticket or the spec says something the code cannot or must not do**: `manage-tickets`
  divergence. Stop on this ticket. Never reword the ticket, never edit the spec.
- **Cannot continue**: `manage-tickets` blocked, with what would unblock it. Stop on this
  ticket. Other tickets continue.

## Report

```
IMPLEMENTED #<n>  <KEY> · <title>

  Status     done | done with concerns | blocked | divergence
  Branch     <branch>, local. <k> commits: <sha> <subject> ...
  Base       <sha>
  Criteria
    - [x] Given <...>, then <...>.  Evidence: <command>, <what it printed>
    - [ ] Given <...>, then <...>.  Not verified: <why>
  Files      touched <n>. added <n>: <path> (sibling <path>; <existing file> checked because <why>)
  Rulings    <n>. <one line each>
  Unslop     fixed <n> in the diff. pre-existing, filed: #<m> ...
  Discovered #<m> <title> ...
  Ledger     .implement/<n>.md

Next: /implement-tests <n>
```

`done with concerns` when every criterion holds but something in the diff or the ticket deserves
a second look, named. Never `done` with an unticked criterion and no reason.

In the Chain a `done` or `done with concerns` report has no `Next:` line and the next stage
follows. Under `only` it ends with `Next: /implement-tests <n>`, every such ticket listed (a minidiff ticket lists `Next: /ship <n>` instead, as it has no tests stage). A
`blocked` or `divergence` report ends with `Next: none`.

## Dispatch

Every ready ticket, one included, from the frontier query in `github.md` or from the numbers given.

1. **Check the install.** `implementer` must be in `.claude/agents/` or `~/.claude/agents/`. If
   not, say so and stop. Do not fall back to `general-purpose` and do not run any ticket in
   the main thread. See `implementer-prompt.md` for why.
2. **Sequence the overlaps.** Frontier tickets wait on no blocker, but two of them can still
   touch the same files. Two tickets whose `Covers` lines share a Behaviour item, or that name
   the same entity in `What to build`, run one after the other, not at once. Small same-shape
   tickets (the same field added in four places) go to one implementer as one batch.
3. **Claim each ticket first**, per `manage-tickets`. Workers never claim. The claim comment
   names the branch the worker will create.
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
   - `blocked`: the worker already commented on the ticket. Classify and escalate per
     `implementer-prompt.md`, Escalation.
   - `divergence`: the worker already commented. Stop that ticket. Tell the user.
7. **No fix loop here.** Review findings arrive from `ship`, which re-dispatches or bounces.
8. **Report** one block per ticket, in the shape above, plus a summary line:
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
