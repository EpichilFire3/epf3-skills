---
name: recon
description: "Maintains and serves the codebase map. docs/ARCHITECTURE.md is committed prose covering semantics, invariants and boundaries. .recon/index.md is a gitignored, derived, per-file table of contents. Use it to answer where does X live, what is in this repo, and which files touch Y without a cold grep sweep, and to refresh the map after a change. The map is read on demand, never carried in context."
---

# Recon

Recon is the codebase's table of contents. It exists so that an agent starting cold does not pay
for the `ls`, `glob` and `grep` sweeps it already paid for in a previous session.

It has two modes.

- **Read**, the common case. Answer a locating question from the map, then confirm against the
  real files. Any agent may do this. `Explore` is the most likely caller.
- **Refresh**, the rare case. Recompute the map after a change. Fires from `ship`, once per branch
  before its review, or by hand after a merge or a pull.

## Goals

1. **Cut repeated work across sessions.** The map is the durable substitute for rederiving what
   was already derived. A question that used to cost six tool calls should cost one read plus one
   confirming read.
2. **Carry what grep cannot return.** Invariants, especially the ones expressed as an absence of
   something. Boundaries, entry points, and the vocabulary the codebase uses for its own concepts.
3. **Stay honest about its own age.** A map that is wrong is worse than no map, because the agent
   trusts it. Recon detects staleness and acts on it. It never tolerates it silently.

## Non-goals

- **Not a code index.** Claude Code already indexes and greps. Recon does not duplicate, wrap or
  replace that. It tells you where to point those tools. Who calls what, and what a change
  reaches, is the `trail` skill's: the `LSP` tool and the trail call graph.
- **Not a semantic or vector index.** The field moved off this. An agent driving ripgrep beats a
  frozen embedding on a codebase that changes every commit.
- **Not authority.** The map points. Nothing may be asserted on the map's word alone.
- **Not an explanation of how modules work.** That belongs in the code, or in a document recon
  points at. A codemap is a map of a country, not an atlas of maps of its states.
- **Not carried in context.** The skill body is preloaded into `Explore` so it is discoverable.
  The map itself is read on demand. Putting the map in every session would spend the tokens it
  exists to save.
- **Not a dispatcher.** One explorer, running inline in whatever context invoked it. Context
  isolation comes from `Explore` calling recon, not from recon spawning agents. Refreshes are
  diff-scoped, so there is no full-repo sweep whose output needs isolating.

### No oracle mode

`implement-tests` once looked like it would need recon to answer signature queries while
withholding bodies. It does not. The ticket's acceptance criteria choose the seam, `Explore`
narrows to the files behind it, and existing CLIs (`stubgen`, `tsc --emitDeclarationOnly`, the
generated OpenAPI and GraphQL contracts) emit the surface with no bodies; the recipe is
`skills/implement-tests/surface-bundle.md`. A model describing a function leaks what it does,
so no model sits between the code and the test author. Recon's part is locating, the same as
for any other caller.

## The two artifacts

### docs/ARCHITECTURE.md, committed

Prose a human is accountable for. A parser cannot rederive it, so it lives in git and ships in the
same commit as the change that invalidated it.

Contents, in order.

- **What this repo is.** The problem it solves, in a paragraph.
- **Codemap.** Coarse-grained modules and how they relate. Module level, not file level.
- **Boundaries and entry points.** What triggers execution, where this system meets others, and
  what crosses each boundary.
- **Invariants.** What must stay true. Give absences their own lines. "Nothing outside `db/` opens
  a connection" is invisible to every search tool ever written.
- **Vocabulary.** The handful of terms this codebase uses in a specific way, defined. Keep it brief.
- **Setup and CI.** How to run it, how to test it, and what the CI gates are.

### .recon/index.md, gitignored

Derived, regenerated, never committed. The rule is to commit what a human is accountable for and
regenerate what can be rederived. A committed index goes stale at the speed of whichever branch
you are on, which is exactly when an agent is most likely to act on it.

One entry per source file, grouped by module.

```
src/auth/session.ts   issues and validates session tokens. Owns expiry policy.
  exports: createSession, validateSession, SessionError
```

The header stamps the commit SHA it was derived from.

## Formatting rules

- **Paths yes.** Agents grep paths. Write them plainly.
- **Links no.** They rot, and nothing here is read in a browser.
- **Line numbers never.** They drift on every edit within a file, which would make the index stale
  after changes that did not change anything worth knowing.
- **No fixed token budget, but no indiscriminate listing.** The index grows linearly with the repo,
  one entry per file and one line of purpose. The prose does not grow with the repo at all. If
  docs/ARCHITECTURE.md is getting longer as files are added, it has drifted into being an index and
  needs cutting back to modules.
- **Plain ASCII.** No emoji, no em dashes, no curly quotes, no arrow glyphs. Write `->` when you
  need an arrow.

