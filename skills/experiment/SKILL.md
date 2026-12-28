---
name: experiment
description: "Settle a design question by running the alternatives instead of arguing about them. Drafts an experiment card with the user, dispatches the experimenter subagent to build thin alternatives or sweep a value inside a throwaway subrepo, then brings the verdict back for the user to decide. Measures performance, support and complexity. Judges maintainability as a tiebreak. Use when two or more implementations, or a config value, parameter or default, could be chosen by measurement. Use when the user says 'which is better', 'which is faster' or 'try both'."
---

# Experiment

Some design questions stop being opinions the moment you run the code. Which of three cache
shapes is faster on our data. What the connection pool size should default to. Whether the
dependency-free version costs anything worth caring about. This skill turns that kind of question
into a measurement, gets it run in isolation, and hands the result back for the user to decide.

It runs in two places. This skill holds the two human gates and runs in the main thread. The
`experimenter` subagent does everything between them, in the background, inside a throwaway
subrepo that is deleted once the user decides.

## Goals

1. **Settle by measurement** what would otherwise be settled by taste or a guess.
2. **Never claim a win the noise could explain.** "No difference" is a real result, and often the
   useful one.
3. **Fix the frame before any number exists.** What is compared, how, and what counts as winning
   are written down and approved first, so nobody picks the metric after seeing the results.
4. **Leave the main repo untouched.** Every line of experimental code lives in the subrepo, and the
   subrepo is deleted when the experiment is over.
5. **The user decides.** The experimenter recommends.

## Non-goals

- **Not `research`.** Research reads about candidates. This runs them. A question that can be
  answered by reading docs or source goes there instead.
- **Not a feel test.** A question whose only criterion is how something looks or feels has nothing
  to measure. Feel enters here as a tiebreak and a sidenote, with maintainability the one feel
  criterion every experiment carries.
- **Not an implementer.** Nothing is written to the main repo and nothing is merged. The chosen arm
  is built properly later, by `implement`, from the record this skill leaves.
- **Not an optimiser.** Two to five arms, or a sweep of up to about twenty points. Anything bigger
  is a tuning job for a real tool and gets said so.
- **Not a decision.** Two gates, the card and the verdict, and both belong to the user.

## Two modes

| Mode | What varies | Arms | Typical question |
|---|---|---|---|
| **Implementation** | The code behind one seam | Control, naive, up to three candidates | Which of these designs should we build? |
| **Parameter** | A value: config key, pool size, timeout, threshold, hyperparameter, default | Points on a range | What should this default to? |

Infer the mode from what varies. If both vary, it is two cards. Run them one after the other, the
implementation first, because the right value depends on the code it configures.

## The flow

```
main thread (this skill)                            experimenter (background)
  intake        measurable? which mode? done before?
  draft card    reads the code, dispatches Explore if slow
  GATE 1        user approves the card
  open subrepo  git init, commit the card, tag `card`
  dispatch  ---------------------------------------->  harness, then lock it
  carry on: only work that depends on the               arms
  verdict waits                                          correctness gate
                                                        noise floor
                                                        measure
                                                        judge
  <--------------------------------------------------  verdict
  audit         card and harness intact? control stale?
  GATE 2        user decides
  record        .epf3/experiment/<slug>.md, index line, caller's ledger, and in the same step
                the subrepo is deleted
```

## Intake

Before drafting anything, answer four things.

1. **Is it measurable?** Name the numbers that would settle it. If there are none, say so and send
   the question where it belongs: `research` for something readable, the user for something that
   is purely taste.
2. **Which mode?** See above.
3. **Is it one question?** One independent variable per card. Two questions are two cards, and two
   cards can run in parallel.
4. **Has it been run?** Read `.epf3/experiment/index.md`. A recent record on the same question means
   showing it, and asking whether anything has changed since that would justify a rerun.

## The card

The card is the contract the experimenter runs against. It never sees the conversation, so
anything it needs has to be written here. Draft it from the question and the code. Read the seam
yourself, or dispatch `Explore` if finding it takes more than a couple of reads.

