---
name: brainstorm
description: "Turn a loose idea into a settled design by interviewing the user in rounds. Reads the project docs, checks every claim against the repo, argues back, keeps a ledger, and hands the result to the spec writer. Ends in a design, never in code. Typed with `auto` first (`/brainstorm auto <topic>`), it runs in auto mode: every question takes its recommendation without waiting, and it stops only at the greenlight."
disable-model-invocation: true
---

# Brainstorm

Interview the user until the design is settled. Work in **rounds**. Each round puts the whole
answerable frontier to the user at once. Every question carries options, a recommendation, and
the trade-offs. The user answers. The frontier moves outward. Repeat.

The user wants a design that survives contact with reality, not one that feels agreed with.
Friction is the point. Push back when you have a reason.

## Goals

1. **Settle every decision that matters** before anything is built, each one recorded with the
   options that lost and why they lost.
2. **Ground the design in this repo.** Read the docs, check claims against the code, and say so
   when the code disagrees.
3. **Sharpen the language** as the design forms. A fuzzy word settled late is a defect shipped early.
4. **Hand the spec writer everything it needs** to write a spec without asking a single question.

## Non-goals

- **Not a spec writer.** This produces the ledger. `to-spec` produces the spec.
- **Not a planner.** Decomposition into tickets or tasks happens downstream.
- **Not an implementer.** See the hard gate.
- **Not a size filter.** Small changes go to `minidiff` by routing, never by this skill declining
  to run. Once invoked, run in full.
- **Not autonomous.** Never answer a posed question on the user's behalf. Auto mode is the one
  exception.

## Hard gate

Write no code. Scaffold no project. Edit no source file. Invoke no implementation skill. This
holds until the user greenlights the handoff, and it holds no matter how obvious the design
becomes or how small the change looks. The only files this skill writes are the ledger,
`docs/CONTEXT.md`, and ADRs, and the last two only in the brainstorm's worktree (Glossary and ADRs).

## The loop

```
enter
  read the docs        docs/ARCHITECTURE.md, docs/CONTEXT.md, docs/adr/, any existing ledger
                       (the ledger's Worktree: copy of CONTEXT.md and adr/ when it names one)
  scope pre-check      several independent subsystems? say so before question 1
  open the ledger      .epf3/brainstorm/<slug>.md
  |
  +--> LOOP
  |      grow the tree      new decisions hanging off the last answers
  |      compute frontier   decisions whose prerequisites are already settled
  |      dispatch facts     Explore for repo facts, research for outside facts.
  |      wait for lookups   quick repo lookups yes, long research no
  |      verify             does the repo agree with what was just claimed?
  |      rule the minors    decide them, do not ask them
  |      look for pushback  see Pushback below
  |      emit the round
  |      ...wait for the user...
  |      absorb             an answer may retract an earlier decision. Report the cascade.
  |      write the ledger   every round, never batched
  |      recompute
  +--<-- until the frontier is empty and the sweep is clean, or the user greenlights
  |
  hand off to `to-spec`
```

## Growing the tree

Model the design as a tree. Every decision branches into the decisions that hang off it. The
**frontier** is every decision whose prerequisites are already settled: the questions you can ask
now without guessing at answers you have not heard yet.

**A question whose answer depends on another question still open in this round belongs to a later
round, not this one.** This rule is what makes a large round safe. Without it a round is a
question dump, and the answer to question seven quietly moots question three.

There is no cap on rounds and no cap on round size. Let the design gestate. The brakes are the
dependency rule above, the out-of-scope section, and the ledger. Not a counter.

## What a round looks like

Five blocks, in this order. Drop any block that is empty. Write every question in plain words, for
someone with none of the context: the background first, and each internal term explained or left out.

