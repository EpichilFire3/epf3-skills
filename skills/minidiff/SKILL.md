---
name: minidiff
description: "The small-change path. Use for a change to a flow that already exists in this repo, contained enough that being wrong costs one revert: a flag, a copy fix, a guard, a field, a one-pattern edit. At most one round of questions. A change big only in files, with every decision plain, goes to an implementer instead. Bounces to brainstorm the moment a decision stops being small."
---

# Minidiff

The fast lane. A small change comes here, and so does one that is big only in files while every
decision in it is plain. Everything else goes through `brainstorm` instead, and this skill's job
is partly to work out which it is looking at.

The discipline is the same as `brainstorm`, compressed. Read the docs, check the repo, ask what
actually needs asking, recommend an answer to everything you ask, then make the change. What
shrinks is the number of round trips, not the rigour.

## Scope test

All five must hold, except that a plain change waives the second (below). Run this before anything else.

1. **The flow already exists here and you can read it.** Knowing the kind of app is not enough.
   If there is no existing flow to change, this is not a minidiff.
2. **One file, or a handful following one pattern already in the repo.**
3. **No new concept.** Nothing that needs a `docs/CONTEXT.md` entry that is not already there.
4. **No interface anyone outside this repo depends on.**
5. **Being wrong costs one revert.** No migration, no coordinated change, no data to backfill.

**Size alone does not fail a plain change.** When 1, 3, 4 and 5 hold and every decision the change
needs is trivial, criterion 2 is waived. A decision is trivial when the repo already answers it (a
pattern to copy, a doc, an earlier ruling) or when it is a minor in step 4's sense: bounded, local
and cheap to reverse. Within criterion 2 the change runs inline as usual. Past it, it is a size
pass: built through Handing off, and the pass is the go-ahead, so the user's word is not needed.
One decision that is not trivial and criterion 2 counts again.

Any one of them fails, or you are unsure: **stop and say so.** Recommend `/brainstorm`. Do not
make the change and do not negotiate the scope test down. The one exception is the user's word to
build it anyway: see Handing off.

A passing scope test stands in for the main thread's five-call estimate: an inline minidiff fits
under that boundary by this test, so it runs inline and is not stopped at its sixth call. A size
pass is never built on this thread, so it has no such exemption. The ratchet below still applies.

## The ratchet

The scope test runs again continuously, not just at the start. Hidden size discovered mid-change
upgrades the path. Nothing downgrades.

Stop, revert what you have written, close the ticket (`manage-tickets`: a bounced minidiff closes
as not planned; on the hand-off path see Handing off), and hand to `brainstorm` the moment any of
these appear. Only a ticket this run filed is closed. An issue step 5 claimed instead stays open
and its claim is released, on the hand-off path too: a `kind=blocked` comment saying why, then
`gh issue edit <n> --remove-label in-progress` (`github.md`, Writes, set state). Minidiff made the
claim, so it lifts it; left on, `in-progress` makes `implement` skip the issue as held by someone
else.

- You need a word that is not in `docs/CONTEXT.md`.
- The edit crosses a module boundary.
- Two designs are genuinely reasonable and picking wrong means a rewrite.
- You want a second round of questions.
- The file count grew past what the scope test allowed.
- The change reveals that something else is wrong, and fixing that is the real work.

When the only trigger is size (the file count grew, or the edit crosses a module boundary) and
every decision is still trivial, the change does not bounce: it becomes a size pass (Scope test)
and goes to Handing off.

Say it plainly:

> This is bigger than it looked. <what changed>. Stopping here and reverting. This wants
> `/brainstorm`.
>
> Next: /brainstorm <the change, in one line>

Bouncing up is a success, not a failure. A minidiff that quietly became architectural is the
expensive outcome. Without the user's word to build it anyway, a failed scope test and a tripped
ratchet both end this way, except a size pass, which goes to Handing off.

## Handing off

When the scope test fails, or the ratchet trips, and the user says to build it anyway (their
word, not yours to assume), or the change is a size pass (Scope test), it is built by an
implementer, never on this thread:

1. **Revert** every partial edit this thread made, so the tree is clean. The implementer builds
   from the integration branch in its own worktree.
2. **Settle the design here**, within the one round of questions the process allows. Designing is
   main-thread work; an implementer never settles design. If the design cannot be written
   without a second round of questions, stop: the change goes to `/brainstorm` whatever the user
   said, with the `Next:` line above.
