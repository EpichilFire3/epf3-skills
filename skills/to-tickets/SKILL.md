---
name: to-tickets
description: "Turn a final, reviewed spec into a GitHub epic and its tickets. Cuts vertical slices, wires native sub-issue and blocking links, publishes everything and freezes the spec. Asks nothing. Input is a spec path; output is issues, never code."
disable-model-invocation: true
---

# To tickets

A reviewed spec becomes one epic and a set of tickets on the repo's GitHub issues. The tickets are
the audit trail: every commit after this names one, and the issue timelines become the record of
what was built, when, and in which commit.

It asks nothing. Slicing, keys, hierarchy, wording and labels are decided here and published. The
user reads the result on GitHub and in the report.

Every `gh` command, label, marker, title format and branch rule lives in
`../manage-tickets/github.md`. Read it before the first write. Nothing here overrides it.

## Goals

1. **Every piece of specified behaviour has exactly one place to be built.** Each Behaviour and
   Failure item is covered by a ticket, or named in the epic as waiting on an open question.
2. **Each ticket can be picked up cold.** One fresh context window, a complete path through every
   layer, and acceptance criteria that are false today.
3. **The frontier is one query.** Blocking links are native, so the ready set is computed, never
   maintained.
4. **Running it twice writes nothing the second time.** Every ticket is keyed by a marker.

## Non-goals

- **Not an interview.** No questions, no approval gate, no confirmation prompts.
- **Not the spec.** The epic is a short summary. `.epf3/spec/<slug>.md` stays the authority.
- **Not the manager.** Claims, done, closes, bugs and discovered work belong to `manage-tickets`.
- **Not a codebase document.** No file paths, function names or line numbers in any ticket.
- **Not a scheduler.** No priorities, milestones, owners or dates.

## Input gate

The input is a spec path, `.epf3/spec/<slug>.md`, and nothing else. Never the conversation.

Stop and say why, writing nothing, when:

- The file is missing or has no `## Behaviour` section.
- The header has no `Review:` line. An unreviewed spec is a draft.
- The header has a `Tickets:` line. The spec is frozen and published already. Additions go through
  `manage-tickets` amend; a replacement is a new spec that supersedes this one.
- The header has `Clean room: clean` and this session ran `clean-room`. This session has read
  the original, and tickets written here can carry it. Say so and name the next step: a new
  session, then this command again.

Two cases that proceed:

- **An epic marker for this slug exists on GitHub but the spec has no `Tickets:` line.** An
  interrupted run. Resume it (see Re-runs).
- **The header has `Supersedes: .epf3/spec/<old>.md`.** Publish as normal, then run `manage-tickets`
  supersede from the old slug to this one.

## Process

1. **Read the spec in full.** Then `docs/CONTEXT.md` for vocabulary and `docs/ARCHITECTURE.md` for the layers
   a slice has to cross, when they exist. When the brainstorm ledger `.epf3/brainstorm/<slug>.md`
   names a `Worktree:`, read `docs/CONTEXT.md` and `docs/adr/` from that worktree, not the main
   checkout. Use `recon` rather than a cold sweep.
2. **Read the repo** per `github.md`: repo name, default branch, integration branch, labels, and
   the key prefixes existing issue titles already use.
3. **Slice**, per the rules below.
4. **Run the sweep** in `## Before it publishes`. Fix and re-run until it passes. A failing sweep is
   fixed, never published around.
5. **Publish** as one Bash call, per `../manage-tickets/github.md`, One call per operation: the
   `set -Eeuo pipefail` prelude, bodies written as heredocs into `mktemp` files, `>/dev/null` on
   every write, and the numbers kept in shell variables. In this order:
   1. Any of the five labels the repo lacks.
   2. The epic. Its body carries the whole plan: every key and title.
   3. The tickets in key order, each with `--parent <epic>`. Key order is dependency order, so
      blockers exist before anything that waits on them.
   4. A second pass adding every blocking link.
   5. A read-back of every ticket, repairing any missing parent or link. A repair link is written
      `... || echo "link #<a> blocked by #<b> FAILED"`, so a link that still fails is reported,
      never fatal.

   The call echoes one summary line: the epic number, the tickets created, the links added. A
   failure mid-way prints what was written, and a re-run finds the epic and tickets by marker and
   continues.
