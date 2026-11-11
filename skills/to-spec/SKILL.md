---
name: to-spec
description: "Turn a settled design into the document that gets built from. Reads the brainstorm ledger and writes behaviour, the chronological flow of data, the constraints, and the options that lost. Asks nothing: every decision was already made. Ends in a document, never in code."
---

# To spec

The ledger records what was decided. The spec says what the thing does. Those are different
documents for different readers, and this skill turns the first into the second.

It asks no questions. Every decision it needs was made in `brainstorm`, and a question here means
either the ledger failed or this skill is about to invent something. Both are worth catching.

## Goals

1. **Say what the software does, in order.** Behaviour first, then the chronological path a piece
   of data takes through the system. An implementer who reads only this document knows what to
   build.
2. **Carry the losing options forward.** Implementation behaviour is recoverable from source code.
   Intent, rationale, and what was deliberately rejected are not. That is most of why this
   document exists at all.
3. **Leave nothing that cannot be checked.** Every requirement resolves to an observation someone
   could make. An adjective is not an observation.
4. **Survive a fresh context.** The reader has no transcript, no ledger, and no memory of the
   conversation that produced this.
5. **Hand `to-tickets` something it can cut up.** The spec is written for a task splitter, not for
   a planner. Scope and behaviour, never sequencing or timelines.

## Non-goals

- **Not an interview.** No questions, no clarifying rounds, no confirmation prompts. If the ledger
  does not answer something, that gap goes in `## Open questions` where the user can see it.
- **Not a designer.** A decision that is not in the ledger has not been made. Write it down as open
  rather than settling it here.
- **Not a plan.** No task breakdown, no ordering, no estimates. `to-tickets` owns that.
- **Not a codebase document.** No file paths, no function names, no module layout, no line numbers.
  The spec describes the software, not this checkout.
- **Not a commit.** The spec is written and reported. Committing is the user's call.

## Input gate

The input is a ledger path and nothing else. `.brainstorm/<slug>.md`. Do not read the transcript
even when it is sitting in context, because a spec that quietly depends on the conversation cannot
be regenerated and nobody finds out until it matters.

Read the ledger first, then check three things before writing a word.

**Status.** `greenlit` or `handed off` proceeds. `open` stops: say the design is not settled and
name the skill that settles it.

**Open questions.** Every entry under `## Open` must carry `resolved by recommendation at
greenlight`. Any that does not is an unanswered question, and it goes into the spec's own
`## Open questions` section rather than being decided here.

**Not yet sharp.** These are in scope and undecided by design. They are not defects and they are
not placeholders. Each becomes a question in `## Open questions`, phrased as a question so the
user's answer resolves it rather than sitting there as a comment.

If the ledger is missing, unreadable, or has no `## Decisions` section, stop and say so. Never
reconstruct a ledger from memory.

## Process

1. **Read the ledger in full.** Destination, goals, non-goals, out of scope, decisions with their
   rejected options, minor decisions, open, not yet sharp.

2. **Sort every decision into behaviour or constraint.** Behaviour is what the software does that
   someone could watch happen. A constraint is a shape the solution has to have. When a decision
   is both, write the behaviour and let the constraint say what it rules out.

3. **Trace the data.** Follow one piece of data from where it enters to where it leaves, in order,
   naming what changes it at each step. Do this for each distinct path. This section is usually the
   most useful thing in the document and it is the one no upstream template has.

4. **Write the spec** using the template below.

5. **Self-check** against the sweep in `## Before it ships`.

6. **Dispatch the reviewer.** `subagent_type: spec-reviewer`, payload per
   `spec-reviewer-prompt.md`, which is the round, both paths and nothing else. Do not name a model:
   the agent pins one and a model on the dispatch overrides it.

7. **Fix what the reviewer found**, send the one scoped re-review if it found anything, write the
   `Review:` header line, then report. `to-tickets` refuses a spec without it.

## The spec

Written to `.spec/<slug>.md`, gitignored, same slug as the ledger. Add `.spec/` to `.gitignore` if
it is not there.

````markdown
# Spec: <topic>

Source: `.brainstorm/<slug>.md`
Written: <YYYY-MM-DD>
Review: <approved | findings fixed | findings open> <YYYY-MM-DD>

## Problem

<What is wrong today, from the position of whoever suffers it. Two or three sentences. No
solution language.>

## Solution

<What will be true once this is built. Two or three sentences, still from the outside.>

## Behaviour

<Numbered requirements. Each one states what the software does in a sentence that could be
checked by watching it. Group them under subheadings when there are more than about eight.>

1. <The system does X when Y.>

   Given <starting state>, when <the thing happens>, then <what is observably true>.