3. **Write the design into the ticket.** One body shape: `What to build` carries what changes,
   which files and the pattern to follow (a path to copy from); `Acceptance criteria` carries how
   to verify, written Given/When/Then; `Demo` as usual. The body is the authority the implementer
   builds from; there is no spec. It goes in one of two places, after the check in `manage-tickets`
   file:
   - **An open issue covers the change.** It is the ticket, the one step 5 claimed included (the
     ratchet released its claim). `scope` it with that body and file nothing; `implement` claims it.
     `scope` takes a feedback issue; any other ticket's own body is its design.
   - **No issue covers it.** `manage-tickets` file, standalone, `origin=minidiff`, ready: no
     `in-progress` label, because work filed for later stays ready and `implement` claims it. On the
     ratchet path the ticket filed before the first edit (Process step 5) is a different ticket:
     close it as not planned, as the ratchet says, and file this fresh one carrying the design.
4. **Carry on into `implement <n>`** in the same run, with no `Next:` stop: read
   `../implement/SKILL.md` and follow it for that ticket; its input gate and Chain say how an
   `origin=minidiff` ticket, or a scoped feedback issue, is accepted and carried. A `blocked`
   implementer stops there and is reported; nothing is built inline.

This thread makes no edit of its own in this path.

## Process

1. **Read.** `docs/ARCHITECTURE.md` and `docs/CONTEXT.md` if they exist. The files the change touches.
   Whatever pattern the repo already uses for this kind of thing. Dispatch `Explore` when
   locating takes more than a couple of reads.

2. **Run the scope test.** State the verdict in one line before doing anything else. A size pass
   goes to Handing off from here.

3. **Ask, at most once.** Only what genuinely blocks the change and cannot be looked up.
   Usually this is zero questions. When there is a question, use the `brainstorm` format:
   options, a recommendation, and the trade-off.

   ```
   - Q1. <title>
     <one or two sentences of framing>
     - (a) <option>. <one line>
       - Pros: <...>
       - Cons: <...>
     - (b) <option>. <one line>
       - Pros: <...>
       - Cons: <...>
     - Recommendation: (a). Why: <reason>
   ```

   Wanting a second round means the scope test was wrong. Ratchet up.

4. **Decide the minors yourself and say so.** Same rule as `brainstorm`: a bounded, local,
   cheap-to-reverse choice gets made, not asked. List them in the report.

5. **File the ticket, or claim the one that exists.** First the check in `manage-tickets` file:
   an open issue that already covers the change is the ticket, so claim it and file nothing (a
   feedback issue as it stands: `scope` writes into one only on the hand-off). Otherwise
   `manage-tickets` file: standalone, `origin=minidiff`, labelled `in-progress`, naming the issues
   checked. Before the first edit, because every commit has to name an issue and this change has
   none. After the scope test, so a change that fails it never gets a ticket, except on the user's
   word to build it anyway (Handing off), where the ticket carries the design.

6. **Make the change.** Follow the pattern that is already there. Do not refactor around it, do
   not improve neighbouring code, do not rename things on the way past. Anything the change did
   not require goes in the report as a suggestion instead: a small fix noticed here gets no ticket.

7. **Verify.** Run the test or the check that covers what you touched. If there is no way to
   observe the change working, say that in the report rather than claiming it works.

8. **Report.** Do not commit. Committing is the user's call, and the report hands over the trailer
   the commit carries.

## Report

```
SCOPE
  Minidiff. <one line on why it passes the test.>

MINOR DECISIONS I MADE
  - <thing>. Chose <X> because <why>.

CHANGED
  path/to/file.ts   <what changed, one line>

VERIFIED
  <the command run and what it showed. "Not verified" and why, if there was no way to check.>

TICKET
  #<n> <title>. Commit with the trailer: Closes: #<n>, or run /ship to review, commit and land it.

NOTICED, NOT CHANGED
  <anything worth a separate piece of work>

Next: /ship <n>
```

A scope test that fails at the start ends the same way as a bounce: `Next: /brainstorm <the
change, in one line>`, unless the user said to build it anyway, which is Handing off.

## Pushback

Same standing instruction as `brainstorm`. The user wants the change to be right, not agreed with.
When the ask is based on something the code does not do, say so and name the file before making
any edit. When a smaller change would do the same job, propose it. One round of friction, then
their call stands.

## Non-goals

- **No commits on this thread.** On the inline path, report the change and the trailer, and stop. The user's commit carries
  `Closes: #<n>`, and the ticket closes when that commit reaches the default branch. On the
  hand-off path the implementer commits, never this thread.
- **No ledger, no spec, no design doc.** If the change needs one, it is not a minidiff.
- **No unrelated cleanup.** Report it, leave it.
- **No scope negotiation.** The scope test is not a starting position.
