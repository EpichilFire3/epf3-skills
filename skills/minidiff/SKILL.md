---
name: minidiff
description: "The small-change path. Use for a change to a flow that already exists in this repo, contained enough that being wrong costs one revert: a flag, a copy fix, a guard, a field, a one-pattern edit. At most one round of questions. Bounces to brainstorm the moment the change stops being small."
---

# Minidiff

The fast lane. Everything that is not a small change goes through `brainstorm` instead, and this
skill's job is partly to work out which it is looking at.

The discipline is the same as `brainstorm`, compressed. Read the docs, check the repo, ask what
actually needs asking, recommend an answer to everything you ask, then make the change. What
shrinks is the number of round trips, not the rigour.

When `SB_RUN_ID` is set, read `../harness-mode/SKILL.md` first. The one question
goes out per `../harness-mode/gates.md`, `minidiff` row. There is no ledger to write: the next
run reads the files and runs the scope test again, then takes the answer.

## Scope test

All five must hold. Run this before anything else.

1. **The flow already exists here and you can read it.** Knowing the kind of app is not enough.
   If there is no existing flow to change, this is not a minidiff.
2. **One file, or a handful following one pattern already in the repo.**
3. **No new concept.** Nothing that needs a `docs/CONTEXT.md` entry that is not already there.
4. **No interface anyone outside this repo depends on.**
5. **Being wrong costs one revert.** No migration, no coordinated change, no data to backfill.

Any one of them fails, or you are unsure: **stop and say so.** Recommend `/brainstorm`. Do not
make the change and do not negotiate the scope test down.

## The ratchet

The scope test runs again continuously, not just at the start. Hidden size discovered mid-change
upgrades the path. Nothing downgrades.

Stop, revert what you have written, close the ticket (`manage-tickets`: a bounced minidiff closes
as not planned), and hand to `brainstorm` the moment any of these appear:

- You need a word that is not in `docs/CONTEXT.md`.
- The edit crosses a module boundary.
- Two designs are genuinely reasonable and picking wrong means a rewrite.
- You want a second round of questions.
- The file count grew past what the scope test allowed.
- The change reveals that something else is wrong, and fixing that is the real work.

Say it plainly:

> This is bigger than it looked. <what changed>. Stopping here and reverting. This wants
> `/brainstorm`.
>
> Next: /brainstorm <the change, in one line>

Bouncing up is a success, not a failure. A minidiff that quietly became architectural is the
expensive outcome.

## Process

1. **Read.** `docs/ARCHITECTURE.md` and `docs/CONTEXT.md` if they exist. The files the change touches.
   Whatever pattern the repo already uses for this kind of thing. Dispatch `Explore` when
   locating takes more than a couple of reads.

2. **Run the scope test.** State the verdict in one line before doing anything else.

3. **Ask, at most once.** Only what genuinely blocks the change and cannot be looked up.
   Usually this is zero questions. When there is a question, use the `brainstorm` format:
   options, a recommendation, and the trade-off.

   ```
   Q1. <title>

   <one or two sentences of framing>

     (a) <option>. <one line>
     (b) <option>. <one line>

   Recommendation: (a).
     Why: <reason>
     (a) Pro: <...> Con: <...>
     (b) Pro: <...> Con: <...>
   ```

   Wanting a second round means the scope test was wrong. Ratchet up.

4. **Decide the minors yourself and say so.** Same rule as `brainstorm`: a bounded, local,
   cheap-to-reverse choice gets made, not asked. List them in the report.

5. **File the ticket.** `manage-tickets` file: standalone, `origin=minidiff`, labelled
   `in-progress`. Before the first edit, because every commit has to name an issue and this change
   has none. After the scope test, so a change that fails it never gets a ticket.

6. **Make the change.** Follow the pattern that is already there. Do not refactor around it, do
   not improve neighbouring code, do not rename things on the way past. Anything the change did
   not require goes in the report as a suggestion instead.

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
change, in one line>`. In harness mode a run that ends on the question ends `Gate: <kind> <qid>`,
then `Next: none`.

## Pushback

Same standing instruction as `brainstorm`. The user wants the change to be right, not agreed with.
When the ask is based on something the code does not do, say so and name the file before making
any edit. When a smaller change would do the same job, propose it. One round of friction, then
their call stands.

## Non-goals

- **No commits.** Report the change and the trailer, and stop. The user's commit carries
  `Closes: #<n>`, and the ticket closes when that commit reaches the default branch.
- **No ledger, no spec, no design doc.** If the change needs one, it is not a minidiff.
- **No unrelated cleanup.** Report it, leave it.
- **No scope negotiation.** The scope test is not a starting position.