### Failure and edge behaviour

<Numbered the same way. What happens when input is wrong, absent, duplicated, out of order, too
large, or arrives twice. What the user sees. What the system does not do. This section is not
optional and it is not a list of things to think about later.>

## Data flow

<The chronological path. One numbered sequence per distinct path through the system, each step
naming what arrives, what changes it, and what leaves. Where two paths converge or a step can be
reached from more than one place, say so at that step.>

**<Path name>**

1. <What enters, and from where.>
2. <What acts on it, and what it becomes.>
3. <Where it comes to rest, or what leaves.>

## Technical constraints

<Shapes the solution has to have, stated without naming this codebase. Data shapes, contracts
between parts, ordering and consistency requirements, limits, compatibility. Each one says what
it rules out, because a constraint that rules nothing out is decoration.>

- <Constraint.> Rules out: <what it forbids.>

## Rejected options

<Every option the design considered and killed, with the reason it lost. Carried from the
ledger's `Rejected:` lines. This section exists so nobody rebuilds something this design already
threw away, and it is the part of the document that source code cannot replace.>

- <Option.> Lost because <reason.>

## Out of scope

<Work ruled beyond this spec. Carried from the ledger. Each line says why it sits outside, so a
reader can tell a deliberate exclusion from an oversight.>

- <Thing.> <Why it sits outside.>

## Open questions

<Genuinely undecided, phrased as questions so an answer resolves them. Carried from the ledger's
`## Open` and `## Not yet sharp`. Say what each one blocks. If there are more than five, the
design is less settled than the greenlight suggested, and say that too.>

- <Question?> Blocks: <what cannot be built until this is answered.>

## Verification

<How anyone knows this works. The observations that would settle it, and the ones that would
show it is broken. Not a test plan and not a list of test files.>
````

## Writing rules

**Bounds, not adjectives.** "Fast", "robust", "gracefully", "reasonable", "user-friendly",
"intuitive", "scalable" all mean nothing and each one becomes a different implementation on a
different run. Replace every one with a number, a limit, or an observable outcome, or cut the
sentence. Be unforgiving about this: it is the single largest source of specs that build the
wrong thing.

**No vague pronouns, comparatives or loopholes.** "As far as possible", "where appropriate",
"if needed", and a "which" whose antecedent is two nouns back. Each of these resolves silently and
differently every time an agent reads it.

**Say what happens, not what should be considered.** "Handle the error case" is not a requirement.
Name the error, name what the user sees, name what the system does.

**Attach the reason to a rule the reader could talk themselves out of.** An implementer who knows
why a rule exists follows it in the cases the rule did not anticipate. One clause, not a paragraph.

**Normative keywords sparingly.** MUST and MUST NOT where breaking it breaks the software.
Everywhere else, plain declarative present tense. A document where everything is MUST ranks
nothing.

**No project-wide conventions.** Coding style, commit format, review process and stack idiom live
in `docs/CONTEXT.md` and `CLAUDE.md`. A spec that restates them buys nothing and goes stale twice.

**No rationale essays.** The reason a decision was made belongs in one clause beside it. A section
justifying the design is a document nobody reads and everybody has to review.

**Vocabulary is fixed.** Use the terms in `docs/CONTEXT.md` exactly. Introducing a synonym for a term
the glossary already owns is a defect, not a style choice. If the ledger settled on a word, that
word is the only word.

## Size

Target 3000 to 5000 tokens. Below that the spec is usually missing its failure behaviour or its
data flow. Above 8000, say so in the report and offer to split, because past that point the spec
starts costing the implementing agent more attention than it gives back, and a spec that takes
longer to review than the code it produces has negative value.

Neither number is a gate. The user overrides either one.

## Before it ships

Run this sweep against the finished document. Partial is a fail.

| Ground              | Passes when                                                       |
| ------------------- | ----------------------------------------------------------------- |
| Coverage            | Every ledger decision appears as behaviour, a constraint, or open  |
| Fidelity            | Nothing is asserted that the ledger does not support               |
| Non-resurrection    | No rejected option has come back as a requirement                  |
| Checkability        | Every requirement resolves to something someone could observe      |
| Failure             | Wrong, absent, duplicate and out-of-order input all have behaviour |
| Flow                | Every path has a start, an end, and no unexplained gap between     |
| Constraints         | Each one names what it rules out                                   |
| Vocabulary          | Glossary terms used exactly, no synonyms introduced                |
| Codebase silence    | No file paths, function names, or module layout anywhere           |

## Review