```markdown
# Experiment: <the question, one line>

Slug: <slug>
Mode: implementation | parameter
Caller: user | brainstorm, .epf3/brainstorm/<slug>.md
Drafted: <YYYY-MM-DD>

## Question

<One or two sentences. The decision this settles, and what happens differently depending on the
answer.>

## What varies

Implementation: the seam every arm implements, named as the interface, the function or the module
in the main repo, with its path. Parameter: the knob, its current value, the range to search, the
scale (linear or log), and where the range comes from: the docs, a formula, the current value.

## Arms

- control: the current implementation or value, copied verbatim from <path>
- naive: <the simplest version that could plausibly be correct>
- <name>: <one line on how it differs structurally>

Parameter mode: the planned points, or "coarse then refine" with the coarse points listed.

## Held fixed

<Everything that must not differ between arms. Input data and its size, concurrency, runtime
version, build flags, hardware. Name the workload. Every arm is configured as production would be:
name the production settings.>

Parameter mode also names two workloads: the tuning workload and the held-out workload used only to
confirm the recommendation.

## Measured

Performance: <metric, unit, better direction, and why this metric decides it>
Support: <which of static check, docs crawl, update frequency apply, and to what>
Complexity: diff size against the control, cyclomatic and cognitive complexity, new dependencies,
new public names
Feel, judged, tiebreak only: maintainability, plus <any other feel criterion the user adds>

## Correctness

<How an arm proves it is right before anyone times it. Which existing tests apply, and how its
output is compared with the control's: exact, or within a stated tolerance.>

## Hypothesis

<What you expect and why. Written now so that a surprise is visible as a surprise.>

## Decision rule

- Disqualified: any arm that fails the correctness gate.
- A performance difference counts only outside the A/A noise floor and above <margin>.
- An arm beaten or tied on every measured axis by another arm is eliminated.
- Among the rest, priority: <e.g. performance, then complexity, then support>.
- Ties within noise go to the lower-complexity arm, then to feel.
- Parameter mode: recommend a value inside the flat region, away from its edges, toward <the side
  that is cheaper to get wrong, and why>. It must beat or tie the current value on the held-out
  workload.

## Budget

Per run: <default 5 minutes>. Total: <default 60 minutes wall clock>. Fix attempts per failing
arm: <default 1>.
Money: <cap, or none>. Anything that spends the user's money is piloted first, on the smallest run
that shows the result and the price, and never passes the cap.

## Out of bounds

<What the experiment must not touch. Network beyond docs and package installs, production
services, secrets, anything else the user names.>
```

**Bounds, not adjectives**, as in `to-spec`. "Faster" is not a metric. "p99 latency at 500
requests per second on the replay workload, lower is better, above 5 percent" is.

**The naive arm is not optional.** It is in the lineup because clever arms are often only clever,
and nothing else catches that.

## Gate 1: the card

Show the user the card and ask for approval. They may edit anything. Iterate until they approve,
and do not dispatch a card they have not approved. A wrong frame wastes the entire run, and a card
is one screen to read.

On approval, open the subrepo:

```bash
mkdir -p .epf3/experiment/<slug>
# write card.md into it, then:
git -C .epf3/experiment/<slug> init -q
git -C .epf3/experiment/<slug> add card.md
git -C .epf3/experiment/<slug> -c user.name=experiment -c user.email=experiment@local commit -qm card
git -C .epf3/experiment/<slug> tag card
```

The inline identity keeps the commit from depending on the user's global git config. The parent
repo never sees the nested one: `.epf3/experiment/` is in the `.gitignore` region Install writes. Add no
ignore line.

## Dispatch

One `experimenter` dispatch per card, in the background. The payload and the call are in
`experimenter-prompt.md`. The run contract is the agent's own system prompt, staged at
`agents/experimenter.md`.

Several experiments may run at once. They share the machine, so the agent holds a measurement lock
while it times anything. Building, correctness checks and docs crawls overlap freely, and timed
runs take turns.

If `experimenter` is not installed, say so and stop. Do not run the experiment in the main thread
and do not fall back to a `general-purpose` agent. See `experimenter-prompt.md` for why.

## While it runs

Carry on. Only work that depends on the verdict waits for it. When the caller is `brainstorm`, the
questions downstream of the experiment wait and the rest of the frontier moves.

Never run a benchmark in the main thread while an experiment is measuring. It is noise in someone
else's result.

## Audit

When the verdict comes back, check four things before showing it. They are cheap, and they are the
difference between a verdict and a claim.

```bash
git -C .epf3/experiment/<slug> diff --quiet card -- card.md          # card untouched
git -C .epf3/experiment/<slug> diff --quiet <lock tag> -- harness/    # harness untouched since its lock
```

- **Card intact.** Any difference means the run is void. Say so. Do not present its numbers as a
  result.
- **Harness intact since its last lock tag.** Every amendment must appear in the verdict's rulings,
  along with the rows it voided.
- **Control current.** The verdict records the main repo commit the control was copied from. Run
  `git diff --quiet <commit> -- <control paths>` in the main repo and check for uncommitted edits
  there too. If the control has changed since, the result may no longer describe the code, and the
  user needs to hear that before deciding.