## Refresh

**Trigger.** Any change that warrants an update fires a refresh, renames included. The refresh
always runs. It is the refresh's job, not the caller's, to notice that most of the map is unchanged
and skip that work. A caller deciding "this one probably doesn't matter" is how maps rot.

**Scope.** Diff-scoped and incremental. Read the changed files and recompute their index entries.
Then re-read the affected sections of docs/ARCHITECTURE.md and ask whether the change moved a boundary,
broke an invariant, or introduced a term. Structure and semantics get recomputed together, because
a rename can invalidate a glossary entry, and splitting them lets one drift behind the other.

**Blocking.** `ship` runs the refresh before it reviews a branch, and nothing merges until it
completes. `docs/ARCHITECTURE.md` lands in the same merge as the code change: inside the commit that
caused it when the code change is not yet committed, in its own `docs(architecture):` commit otherwise.
This is the whole anti-staleness mechanism. The update is part of the change, not a chore to get
to later. It was the pre-commit hook's job until 2026-09-15; a model call inside a git hook makes
every commit slow and fires for people as well as agents (`.research/ship.md`, D7).

**Write scope.** Recon reads the repo and writes only to docs/ARCHITECTURE.md and `.recon/`. Never edit
source while refreshing the map. This scoping is a discipline, not a guarantee. `tools` and
`disallowedTools` are tool-level, not path-level, so enforcing it needs `permissions.deny` patterns
or a `PreToolUse` hook. Until one exists, the rule holds because this file says so.

## Staleness

The index header carries the SHA it was built from. Check it on every read.

| State | Behaviour |
|---|---|
| **Absent** | Generate silently, then answer. Expected on a fresh clone and in CI. |
| **Stale within the uncommitted diff** | Warn, then answer. Say which files are ahead of the map. |
| **Stale past the most recent commit** | Refuse to answer from the map. Regenerate, then answer. |

The remedy for the third case is regeneration, never an error. `git pull` moves `HEAD` without
passing through `ship`, so failing hard there would break users who did nothing wrong.

## Reading: the map points, it does not answer

1. Read the map. Narrow to candidate files.
2. **Read those files.** The answer comes from the code, not from the entry describing it.
3. If the code disagrees with the map, say so explicitly and name the file. What you do next
   depends on who you are. A caller that can write fires a refresh. A read-only caller reports the
   disagreement and stops.
4. If a question needs more than narrowing, such as a conflict across several files or an invariant
   that might have broken, the **caller** resolves it against the real code, dispatching a subagent
   if it has that tool. Recon itself never dispatches. The map's job is to make that resolution
   cheap by saying where to start.

`Explore` can do neither. It has no write access, and `Agent` sits in its `disallowedTools`. From
`Explore`, both cases end the same way. Report the finding and let the main thread act on it.

"I read the code" is sufficient evidence for a recon claim. Recon locates things. It does not have
to run anything to prove what it found.

## Scheduled job

switchboard's `codebase-cleanup` job runs this skill with `SB_RUN_ID` set and the line
`SCHEDULED JOB: codebase-cleanup` in the prompt.

1. **Refresh**, as above, from the SHA in the index header.
2. **List what the map turned up**: dead code, drift between `docs/ARCHITECTURE.md` and the code,
   invariants the code no longer keeps. Each one confirmed in the real files, per Reading.
3. **End with the item list** in the shape `research` defines (`../research/SKILL.md`,
   Scheduled job), with `"doc": null` and `area` on every item: the path or module it touches.
   Then `Next: none`.

An accepted item becomes a `discovered` ticket, filed by switchboard. Recon files nothing and
edits no source. Drift in `docs/ARCHITECTURE.md` is an item, not an edit: nothing ships this
run.

## Exploration output contract

When recon explores, during a refresh or when a read question needs real investigation, report
findings in these sections.

- **Components found.** Name, path, one sentence each.
- **Flow.** Step by step. What runs, in which file, what it calls next, what data moves.
- **Files read.**
- **Boundaries.** Where this connects to the rest. Inputs and outputs.
- **Non-obvious things.** Anything surprising, historically motivated, or easy to get wrong.
- **Open questions.** What you could not trace. "I couldn't determine how X connects to Y" is a
  finding. Never fill a gap with a plausible guess.

Do not guess from filenames. Read the code.

## Callers

- **`Explore`**, overridden, see `agents/Explore.md`. The expected reader. The built-in sets
  `omitClaudeMd` and preloads no skills, so it can neither find the map nor invoke this skill. The
  override exists to wire in both. `Explore` reads and reports only. It cannot write, so it must
  never attempt a refresh.
- **The main thread** reads on demand and may pass a narrowed slice into a dispatch.
- **`ship`** is the only routine caller of refresh mode.
