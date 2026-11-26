---
name: diagnose
description: "Root-cause a bug that arrives as a log, a report or a bug ticket, and land a fix of the right size. Preserves and redacts the evidence; dispatches the debugger to reproduce it with a red loop, trace the causal chain, sweep for the same cause elsewhere and find the origin (introducing commit, ticket, spec item, why tests missed it); shows the findings at one gate; has the debugger apply the sized fix; verifies it here; has ship-reviewer judge the fix on its Fix axis; commits with a short RCA and Fixes, Refs and Closes trailers, with docs/MISTAKES.md updated in the same commit; leaves the fix branch local for ship."
disable-model-invocation: true
---

# Diagnose

A symptom comes in: a log excerpt, a report, a failing command, or a `bug` ticket. A committed fix
branch goes out, with one commit that says what was wrong, why this fix is the right one, which
ticket's work let the bug in, and which commit introduced it. Or, when the fix is not this skill's
to make, a diagnosis written on the ticket and a named next step.

The work is split three ways, because each part is corrupted by doing the one before it:

- The **`debugger`** agent investigates and, after the gate, fixes. An investigation fills a
  context with logs and instrumentation output; this skill gets one diagnosis block.
- **This skill** holds the gate, every ticket write, the mechanical verification, the commit and
  the mistakes record. It never takes the debugger's word for its own work: it re-runs the loop
  and checks the tree.
- **`ship-reviewer`**, on its Fix axis, judges whether the fix is the right size at the right
  layer. The author of a fix is the worst judge of it.

It asks one question, at the gate, and only when the invocation has not already answered it.

Every `gh` command, label, marker, trailer and branch rule is in `../manage-tickets/github.md`.
Every ticket write goes through `../manage-tickets/SKILL.md`. Commit shape is
`../ship/commits.md`. Read all three once per session before the first write. Research:
`.epf3/research/diagnose.md`.

## Goals

1. **The fix lands on the cause, not the symptom.** A causal chain with no gaps, from the logged
   failure back to one defect at a named place, before any source file changes.
2. **Every place the same cause lives is found,** and each is fixed, filed or ruled safe with the
   reason.
3. **The bug's origin is on record:** the introducing commit when it can be proven, the ticket and
   spec item behind it, the class of mistake, and why review and tests missed it.
4. **The fix is sized to the cause,** and someone who did not write it says so.
5. **Nothing is claimed that this run did not show.** Red before the fix, green after, the radius
   run and the wide run, all from this skill's own commands.
6. **The same mistake gets harder to make.** Recurring classes are counted and, on the second
   sighting, encoded in something that fails a build.

## Non-goals

- **Not the fix loop for work in flight.** A defect in a ticket still being built is part of that
  ticket (`manage-tickets`, bug), and `run-tests` owns it. This skill takes defects in done or
  closed work.
- **Not a merger.** It ends at a committed local branch. `ship` reviews Standards and Spec,
  merges it into the integration branch when its merge gate holds, and marks the
  ticket done. It stops for the user's `merge` instead when the push of `main` would deploy (a
  deploy stop), or when the user ran `/ship <n> ready`.
- **Not a spec editor.** A spec that does not decide becomes a divergence the user resolves.
- **Not a design session.** A bug that cannot be fixed inside the current design goes to
  `brainstorm` with the diagnosis.
- **Not incident response.** Mitigating production (rollback, restart, scale) is `devops`. Run
  this afterwards, on the captured evidence.
- **Not a change-request lane.** Behaviour that matches the spec is not a bug: `minidiff` or
  `brainstorm`.

## Input

- `/diagnose #<n>`: a `bug` ticket, or any ticket whose thread reports a defect.
- `/diagnose <path>`: a log file, a CI log, a captured payload.
- `/diagnose <text>`: a pasted log excerpt, a stack trace, a failing command, a description.

Two flags answer the gate in advance:

- `--fix`: apply a convergent fix without asking. A divergent or design outcome still stops.
- `--diagnose-only`: stop after the diagnosis and write it on the ticket.

Resolve the repo, the default branch and the integration branch per `github.md` first.
`<integration>` below is that branch: `development`, or `main` in a main-only repo.

## Input gate

Stop and say why when any of these holds:

- The ticket has no `epf3:` marker. Read it, never write to it; the new `bug` ticket links
  it.
- The ticket is `in-progress` with a claim naming a branch you do not hold.
- Nothing reproducible was given: no log, no command, no steps, no ticket thread. Ask for one
  artefact, once.

A closed ticket is not a stop. A bug in closed work is a new ticket (`manage-tickets` rule 6):
diagnose from its thread, and step 5 files the new one.

