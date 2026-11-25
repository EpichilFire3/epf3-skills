# Ledger grammar

One grammar for the per-ticket ledgers of `implement`, `implement-tests`, `run-tests` and `ship`,
written once here. Each stage's own `Ledger` section names only what it adds. The session brief
reads the first `Status:` in a ledger's first 4000 bytes, so the status sits at the top.

## Header

```
# <stage> #<n>

Status: <status>
Ticket: #<n> <title>
Branch: <branch>
Base: <sha>
Spec: <path, or none>
Skill dir: <absolute path of the installed skill link under the project directory>
<keys this stage alone needs>
```

- `<stage>` is `implement`, `implement-tests`, `run-tests` or `ship`. Line 1 is the title, line 2
  is blank, line 3 is `Status:`, and the next five lines are the keys above in that order.
- `Status:` is rewritten in place whenever the status changes. Nothing else in the ledger repeats
  it, and nothing is written above it.
- Status values are the stage's own report statuses, no new words. A run-tests ledger that ends
  green reads `Status: green at <sha> tree <tree>`, the head the last suite run tested and its tree hash.
- A stage's own keys follow the five; each stage's `Ledger` section names them.
- The report copied into a ledger has no `Status` row, since the header owns it. The printed
  report keeps the row.

## The epic ledger

`.epf3/implement/epic-<e>.md` is the one exception to the header above. Its title is
`# implement epic <e>` and its `Status:` is `running`, `done` or `stopped`; `Ticket:` names the
epic, and the other keys are written only where they apply. The session brief lists it until its
status reads `done`.

## Body

- **Progress line**: `<step>  <what happened>  ->  <result>`, one per step, in the order done.
- **Decision on a finding or an ambiguity**: `Ruling: <what> - <why> - <cost if wrong>`.
- **A worktree that holds no branch** (ship's merge worktree, diagnose's worktree, one-shot's
  baseline worktree, a short-lived scratch worktree) is recorded in its creator's own ledger the
  moment it is made: `Worktree: <role> <absolute path>`, one line each, `<role>` being `merge`,
  `diagnose`, `baseline` or `scratch`. Cleanup and the debug-tag check find such a worktree by
  that path, never by its folder name; one left behind by a step that died is found there.
- **A fact another ledger owns is cited**: quote the line and name the ledger
  (`implement ledger: "Escalation: ..."`), never restate it. Two copies stay because each is its
  reader's only input: the ticket body in the implement-tests ledger and in the ship ledger.
- **A head or patch-id is written once**, in the line that owns it; a later mention of the same
  value points to that line (`head: the Reviewed: line`) and is read from it. A head that
  differs, a commit made after the review, is a different value and is written.

## Resume

A ledger in the old layout is read as it is. Everything new is written in the grammar above, and
`Status:` moves to line 3 at the next status update: delete the old status line, insert the
title, blank line and `Status:` at the top if they are missing, and leave the rest alone.