6. **Freeze the spec.** Add `Tickets: <owner/repo>#<epic> (<YYYY-MM-DD>)` to its header. This is the
   only edit this skill makes to the spec. From here on nothing above the last addendum changes.
7. **Report.**

## Slicing

From mattpocock `to-tickets`, with four additions marked.

**Two levels: the epic and its tickets.** Never nest deeper. Order is expressed by blocking links,
not by depth.

**Vertical slices.** Each ticket cuts a narrow but complete path through every layer the behaviour
touches: storage, service, interface, tests. A ticket that is one layer of a feature is a horizontal
slice and is wrong.

**Every ticket pays a fixed cost, so merging is the default.** A ticket buys its own implementer,
test pack, run-tests loop, two ship reviewers and a merge, whatever its size. A ticket is therefore
the largest semantic grouping that one implementer, holding the ticket, the spec and the repo map,
finishes in one fresh context window without compacting. Two pieces of work are separate tickets only
when together they would not fit one window, or when one gates the other: it must be merged and
running beyond its branch (deployed, released, or acted on by someone outside the ticket) before the
other can be built or verified. An order the commits of one ticket can follow is never a gate, so
pieces that depend on each other and fit one window are one ticket. A layer, a demo, a Behaviour item, a
commit, a producer and its consumer, a prefactor or tidiness is never on its own a reason for another
ticket. Most specs make one to three tickets.

**A ticket is one reviewable change, not a commit.** It carries as many commits as the change takes,
and a commit is never a reason to cut another ticket. Never two tickets where one change would
merge as one. A small fix, a follow-up or a feedback item that lands inside a ticket's covered spec
items is a commit on that ticket, never a ticket of its own.

**Prefactor first.** When a restructure makes the change easy, it is the first commits of the ticket
it helps. It is its own ticket, blocking the ones it helps, only when the restructure and the change
together would not fit one window.