## Install check

- **`debugger`** in `.claude/agents/` or `~/.claude/agents/`, this skill linked at
  `.claude/skills/diagnose/` (its frontmatter `Stop` hook runs `hooks/check-debug-tags.py` from
  there), and the repo folder trusted by Claude Code (otherwise it skips the agent's frontmatter hooks). Missing: say so and stop before the dispatch.
- **`ship-reviewer`**, needed at step 10. Missing: say so at the start. The run may diagnose and
  fix, and it stops before the commit.

Never fall back to `general-purpose` or to the main thread for either role. The debugger's
checked write scope and the reviewer's missing `Edit` are what this skill is built on.

## Ledger

`.epf3/diagnose/<id>.md`, gitignored, with working files beside it in `.epf3/diagnose/<id>/`. `<id>` is the
ticket number when there is one, otherwise `<YYYY-MM-DD>-<slug>`. A ledger that starts without a
ticket is renamed to the ticket number when step 5 files one, because `ship` reads the diagnosis
ledger of a bug ticket by its number (`../ship/SKILL.md`, Input gate).

Header: input, repo, integration branch, base SHA, worktree, branch, ticket, debugger agent id,
reviewer agent id, skill directory. Then the evidence list, the debugger's `DIAGNOSIS` block
verbatim, the gate decision, the fix plan, every verification command with its summary line (the
radius block included), the review blocks verbatim, the rulings (`Ruling: <what> - <why> - <cost
if wrong>`), the mistakes change, the commit, and the report. Step 8's green adds a `Status:` line
at the top. The debugger appends its working notes under `## Debugger`.

If `.epf3/diagnose/` is not ignored, say so in the report and never stage it. `.gitignore` belongs to
`setup-skills`.

**Resume.** A ledger on disk means a previous run. Read it, then `git -C <worktree> status` and
`git -C <worktree> log`, and continue from the last line. The ledger is also the debugger's
memory when it cannot be resumed.

## Process

1. **Preserve the evidence.** Before anything runs again, copy every log, CI output and captured
   payload into `.epf3/diagnose/<id>/evidence/`, and fetch the ticket's full thread with
   `gh issue view <n> --comments`. A re-run can destroy the only copy. Redact on the way out:
   `<REDACTED>` for every token, cookie, `Authorization` header, connection string and personal
   field in anything shown or written outside `evidence/`.

2. **Make the worktree.** `git fetch origin`, then
   `git worktree add --detach .worktrees/diagnose-<id> origin/<integration>`, then at once the line
   `Worktree: diagnose <absolute path>` in the ledger (`../implement/ledger.md`, Body), which is how
   `check-debug-tags.py` and cleanup find it, and its dependencies
   per `../ship/checks.md`, Worktree dependencies. The bug is in done
   work, so it reproduces on the integration branch. The user's checkout and its uncommitted work
   are never touched. Record the base SHA.

3. **Diagnose.** Dispatch the `debugger`, blocking, per `debugger-prompt.md`, Diagnose. It follows
   `investigate.md` and returns the `DIAGNOSIS` block (`investigate.md`, Return) with a status.

4. **Check the diagnosis; do not take its word.**
   - `git -C <worktree> status --porcelain`: only test paths may differ from the base. A test
     path has a `tests`, `test` or `__tests__` directory component, or a basename `test_*.py`,
     `*_test.py`, `conftest.py`, or `*.test.*`, `*.spec.*` or `*.e2e-spec.*` for the JS and TS
     extensions. Anything else: revert it (`git checkout -- <path>`, or delete the untracked
     file), write the violation to the ledger, and dispatch again with it named. A second
     violation stops the run as `blocked`.
   - `python3 <skill dir>/hooks/check-debug-tags.py <worktree>`: no `[DEBUG-` tag left.
   - Run the loop command from the block yourself. It must be red, on the symptom the block
     names. Paste its summary line into the ledger. A green loop is a diagnosis without a
     reproduction: dispatch again, saying so.
   - Record `git hash-object` of every test file the debugger added or changed. The Fix phase may
     not touch them.

   Then route on the status:

   | Status | Means | Next |
   | --- | --- | --- |
   | `diagnosed` | chain, spread, origin and plan are in the block | step 5 |
   | `in-flight` | reproduces only on an unmerged ticket branch | stop. `Next: /run-tests <n>` for that ticket |
   | `not a bug` | the behaviour is what the spec says | stop, quoting the spec line. It is a change request |
   | `spec undecided` | nothing above the function name decides the expected behaviour | step 5 files the ticket, then `manage-tickets` divergence on it; stop |
   | `design` | the escalation table fired during the diagnosis | step 5, with design as the recommendation |
   | `cannot reproduce` | no loop could be built here | the named human step to `wizard`, or ask the user for the named artefact; then step 3 again |
   | `blocked` | the dispatch could not work | stop with the reason |

   `cannot reproduce` goes to the user only for what the agent cannot do: production logs it
   cannot reach, a browser session the user holds, a device. The block names which, and why.

5. **The gate.** Write the `DIAGNOSIS` block in full, in the same message as the question. Then,
   unless a flag already answered it, ask once:

   - **Fix now.** The plan as written, or with the user's change to it.
   - **Diagnosis only.** The user takes it from here.
   - **Design.** The cause is a wrong responsibility or interface, the requirement is wrong, or
     every candidate fix is a workaround. Offered only when the plan says `design`, and then
     first. A tactical fix alongside it only if the user asks, per `fixing.md`.

   Then the ticket, through `manage-tickets`:
   - Input was an open ticket: keep it.
   - The introducing ticket is still in flight (claimed, its branch not yet merged): keep that
     ticket and file nothing (`manage-tickets`, Discovered work, item 0). Fixing now commits a
     typed `fix:` commit under `Refs: #<orig>` on that ticket's branch, in the worktree its
     `.epf3/implement/<orig>.md` ledger records, with no claim; step 10 does not run, because the
     ticket's own `ship` reviews the commit.
   - Otherwise `bug`: the body opens `Follow-up to #<orig>.` with the introducing ticket from the
     diagnosis (left out when the origin has none). `What to build` names the spec item to
     restore, `Acceptance criteria` are that item's Given/When/Then plus "the regression test
     passes", and `Demo` is the loop command.
   - Fixing now: `git -C <worktree> switch -c fix/<n>-<slug>` (the uncommitted test comes along),
     then `manage-tickets` claim, role `diagnose`, naming that branch.
   - Diagnosis only, design, or spec undecided: `manage-tickets` diagnosis on the ticket, since no
     commit will carry the findings. Then the report, and stop.

   A ledger named by date and slug is renamed as soon as its ticket exists, whichever of the above
   ran: `mv .epf3/diagnose/<id>.md .epf3/diagnose/<n>.md` and `mv .epf3/diagnose/<id> .epf3/diagnose/<n>`, with
   `Ticket: #<n>` set in the header and a `Renamed from <id>` line in the body. `<id>` is `<n>` from
   here on, in every path this skill writes and hands to an agent. The worktree keeps the name it
   was made with: it is found by the path the ledger records.

6. **Fix.** Resume the same `debugger` per `debugger-prompt.md`, Fix, with the plan the gate
   approved. It follows `fixing.md` and returns.

7. **File what the fix does not cover,** before the commit, so the message can cite the numbers.
   Every variant the plan disposed of as `ticket`: the user approved the plan at the gate, so
   those tickets stand, except a variant inside the covered spec items of a ticket still in
   flight, which is a typed commit on that ticket. `manage-tickets` file, `discovered`, a sub-issue of the introducing
   ticket's epic when that is open, standalone otherwise. One ticket per independent cause, not
   one per site. A tactical fix's follow-up is filed with the variants, approved at the gate
   (`fixing.md`, A tactical fix).

8. **Verify, here.** Each command with its summary line into the ledger:
   - The test hashes from step 4 are unchanged. A changed hash: restore the recorded blob with
     `git checkout <blob> -- <file>` from the worktree, record the violation, and resume the
     debugger with it named.
   - **Red without the fix, green with it.** `git -C <worktree> add -N` every new file the fix
     added, then `git -C <worktree> diff --binary -- <non-test paths> > .epf3/diagnose/<id>/fix.patch`,
     `git -C <worktree> apply -R` it, and run the regression test: red, on the logged symptom.
     `git -C <worktree> apply` it back, and run it again: green.
   - The original, unminimised loop is green.
   - The stack profile's format check, lint and type check, picked by the detection table in
     `../implement/worker.md` step 3.
   - `check-debug-tags.py` over the worktree: clean.
   - **The radius run, then the wide run once, never the full run** (that belongs to a merge into
     main). `../implement/worker.md` step 6, Test runs, gives both, with `--base` the base SHA of
     step 2 and `--ticket <id>`; the radius block, the wide run's summary line and its `Suite`
     line go into the ledger. Both read a commit, not a working tree (the selector reads the head
     tree, the suite history keys a result by tree), so this bullet waits for step 11 and the
     green stands on the tree that ships. Zero failures in the radius run and a green wide run
     covering the tree is green: write `Status: green at <sha> tree <tree>` at the top of the
     ledger, as `run-tests` writes it (`../implement/ledger.md`, Header), `<sha>` being HEAD and
     `<tree>` its `git rev-parse HEAD^{tree}`, so `ship` can reuse it by tree.

   A failure goes back to the debugger as a failed fix. The third failed fix is a design signal
   (`fixing.md`): back to the gate, with design as the recommendation. A red radius or wide run
   after the commit is a failed fix too, and its repair is never a second commit: undo the commit
   with `git -C <worktree> reset <base SHA>`, which keeps the changes in the working tree, resume
   the debugger, then run this step's checks again, step 10's review again and step 11 again. The
   branch never carries a red commit or an unreviewed second commit, and ends as one reshaped
   commit (`../ship/commits.md`, Reshaping).

9. **The mistakes record.** Per `mistakes.md`: append a sighting to the matching class, add a class
   that passes the durable bar, and on a second sighting confirm the diff carries the mechanism.
   A guideline-origin bug also changes the guideline in the target repo. These are this skill's
   edits, made in the worktree, not the debugger's.

10. **Fix review.** Write the package, after `git -C <worktree> add -N` every new file:

    ```bash
    { git -C <worktree> diff --stat origin/<integration>; echo;
      git -C <worktree> diff -U10 origin/<integration>; } > .epf3/diagnose/<id>.diff
    ```

    Then one `ship-reviewer` dispatch on the Fix axis, per `reviewer-prompt.md`. Open what each
    blocking finding cites before acting on it; a citation that does not hold is dismissed with a
    ruling. Then one fix wave: `CODE` findings to the resumed debugger, all together; `SPEC` as a
    divergence; `DESIGN` back to the gate. Re-verify (step 8, without its suite bullet, which
    waits for the commit), then one re-review scoped to the findings. Anything still open after
    that is **held**: commit what exists on the local branch, a `manage-tickets` blocked comment
    naming the open findings, and no hand-off to `ship`.

11. **Commit.** Per `fixing.md`, The commit, and `../ship/commits.md`. Stage by path. A
    `prepare` fix is two commits, the refactor first. The regression test, the fix, the
    `docs/MISTAKES.md` change and any guideline change are one commit, never a separate red one. The
    hooks run; a failed hook means no commit was made. The branch is never pushed: it stays
    local until `ship` merges it (`../manage-tickets/github.md`, Branch flow). Then step 8's suite
    bullet, on the commit, and when it is red the commit goes back through steps 8 and 10 as step 8
    says. A held branch runs none, since nothing hands off to `ship`.

12. **Report.** Below. The worktree stays for `ship`. Then stop.

## Report

```
DIAGNOSED #<n>  <title>

  Status     fixed, committed | diagnosis only | design | divergence | held | blocked | not a bug | in-flight
  Branch     fix/<n>-<slug>, local. <k> commits: <sha> <subject> ...
  Root cause <one sentence>
  Origin     <class>. Introduced <sha12> ("<subject>") | unknown (<reason>). Ticket #<orig> | none
  Verified   regression red without the fix, green with it; loop green; radius <command> -> <summary line>; wide <command> -> <summary line>; green at <sha> tree <tree> | not run (held)
  Review     Fix axis: <verdict> | <k> findings -> <k> addressed, <k> held | not run
  Spread     <k> fixed here, <k> filed (#<m> ...), <k> ruled safe
  Mistakes   <class>: sighting <k> | new class <slug> | encoded: <mechanism> | none
  Profile    <the implement profile rule that caused it, and the change it needs> | none
  Filed      #<m> <kind> <title> ... | none
  Ledger     .epf3/diagnose/<id>.md

Next: /ship <n> | resolve the divergence on #<n> | /brainstorm with the diagnosis on #<n> | /run-tests <n>
```

The report ends with the one that applies.

A bug whose guideline is an `implement` profile rule traces to the skills repo, not the target
repo, so the profile's fix is reported under `Profile` and made there, separately.

## Formatting rules

- **Paths yes** in the ledger, the report, the commit body and the `DIAGNOSIS` block. **Paths
  never** in ticket bodies and comments, per `github.md`: the `diagnosis` comment names symbols
  and modules instead.
- **No code bodies** anywhere this skill writes. Signatures, commands, SHAs and one-line log
  excerpts are fine.
- **Redacted, always.** Nothing outside `.epf3/diagnose/<id>/evidence/` carries a secret.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in ticket titles is the
  one exception.