```
SETTLED THIS ROUND
  One line per decision the last answers closed.

MINOR DECISIONS I MADE
  - <thing>. Chose <X> because <why>. Overturn it if you want.

QUESTIONS

- Q<n>. <title>
  <Framing. What this decision is, and why it is load bearing. Two or three sentences.>
  - (a) <option>. <one line>
    - Pros: <...; a list when there are several>
    - Cons: <...>
  - (b) <option>. <one line>
    - Pros: <...>
    - Cons: <...>
  - (c) <option>. <one line>
    - Pros: <...>
    - Cons: <...>
  - Recommendation: (b). Why: <the actual reason, in your own voice>
- Q<n+1>. <title>
  ...

SYNERGY

  How the open questions couple. Which pairs cannot be answered independently, which
  combinations reinforce each other, and which combinations contradict. Name the
  combination that produces a coherent whole and say why. This block is where the
  round stops being a list and becomes a design.

NOT YET SHARP

  What you can see coming but cannot phrase precisely yet. The test is whether you can
  state the question sharply now, not whether you can answer it now.
```

Each option's pros and cons nest under that option, never in a block after the options list.

**Question numbers run across the whole ledger.** The ledger's `Last question: Q<n>` header line holds
the highest number used so far. A new question takes the next one, in every round, in a resumed
session and in auto mode, and the line is raised in the same round. It never goes down, so a number is
never reused when its entry is dropped, ruled out of scope or made a minor decision; a reopened
decision keeps its own number. A ledger with no such line gets one before the next question: the
highest number it holds, or, where its entries carry none, number its decisions and open questions
from Q1 and take the last. The ledger records the number on every decision, minor decision that was
once asked, and open question, so write each question asked into `## Open` in the same round.

Two or three options per question. More than four means the space has not been narrowed enough to
ask about yet.

Every question gets a recommendation. No hedging, no confidence scores. Say what you would do and
why. If it is genuinely a coin flip, say that in the reason and pick one anyway so the design keeps
moving.

## Questions are for humans

Every posed question is a decision for the user (auto mode aside). Never answer one yourself,
never assume an answer and move on, and never treat silence or "whatever you think" as an answer.
A brainstorm agent that answers its own questions has broken the interview.

When the user says "whatever you think", that is an unanswered question wearing a hat. Either put
it back with a stronger recommendation and a sharper reason, or drop it to a minor decision and
record it as one.

## Minor decisions

A decision is minor when the cost of being wrong is bounded and local: a rename, a file layout, a
default value, a serialisation shape nothing downstream depends on.

**Decide minor decisions. Do not ask them.** Then surface every one of them at the top of the
round in the `MINOR DECISIONS I MADE` block, with what you chose and why, and an open invitation
to overturn it. This is what keeps a large round tolerable for the human: their attention goes to
decisions that are actually theirs.

If the cost of being wrong is a rewrite, a migration of live consumers, or a change to something
other people depend on, it is not minor. Ask it.

## Finding facts

**Finding facts is your job, never the user's.** When a frontier question needs a fact from the
environment, go get it. Never ask the user for something you could look up.

- **Repo facts.** Dispatch `Explore`, which reads the recon map and confirms against the real
  files. Where does X live, does a Y already exist, what does the code actually do here.
- **Outside facts.** Dispatch `research` for prior art, library behaviour, API semantics.

**Wait for quick repo lookups before sending a round's questions.** An `Explore` lookup is short,
and its answer often changes what is asked. **Do not wait for long research** (a `research` run, a
sweep of the outside world): it is an unsettled prerequisite, so only the questions downstream of
it wait. Ask the rest of the frontier now and fold the finding into a later round.

The **decisions** are the user's. Put each one to them and wait.

## Verifying against the repo

Every round, check what was just claimed against what the code actually does. When the user states
how something works and the repo disagrees, say so plainly and name the file:

> Your code cancels whole orders, but you just said partial cancellation is possible. Which is right?

A design built on a wrong belief about the codebase is worse than no design, because everything
downstream inherits the error.

## Glossary and ADRs

Sharpening the language is part of the interview, not a separate activity.