**Foundation first, in a repo with no token set.** When the spec adds UI to a product repo that has
no token set, the foundation (the token set in the repo's own theme, the design doc, a base layout)
is the first commits of the first UI ticket, like a prefactor. It is a ticket of its own only when
it will not fit one window, and that ticket blocks every screen ticket. Read the repo to find
whether it has a token set.

**Wide refactors are the one exception to vertical slicing.** A mechanical change whose blast radius
fans across the codebase goes expand, migrate, contract, as commits of one ticket: add the new form
beside the old, move the call sites in batches, remove the old form. Only when the whole would not
fit one window does it split: one ticket adds the new form beside the old, migrate tickets move call
sites in batches sized by blast radius, each blocked by the expand, and one contract ticket removes
the old form, blocked by every batch.

**A blocking link only where one ticket must merge before another can be built or verified.**
Shared vocabulary is not a dependency, and neither is "it would be tidier first".

**Addition: no forward dependencies.** Keys are numbered in dependency order. No ticket is blocked
by a higher key.

**Addition: coverage.** Every numbered item under `## Behaviour` and under `### Failure and edge
behaviour` is named on at least one ticket's `Covers` line. An item held back by an entry in
`## Open questions` gets no ticket; the epic lists it under `Waiting on`.

**Addition: false today.** Every acceptance criterion names an observation that fails at the commit
the implementer starts from. One that already holds is dropped or rewritten. Check with the map and
the code, not from memory.

**Addition: interface conflicts.** A producer of a shape, contract or state and its consumer share
one ticket when together they fit one window. Where they would not, they are two tickets and the
producer blocks the consumer. From superpowers' pre-flight scan.

## The epic

Brief. It summarises and points; it never restates the spec.

````markdown
<!-- epf3:epic spec=<slug> -->
> *AI agent: to-tickets | spec <slug>*

<Two or three sentences: the problem, and what is true once this ships.>

**Spec:** `.epf3/spec/<slug>.md`, reviewed <YYYY-MM-DD>. The spec is the authority; this is a summary.

**Tickets**
- <KEY-01> · <title>
- <KEY-02> · <title>. Split: gate <KEY-01>.
- <KEY-03> · <title>. Split: window.

**Waiting on**
- <Open question, as a question?> Holds back Behaviour <n>.

**Out of scope**
- <One line each, from the spec.>
````

Every ticket after the first names why it is separate: `Split: window` (it and the others would not
fit one window) or `Split: gate <KEY>` (it cannot be built or verified until that ticket is merged
and running beyond its branch).
The ticket list is written once and is the plan of record: a resumed run reads it. It never changes
as work moves; progress is GitHub's sub-issue counter. `manage-tickets` appends to it only when an
addendum adds tickets. Omit `Waiting on` when nothing waits.

## The ticket

````markdown
<!-- epf3:ticket spec=<slug> key=<KEY> -->
> *AI agent: to-tickets | spec <slug>*

## What to build

<The end-to-end behaviour this ticket makes work, seen from outside. Two to five sentences.
Glossary terms exactly. Types, shapes and contracts by name where prose would be vaguer; never
paths.>

## Acceptance criteria

- [ ] Given <state>, when <event>, then <observation>.

## Covers

Behaviour <n>, Failure <n>. Spec `.epf3/spec/<slug>.md`.

## Demo

<One line: how someone watches this working once it lands.>

## Out of scope

- <What a reader might assume this includes, and does not. The key that does, if any.>
````

Acceptance criteria come from the spec's Given/When/Then, narrowed to this slice, never invented.
Blocking lives in GitHub's native relationship, not in the body.

## Before it publishes

Run against the finished plan. Partial is a fail.

| Ground | Passes when |
| --- | --- |
| Coverage | Every Behaviour and Failure item is covered, or listed as waiting on an open question |
| Vertical | No ticket is one layer of a feature, except expand, migrate and contract tickets |
| Size | Each ticket fits one fresh context window |
| Merge | No two tickets that would fit one window together unless one gates the other, and a dependency the commits of one ticket can satisfy in order is not a gate; no two that would merge as one change; no ticket that is only a small fix or follow-up to another ticket's spec items; every ticket after the first carries its `Split:` reason in the epic |
| Order | No ticket is blocked by a higher key; no cycles |
| False today | Every acceptance criterion fails at the current commit |
| Interfaces | Every produced shape and its consumer share one ticket, or, when split, the consumer is blocked on the producer |
| Silence | No file paths, function names or line numbers in any body |
| Vocabulary | Glossary terms exactly, no synonyms |
| Count | 100 tickets or fewer, GitHub's sub-issue limit per parent |

## Re-runs

At the start of every run, list open and closed issues carrying this spec's markers.

- **Everything present and linked:** write nothing, report `already published`.
- **Epic present, tickets missing:** an interrupted run. Take keys and titles from the epic's
  ticket list, not from a fresh slice, create only the missing keys, then run the link pass and the
  read-back over all of them. Then freeze the spec.
- **A ticket closed or labelled `done`:** never touched. Nothing moves backwards.

## Report

```
TICKETS PUBLISHED

  Spec      .epf3/spec/<slug>.md   frozen
  Repo      <owner/repo>
  Epic      #<n>  Epic: <title>
  Tickets   <n> created, <n> already present
  Links     <n> blocking
  Frontier  <KEY-01>, <KEY-04>
  Coverage  <n>/<n> Behaviour, <n>/<n> Failure, <n> waiting on open questions

  Link failures  none | <KEY>: <what failed>

Not committed. The epic run builds every open ticket; blockers gate only the merge.
Next: /implement epic <n>
```

## Formatting rules

- **Paths no**, in tickets and in the epic, with one exception: the spec path, which is the
  provenance.
- **Line numbers never.**
- **No code bodies.** A shape or contract written as a type is fine when prose is less precise. A
  working implementation is not. A shape from an experiment's chosen arm may be inlined, trimmed
  to the decision, and marked as coming from `.epf3/experiment/<slug>.md`.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes. The middle dot in titles is the one
  exception, per `github.md`.