- **Verdict complete.** It has a status, a noise floor, the limit taken from a profile, the test used, the invalid-conclusions
  check, and a replay result for anything it recommends.

## Gate 2: the decision

Present the verdict:

```
EXPERIMENT: <question>

  Recommend   <arm or value>. <the one reason>
  Survivors   <each arm not eliminated, and what it is best at>
  Eliminated  <arm>: disqualified | dominated by <arm>. <why>
  Noise       A/A floor <x>. <n> runs per arm. <test used>
  Limit       <what limits the result, from the profile>
  Feel        <one line per survivor. Judged, and a tiebreak only>
  Audit       card intact, harness intact under <tag>, control current | <what failed>
  Caveats     <what this result does not show>

  The arms are on disk at .epf3/experiment/<slug>/arms/ until you decide.

  (a) take the recommendation   (b) take <other survivor>
  (c) none, keep the control    (d) follow-up card: <what it would ask>
```

The status may be `no difference` or `inconclusive` rather than a recommendation. Present those
exactly as they are. "No difference" usually means choosing on complexity or feel, and the verdict
says which arm that points to. Never dress a tie up as a win.

The user answers. As in `brainstorm`, "whatever you think" is not an answer. Put it back with the
recommendation and its reason.

## Record

Once the user decides, write `.epf3/experiment/<slug>.md`. It is the only thing that survives.

```markdown
# Experiment: <question>

Decided: <YYYY-MM-DD>. Chose: <arm or value>.
Mode: <mode>. Caller: <caller>.
Measured against: main repo <commit>, control from <paths>.

## Card

<The approved card, verbatim.>

## Verdict

<verdict.md, verbatim.>

## Decision

Chose: <arm or value>
Why: <the user's reason, or "took the recommendation">
Rejected:
  - <arm>. <why it lost>

## Chosen arm

<Implementation mode, when the control did not win: the chosen arm's code, verbatim. This is the one
place a code body is allowed, because the subrepo that held it is about to be deleted and
`implement` builds from here. It was written under experiment constraints and gets rewritten
properly when it lands.>
```

Append one line to `.epf3/experiment/index.md`, newest first:

```
2026-09-12  impl   lru vs clock eviction for the session cache  -> clock, 18% lower p99. .epf3/experiment/session-cache-eviction.md
2026-09-12  param  default db pool size                         -> 24, flat 16-40. .epf3/experiment/db-pool-size.md
```

**If the caller is `brainstorm`**, the decision also goes into its ledger as an ordinary decision,
with the losing arms as its `Rejected:` lines and the record path beside it. That is how the result
reaches `to-spec`.

## Delete

The last part of the Record step, never a later one: the moment the record, the index line and the
caller's ledger line are written, remove the subrepo, `rm -rf .epf3/experiment/<slug>/`
(`../setup-skills/cleanup-policy.md`; where that file is not installed, as in the vibe setup, this
section is the whole rule). Check first that the path is exactly that directory and
that the record exists. The arms, the harness and the ledger go with it. That is by design: what
mattered is in the record, and code left lying around from an experiment rots fast and confuses
the next reader. An experiment the user has not decided keeps its subrepo: nothing deletes it on
a status line read later.

Leave `.epf3/experiment/.measure.lock` alone if another experiment holds it.

## Called from brainstorm

`brainstorm` loads this skill when a frontier question can be settled by measurement.

- **Gate 1 is a round.** The card goes out in the next round, with the question it settles. The
  user approves or edits it there.
- **The dispatch does not block.** It behaves like a `research` dispatch: an unsettled prerequisite
  that only its downstream questions wait on.
- **Gate 2 is a question.** The verdict comes back as a round question, with the options in the
  gate 2 block and the experimenter's recommendation as the recommendation. The answer is recorded
  as a decision.

## Staleness

A record describes the code and the machine on the day it ran. Two things invalidate it: the
control changing in the main repo, and the workload no longer representing real use. When a later
question lands on an old record, check the control paths against the recorded commit before
trusting it, and say in one line what you checked.

## Formatting rules

- **Paths into the main repo, yes.** The card names the seam, and the record names what it measured
  against.
- **Paths into the subrepo only before deletion.** Never in the record, because they point at
  nothing afterwards.
- **Links, yes, in the verdict's support section.** The docs crawl cites what it read.
- **Line numbers never.**
- **Code bodies only in `## Chosen arm`.**
- **Plain ASCII.** No emoji, no em dashes, no curly quotes, no arrow glyphs. Write `->` for an
  arrow.