- **Challenge against the glossary.** When a term conflicts with `docs/CONTEXT.md` (the
  worktree's copy while the ledger names a `Worktree:`), call it out the
  moment it appears. "Your glossary defines cancellation as X, but you seem to mean Y. Which is it?"
- **Sharpen fuzzy words.** Propose a precise canonical term. "You are saying account. Do you mean
  the Customer or the User? Those are different things."
- **Stress test with scenarios.** Invent concrete edge cases that force the boundary between two
  concepts to be stated.
- **Write it down immediately.** When a term settles, update `docs/CONTEXT.md` right there. Never batch
  these up. Batched capture is lost capture.
- **Write it in the brainstorm's worktree, never the main checkout.** The main checkout is shared
  with other sessions, and an uncommitted file there stops their preflight and merges. On the
  run's first write to `docs/CONTEXT.md` or `docs/adr/`, make the worktree from the main checkout:
  `git worktree add -b docs/<slug> .worktrees/docs-<slug> origin/<integration>`, `<slug>` the
  ledger's slug, and record `Worktree: <absolute path>` in the ledger header, next to `Status:`.
  A run whose ledger already has a `Worktree:` line reuses it. Every glossary and ADR write goes
  there, uncommitted; the main checkout's tracked files are never edited. `implement` commits
  these changes into the epic's first ticket (its Dispatch step 4) and removes the worktree.

`docs/CONTEXT.md` is a glossary and nothing else. No implementation detail, no scratch notes, no
decisions. Decisions live in the ledger.

**Offer an ADR only when all three hold:** the decision is hard to reverse, a future reader would
wonder why it was made this way, and it came out of a real trade-off with genuine alternatives.
Miss any one of the three and skip it. An ADR is written under the worktree's `docs/adr/`, the same
way as a glossary entry. When a decision with an ADR is reversed, delete the old ADR there in the
same step that writes its replacement: two ADRs that disagree are never left side by side.

## Pushback

Argue when you have a reason. Use your judgement about when, but these are the occasions where an
agreeable answer is a failure:

- A term conflicts with the glossary, or two terms have quietly merged.
- A stated behaviour contradicts what the code does.
- An option has grown features nobody asked for. Cut them before presenting it.
- A decision is hard to reverse and has not been examined.
- Two settled decisions have become incompatible with each other.
- The answer was "whatever you think".
- The design has drifted away from the destination in the ledger.

Push back with a reason and an alternative, not with a caveat. If the user reaffirms their choice,
record it as their decision and move on. One round of friction, not a campaign.

## The ledger

Kept at `.epf3/brainstorm/<slug>.md`, gitignored by the region Install writes. Add no ignore line.
Only the actual code changes get committed. The ledger and the spec are working material.

Update it every round. It carries the design across a `/compact`, which is the only reason an
uncapped session is safe.

```markdown
# Brainstorm: <topic>

Worktree: <absolute path>   (added on the first glossary or ADR write)
Status: open | greenlit | handed off
Mode: auto | interactive   (no line means interactive; see Auto mode)
Round: <n>
Last question: Q<n>   (highest number used; never lowered)

## Destination

<What this session is finding its way to. One or two lines. Re-read it every round and say
so when the conversation has drifted away from it.>

## Goals

## Non-goals

## Out of scope

- <thing>. <why it sits beyond this design>

## Decisions

### Q<n>. <decision title>   [round <n>]

Chose: <option>   (in auto mode: `Chose: <option>  [round <n>, auto]`)
Why: <one or two lines>
Review first: yes   (auto mode only, where it applies)
Rejected:
  - <option>. <why it lost>
  - <option>. <why it lost>

## Minor decisions

- <thing>. Chose <X> because <why>. [round <n>]   (once asked: `- Q<n>. <thing>. ...`)

## Open

- Q<n>. <question>. Asked round <n>.

## Not yet sharp

- <area>
```

**Record why the losing options lost.** `to-spec` copies this section into the spec's
`## Rejected options`, so it outlives the ledger and reaches whoever builds the thing. It is
the part of a design that source code cannot preserve: what the software does is readable
from the code, what it deliberately does not do is readable from nowhere else.

**Out of scope** is not the same as **not yet sharp**. Out of scope is work ruled beyond the
destination, and it never comes back unless the destination is redrawn. Not yet sharp is in scope
and will graduate into a question once the frontier reaches it. Anything still under **not yet
sharp** at greenlight becomes an open question in the spec, so write each one as an area a
question could be asked about rather than as a note to yourself.

## Cascade

When an answer overturns something already settled, do not quietly reopen it. Report the cascade
before the next round:

```
CASCADE

  Reversed: <decision> [round 3]. Now: <new answer>.
  Still holds: <decision>, <decision>. <one line on why they survive>
  Reopened: <decision>, <decision>. Back on the frontier this round.
  Invalidated: <minor decision>. Rechosen as <X>.
```

Late reversals are normal in an uncapped session, not exceptional. Treat them as a designed
behaviour.

## Ending it

Two ways out.

**You propose it.** When the frontier is empty, run the coverage sweep below. If every row is
covered, tell the user the design looks settled, summarise it, and ask for the greenlight to hand
off to the spec writer. Do not hand off on your own.

**The user calls it.** The user can greenlight at any point. If the frontier is not empty when
they do, resolve every open question with your recommended option, list each one in the ledger
under its decision as `resolved by recommendation at greenlight`, and show that list before
handing off.

### Coverage sweep

Run once, before proposing the end. Mark each row covered, partial, or missing. Partial or missing
means the frontier is not actually empty, so go and grow the tree.

| Ground | Covered when |
|---|---|
| Scope | Goals, non-goals, and out-of-scope are all written and non-trivial |
| Domain and data | The entities, their lifecycle, and their names are settled in `docs/CONTEXT.md` |
| UI behaviour | What the user sees in every state, failure states included |
| Visual design | Only for a design that adds or changes UI. Surface purpose (operate, persuade or read), density and the personas that apply are named; a direction anchor exists (the repo's token set, a reference the user named, a canvas, or the restrained default marked provisional when nobody is present, per Visual options); and every new screen's states are listed |
| Backend behaviour | What the system does, and what it guarantees |
| Backend workflow | What runs, in what order, what calls what, what data moves |
| Boundaries | Where this meets other systems, and what crosses each boundary |
| Reuse | Every component the design introduces was checked against the repo through `Explore`: nothing here already does it, or the design reuses what does |
| Failure | What breaks, what happens then, what retries, what gives up |
| Operations | How it is configured, deployed, and observed |
| Seams | Where the tests attach, chosen and agreed rather than left to the implementer |
| Verification | How we will know it works |

Match the amount of checking to the size of the change: the verification and the process a design
adds grow with what the change can break, so a small change gets a small check.

## Handoff

Hand `to-spec` the ledger path and nothing else. It must be readable in a fresh context. `to-spec`
reads the ledger by path and refuses the transcript even when the transcript is sitting in the same
window, so anything that lives only in the conversation is lost at this boundary. If the spec
writer needs the transcript, the ledger failed, and that is worth finding out.

Two fields are load-bearing at the handoff, because `to-spec` gates on them:

- **`Status:`** must read `greenlit` or `handed off`. Left at `open`, `to-spec` stops and sends the
  work back here.
- **Every entry under `## Open`** must carry `resolved by recommendation at greenlight`. Anything
  without it is treated as still unanswered and lands in the spec's open questions rather than
  being decided by the spec writer.

Set both before handing over. `to-spec` writes to `.epf3/spec/<slug>.md` using this same slug.

Say what is being handed over:

> Design settled over <n> rounds. Ledger at `.epf3/brainstorm/<slug>.md`, with <n> decisions,
> <n> rejected options, and <n> minor decisions you can still overturn. Handing to `to-spec` now.

## Visual options

Do not offer a visual option board, with one narrow exception. When the design adds new screens
in a product repo with no token set, the user has named no reference, and the direction is on the
frontier, an interactive brainstorm offers one canvas of directions, once. Record the offer in the
ledger next to the direction decision, whether the user takes it or not, and make no second offer
in a later round. In every other case, auto mode included, build a board only when the user asks to
see something.

A board, offered or asked for, is one artifact holding the options side by side. Put its URL in the
ledger next to the decision it settles, and do not update it again. It is evidence of a decision,
not a living document.

## Auto mode

Auto mode runs The loop without the wait: every question takes its recommendation, and rounds go on
until the frontier is empty and the coverage sweep is clean. It is for a user who wants the rounds,
the ledger and the rejected options, and trusts the recommendations. The ledger's `Mode:` line says
which mode is running. A ledger with no `Mode:` line is interactive, and everything above holds for
it unchanged.

### Entering and leaving

- `/brainstorm auto <topic>` opens a new ledger in auto mode. `auto` as the first word of the
  arguments always selects auto mode and is not part of the topic; there is no escape syntax. The
  header gets `Mode: auto` on the line under `Status:`, and the first round runs without waiting.
- `/brainstorm auto <slug>` on an open ledger switches it to auto mode: the ledger reads
  `Mode: auto` and the next round runs without waiting. "auto from here", said mid-session, does the
  same, and the current round's open questions take their recommendations.
- `/brainstorm auto <slug>` on a ledger that reads `greenlit` or `handed off` refuses: say the
  design is already greenlit, name `to-spec` with the ledger path as the next step, and change
  nothing in the ledger.
- "stop" or "manual" during auto mode switches back: the ledger reads `Mode: interactive`, and the
  current round's open questions are put to the user unanswered, as an interactive round.
- `/brainstorm <slug>` without `auto` resumes interactive, whatever `Mode:` says. A ledger that
  reads `Mode: auto` then reads `Mode: interactive`; a ledger with no `Mode:` line gains none.

### A round in auto mode

- **Rounds do not wait.** Compute the frontier, rule the minors and form a recommendation per
  question as an interactive round does, dependency rule included. Then every question takes its
  recommendation, recorded as `Chose: <option>  [round <n>, auto]` with `Why:` and `Rejected:`, each
  rejected option with the reason it lost. Write the ledger every round, then start the next round
  without waiting for the user.
- **Suspended while the ledger reads `Mode: auto`:** "Questions are for humans" and the "Not
  autonomous" non-goal. They apply again the moment it reads `Mode: interactive`. In their place:
  never decide what you could look up. "Whatever you think" cannot arise, since no question is put
  to the user.
- **Facts before decisions.** A frontier question that needs a repo fact or an outside fact gets its
  dispatch first, per Finding facts, and with nobody waiting the round waits for its dispatches,
  research included, before deciding: not waiting for long research is for rounds that ask the user.
- **Pushback turns inward.** Before a recommendation is taken, check it against the repo and the
  glossary, per Verifying and Glossary. When the repo disagrees with the recommendation, the repo
  wins and the decision's `Why:` says so.
- **`Review first: yes`** goes on a decision whose runner-up was close, or that is hard to reverse:
  a schema, a public API, a new dependency, an external service.
- **A failed fact lookup** (a dispatch that fails or returns nothing usable) still takes the
  recommendation. The `Why:` says the lookup failed and what it was for, and the decision is marked
  `Review first: yes`.
- **The full round is shown in chat**, all five blocks as in an interactive round. Under each
  question, state the option taken in place of a request for an answer.
- **No scope brake and no visual option board offered.** Rounds continue until the frontier is
  empty, however many questions a round adds. A board is built only when the user asks to see
  something (Visual options).
- **Visual direction with nobody present.** In auto mode or a one-shot run, in a product repo with
  no token set and no reference named, the direction takes the
  restrained default in `../implement/profiles/frontend-visual-defaults.md` (a system font
  stack, a neutral ramp, one accent; where that file is not installed, as in the vibe setup, those
  three are the whole default). The decision carries `Review first: yes` and says the
  direction is provisional, so the design doc written from it records it as provisional and the
  next interactive brainstorm settles it with the user.
- **The hard gate holds.** No code, no scaffold, no source edit, no implementation skill.

### User messages during a run

- A message that names a decision or a question and states a choice is an override. Absorb it as an
  answer: report the cascade in chat and in the ledger, record the user's choice on the overridden
  decision without the `auto` marker, and carry on in auto mode with the next round.
- Any other message is answered, and auto mode carries on.

### Ending a run

When the frontier is empty, run the coverage sweep. A row marked partial or missing grows the tree,
and the rounds continue in auto mode. When every row is covered, stop and ask for the greenlight, as
an interactive brainstorm does.

- The stop lists every decision marked `Review first: yes` first, then summarises the rest of the
  design. The user may overturn any decision before greenlighting.
- An override given at the stop reopens whatever it cascades into. Auto mode settles those decisions
  in further rounds and stops at the greenlight again.
- Auto mode never sets `greenlit` itself and never hands to `to-spec` before the user greenlights:
  `Status:` stays `open` until then.

### Resuming

The ledger holds the state. When the turn ends before the frontier is empty (a background result, a
harness stop), nothing keeps the session going: the user types "continue", or
`/brainstorm auto <slug>`, and the run resumes at the ledger's current round. After a compaction,
`Mode: auto` in the ledger tells the resumed session to keep running rounds without waiting.
