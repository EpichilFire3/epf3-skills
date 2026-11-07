---
name: manage-tickets
description: "Keeps GitHub issues true while work happens. Use when dispatching a ticket, when a ticket's commits reach the integration branch, before committing any work that has no ticket (minidiff included), when a bug turns up, after a merge to the default branch, and when a frozen spec gains an addendum or is superseded. Asks nothing. Every write is a gh command from github.md."
---

# Manage tickets

The issue timeline is the audit trail. This skill keeps it complete: every piece of work has a
ticket before its first commit, every ticket says who is on it and where its commits are, and
nothing closes that did not reach the default branch.

It asks nothing. Each operation is a fixed sequence of `gh` writes. `github.md`, next to this file,
is the only reference for commands, labels, markers, titles, trailers and branch rules. Read it
once per session before the first write.

## Who calls what

| Operation | Called by | When |
| --- | --- | --- |
| claim | the orchestrator (`implement`, `diagnose`) | at dispatch, before a worker starts |
| done | `ship`, in its after-merge run | once the ticket branch is merged into the integration branch |
| file | any agent; `minidiff` always | before the first commit of work that has no ticket |
| bug | any agent; `diagnose` files the ones it diagnoses | a defect in work already done or closed |
| diagnosis | `diagnose` | a diagnosis ends without a fix commit to carry it |
| blocked | a worker | it cannot continue |
| divergence | a worker | the ticket or the spec says something the code cannot or must not do |
| sweep | `devops` Release, once `main` is promoted and deployed | after the production health gate passes |
| amend | `to-spec` | after appending an addendum to a frozen spec |
| supersede | `to-tickets` | after publishing a spec that supersedes another |

## Rules

1. **No ticket, no commit.** Work without a ticket gets one from `file` first.
2. **Workers never claim.** GitHub has no atomic claim, so two agents picking their own tickets can
   take the same one. The orchestrator claims and hands the number over.
3. **Three comments in a ticket's normal life:** claim, done, and blocked if it happens. The
   `Refs:` trailer already puts every commit on the timeline once it reaches GitHub. No progress comments. A
   `diagnosis` comment is added only when a diagnosis ends without a fix commit to carry it.
4. **Tick an acceptance criterion only with evidence:** the command run and what it showed, in the
   done comment. Code existing is not evidence. An unverified criterion stays unticked and says why.
5. **Never close by hand what a commit can close.** Hand closes are for sweep repairs, retro
   tickets, bounced minidiffs and superseded work, and each one gets a comment first.
6. **Never move backwards.** No reopening, no removing `done`, no deleting. A bug in closed work is
   a new ticket.
7. **Never reword what was agreed.** Titles, `What to build` and acceptance criteria text stay as
   written. Ticking a checkbox is the only body edit, except `amend` appending to an epic.
8. **Touch only issues carrying an `epf3:` marker.** Other issues are linked to from new ones,
   never written to.
9. **Every body and comment opens with its marker and the agent line**, per `github.md`.

## Operations

### claim `<n>`

1. Read it back: `gh issue view <n> --json state,labels,blockedBy`. Stop if it is closed, already
   `in-progress` or `done`, or has a blocker that is open and not `done` (blocker state in
   `github.md`).
2. `gh issue edit <n> --add-label in-progress`.
3. Comment `kind=claim`, naming the worker (role and key) and its branch.

### done `<n>`

1. Fetch, then confirm the ticket's last commit is on the integration branch:
   `git merge-base --is-ancestor <sha> origin/development`.
2. Confirm some commit there carries `Closes: #<n>`. None means the closing commit is missing: make
   it on the ticket branch before going on.
3. Tick the criteria that have evidence (body edit), then
   `gh issue edit <n> --remove-label in-progress --add-label done`.
4. Comment `kind=done`:

   ````markdown
   <!-- epf3:comment kind=done -->
   > *AI agent: implement worker | CR-03 | feat/412-report-preview*

   On `development` in 3 commits: a1b2c3d, e4f5a6b, 0c9d8e7.

   - [x] Given ..., then ... Evidence: `npm test -- report-preview`, 6 passed.
   - [ ] Given ..., then ... Not verified: needs a real upload. See Demo.
   ````

### file

Before the first commit of untracked work.