One dispatch to the `spec-reviewer` subagent, after the sweep passes and before anyone builds
against the document, and one scoped re-review after the fixes. `spec-reviewer-prompt.md` holds
the dispatch; the review contract is the agent's own system prompt.

The reviewer gets the spec and the ledger both, because a reviewer holding only the spec cannot
tell an invented requirement from a real one. It reads the spec first and paraphrases it before it
opens the ledger, which tests goal 4: a cold reading that comes out different from the ledger is a
finding. It has no editing tools, so it reports and never repairs.

Fix what it returns. Before acting on a finding, open what it cites. Findings it raises against the
ledger win, since the ledger is what the user actually agreed to. A finding whose citation does not
hold is ruled out with `Ruling: <what> - <why> - <cost if wrong>`, naming the spec or ledger line
that answers it, as `ship` does, and the ruling goes in the report. Evidence the reviewer could not
read, the conversation or a convention the ledger never recorded, rules out nothing: the finding
goes to the user. Never rule out a paraphrase the reviewer got wrong; a cold reader misread the
spec there, whatever was meant. You wrote the spec under review, and wanting to rule a finding out
is not evidence that it is wrong.

Then one re-review, only when something was fixed, scoped to the findings the fixes answered and
the sections they changed. Ruled-out findings and those sent to the user are not sent again: the
reviewer cannot see a ruling, so it could only call them `not addressed`. There is no second. A finding `not addressed` or `disputed` after it goes to the user in
the report, and the header reads `findings open`.

It answers `approved`, `findings`, or `blocked`. `blocked` means it could not read the ledger,
which makes the review void rather than passed: fix the path and dispatch again.

The dispatch fails outright if `spec-reviewer` is not installed in `.claude/agents/`. Say so and
stop. Never substitute a `general-purpose` reviewer, which can write and will edit the spec instead
of reporting on it.

## Staleness

Until `to-tickets` publishes, the spec is edited in place, and drift is the standing risk.

The ledger stops being authoritative the moment the spec is written. Later edits go into the spec
directly and the ledger is not updated to match, because two documents kept in sync is one
document more than anybody maintains.

Rerunning this skill on a ledger whose spec is not yet frozen regenerates the document and loses
every edit made since. Say that first and let the user choose.

**Once `to-tickets` publishes, the spec is frozen.** It adds a `Tickets:` line to the header, and
from then on nothing above the last addendum changes, because every ticket cites it. Change
arrives one of two ways:

- **Addendum.** Append `## Addendum <n> (<YYYY-MM-DD>)` holding only what is new, in the body's own
  sections: behaviour, failure behaviour, flow, constraints. Review it as usual, then invoke
  `manage-tickets` amend with the spec path. Rerunning this skill on the ledger of a frozen spec
  does exactly this: an addendum from what the ledger adds, never a regeneration.
- **Supersede.** When the change reverses anything the frozen spec says, an addendum would leave
  two sections that contradict each other. Write a new spec at `.spec/<slug>-v<n>.md` with
  `Supersedes: .spec/<slug>.md` in its header. `to-tickets` on the new spec retires the old
  tickets through `manage-tickets` supersede.

A spec with a `Clean room:` header was written by `clean-room`, not by this skill, and has no
ledger. Never rerun this skill on it and never edit it: its addenda come from
`/clean-room <slug> gap`, screened like the spec was.

When implementation contradicts a frozen spec, the worker reports it on the ticket
(`manage-tickets` divergence). Nobody edits the spec to match the code; a person chooses between an
addendum and a supersede.

## Report

```
SPEC WRITTEN

  Path       .spec/<slug>.md
  From       .brainstorm/<slug>.md
  Size       <n> tokens
  Behaviour  <n> requirements, <n> failure cases
  Flow       <n> paths
  Rejected   <n> options carried forward
  Open       <n> questions

  Review     approved | <n> findings: <k> fixed, <k> ruled out, <k> open | not run
  Re-review  <k> addressed, <k> not addressed, <k> disputed | none needed | not run

  <one line naming what the findings were, or "reviewer found nothing">
  <each ruling, and each open finding, one line apiece>

  Cold read  <the reviewer's paraphrase, verbatim: compare it with what you meant>

Not committed. Committing it is your call.
Next: /to-tickets .spec/<slug>.md
```

## Formatting rules

- **Links no.** They rot and nothing here is read in a browser.
- **Paths no.** Not to files, not to modules, not to directories. The one exception is the ledger
  path in the header, which is the document's own provenance.
- **Line numbers never.**
- **No code bodies.** A data shape or a contract written as a type or a schema is fine when prose
  would be less precise. A working implementation is not.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes, no arrow glyphs. Write `->` for an
  arrow.