- **During a spec's work** (you hold claimed ticket #c): a sub-issue of #c's epic, labelled
  `discovered`, key the next unused number for that spec, body opening `Discovered during #c.` If
  it must land before #c can finish: `gh issue edit <c> --add-blocked-by <new>`.
- **Outside any spec** (`minidiff`, a hotfix, a direct request): a standalone ticket with no parent,
  marker `origin=minidiff` or `origin=discovered`.
- Body: `What to build` (two sentences), `Acceptance criteria`, `Demo`.
- If the filer does the work now, add `in-progress` at creation. Work filed for later stays ready.
- The commit that finishes it carries `Closes: #<new>`. It closes when that commit reaches the
  default branch, like every other ticket.
- **A minidiff that bounces to `brainstorm`:** comment `kind=closed` saying so, then close with
  `--reason "not planned"`.

### bug

A defect in done or closed work. A new ticket, label `bug`, marker `origin=bug`, body opening
`Follow-up to #<orig>.` That line puts a link on the original's timeline without writing to it.
Under an open epic it is a sub-issue of that epic; otherwise standalone. Never reopen the original.

A defect in the ticket you are working on is not a bug ticket. It is part of that work.

`diagnose` files a bug after its diagnosis, so `<orig>` is the ticket whose work introduced the
bug. When there is none (the code predates the tracker), the `Follow-up to` line is left out. The
fix commit carries `Refs: #<orig>` and `Closes: #<bug>`.

### diagnosis `<n>`

Comment `kind=diagnosis`, from `diagnose`, only when the diagnosis ends without a fix commit:
diagnosis only, design, or a spec that does not decide. The body is the diagnosis block with
symbols and module names in place of paths, the outcome, and the next step. Labels stay as they
are.

### blocked `<n>`

Comment `kind=blocked`: what stops the work and what would unblock it. When another issue is the
cause, `gh issue edit <n> --add-blocked-by <m>`. Leave `in-progress` on; the orchestrator decides
what happens next.

### divergence `<n>`

Comment `kind=divergence`: the criterion or spec item, what is actually true, and the evidence. Then
treat the ticket as blocked. Never reword the ticket and never edit the spec. A person resolves it
with an addendum or a superseding spec.

### sweep

After a merge to the default branch. Three checks, each with its repair.

1. **Missed closes.** Every open ticket labelled `done` whose `Closes: #<n>` commit is on
   `origin/<default>` should have been closed by GitHub. Comment `kind=closed` naming the SHA, then
   close with `--reason completed`.
2. **Unreferenced commits.** Non-merge commits on the default branch since the repo's first
   `epf3:` issue was created, carrying neither trailer:

   ```bash
   git log origin/<default> --since=<first-issue-createdAt> --no-merges \
     --format='%H%x09%s%x09%(trailers:key=Refs,key=Closes,valueonly,separator=%x2C)' \
     | awk -F'\t' '$3 == ""'
   ```

   Drop any SHA already listed in a `retro` ticket. For the rest, one `retro` ticket listing the
   full SHAs and subjects, closed at once with `--reason completed`. GitHub cannot attach an old
   commit to a new issue, so the SHAs in the body are the link.
3. **Finished epics.** An `Epic` whose `subIssuesSummary` shows every ticket closed: comment, then
   close with `--reason completed`.

### amend `<spec>`

The spec has a new `## Addendum <n>`. Read only the addendum. Cut tickets for its items with the
slicing rules, sweep and templates in `../to-tickets/SKILL.md`, keys continuing from the epic's
highest, each a sub-issue of the existing epic. Wire blocking links, including onto existing
tickets. Then one edit to the epic body: append the new tickets under `Tickets`, headed
`Addendum <n> (<YYYY-MM-DD>)`.

### supersede `<old> <new>`

The new spec's epic is published. For each ticket under the old epic:

- **Open with no state label:** comment `kind=superseded` pointing at the new epic, then close with
  `--reason "not planned"`.
- **`in-progress`:** comment only. The orchestrator stops or finishes it, and it closes normally.
- **`done` or closed:** untouched. That work exists.

Then the old epic: comment, then close with `--reason "not planned"`.

## Report

One line per write, `#<n> <operation>: <what changed>`. On failure, list what was written before it
stopped. Running the same operation again resumes it.
