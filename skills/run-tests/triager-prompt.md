# run-tests dispatches

Three dispatches, three payloads. The contracts live in the agents' own system prompts
(`agents/test-triager.md`, `agents/implementer.md`, `agents/test-author.md`); this file is
only what the message carries. Every payload is paths, ids, messages and quoted lines. No
test body, no code body, no runner log.

## Triage

At every count of independent domains, one or two included. One per domain, all in one response so they run in
parallel, blocking: nothing useful happens until the verdicts are in.

```
Agent(
  subagent_type: test-triager,
  description:   "Triage #<n> <domain>",
  prompt:        <payload>
)
```

```
Triage these failures.

Ticket:     #<n>  <KEY> · <title>
Repo:       <owner/repo>, checked out at <absolute path>
Ledger:     <absolute path to .epf3/implement-tests/<n>.md in the main checkout>   (ticket, spec items, bundle, rounds)
Domain:     <name>
Test files: <absolute paths of the failing test files>

Failures:
  <test id>
    message  <the runner's message for this test, one line>
    output   <the assertion diff or traceback tail for this test, at most eight lines>
```

Do not name a model; the agent pins `opus`. Do not add the other domains' failures. Do not
tell the triager what you suspect.

## CODE fix

One per domain with `CODE` or `FLAKY` verdicts, or one for several domains that touch the
same source files. Background. The test files are hashed before this goes out.

```
Agent(
  subagent_type:     implementer,
  description:       "Fix #<n> <domain> round <k>",
  prompt:            <payload>,
  run_in_background: true
)
```

A domain with no persisted failure, whatever the round: no model named; the agent pins `sonnet`.
A domain with a persisted failure (a test dispatched in an earlier round that still fails), or the
round after a failed hash check: `model: opus`, on this row of the model table, quoted:

| Row | Role | Named model | Licensed when |
|---|---|---|---|
| run-tests escalation | implementer or test-author as a run-tests worker | Opus | a test dispatched in an earlier round that still fails, or the round after a failed hash check |

The machine-readable table is `MODEL_TABLE` in `skills/setup-skills/hooks/guard-dispatch.py`.
The round after a failed hash check escalates every worker of that round, not only the failing
domain. The payload of that dispatch carries the line `Model row: run-tests escalation`. It is a fresh
dispatch, never a resume of the earlier worker, and it names no effort. No once-per-stage limit
applies to this row; the breaker after round 4 is the limit.

```
Fix these failures. The ticket is implemented; this is round <k> of 4.

Ticket:       #<n>  <KEY> · <title>
Repo:         <owner/repo>, checked out at <absolute path>
Branch:       <branch>, already checked out. Commit here with Refs: #<n>.
Integration:  <integration branch>
Spec:         <absolute path to .epf3/spec/<slug>.md in the main checkout>
Skill dir:    <the installed skill link, <project dir>/.claude/skills/implement>
Ledger:       <absolute path to .epf3/implement/<n>.md in the main checkout>
Rounds:       <absolute path to .epf3/run-tests/<n>.md in the main checkout>   read the round history first

Findings:
  <test id>  CODE
    message    <one line>
    authority  L<level>: "<the spec, ticket or bundle line, quoted>"
    change     <one line from the triage: what must change on the code side>

Run the named tests with: <the profile's radius run row over the named test ids>
You do not edit test files; a hook denies it and the orchestrator re-hashes them. A finding
you believe is the test's fault is a divergence report quoting the spec line.
```

A persisted failure, and the round after a failed hash check, add `Model row: run-tests escalation`
after `Skill dir:`, and, after `Rounds:`:

```
History:      rounds <list of the rounds that ran> by prior workers did not clear these; their
              commits and rulings are in the ledgers. Read them before reading the code. You own this now.
```

## TEST and HARNESS fix

One per domain with `TEST` or test-side `HARNESS` verdicts. Background. Before dispatching,
append the findings block to `.epf3/implement-tests/<n>.md` under `## Round <k>`, because that
ledger is the one file the author may read outside the test directory. Then extend the bundle:
when code changed since it was last built or refreshed (a `CODE` dispatch in an earlier round, a
ship fix wave), refresh the entries for the source files changed since the ledger's `Bundle at:`
commit per `../implement-tests/surface-bundle.md` (Refreshing it after a code change), which
moves that line to HEAD; then resolve each `surface` name of the findings to a stub
per the same file. The orchestrator adds names and stubs, never a statement of what the code does.

```
Agent(
  subagent_type:     test-author,
  description:       "Repair tests #<n> <domain> round <k>",
  prompt:            <payload>,
  run_in_background: true
)
```

The model is set by the round, from these rows of the model table, quoted:

| Row | Role | Named model | Licensed when |
|---|---|---|---|
| repair step-down | test-author | Sonnet | a repair of a test ruled wrong, in a run-tests round with no persisted failure in the domain |
| run-tests escalation | implementer or test-author as a run-tests worker | Opus | a test dispatched in an earlier round that still fails, or the round after a failed hash check |

The machine-readable table is `MODEL_TABLE` in `skills/setup-skills/hooks/guard-dispatch.py`.

A repair dispatch whose findings are all `TEST` and none persisted (a failure first seen in round 3 or 4 counts): `model: sonnet` and the payload
line `Model row: repair step-down`. A repair with a persisted failure in its domain, or the round after a failed
hash check (every worker of that round): `model: opus` and
`Model row: run-tests escalation`, never the step-down row, with the round history in the
payload as for a CODE fix. Both are fresh dispatches that name no effort. A dispatch carrying any
`HARNESS` finding names no model (the agent pins `opus`) unless a failure persisted; then it takes
the escalation row like any other repair.

```
Repair the tests named in the findings.

Ticket:       #<n>  <KEY> · <title>
Repo:         <owner/repo>, checked out at <absolute path>
Branch:       <branch>, already checked out. Do not switch branches.
Profile:      <core only | python-pytest | typescript-jest>
Skill dir:    <the installed skill link, <project dir>/.claude/skills/implement-tests>
Ledger:       <absolute path to .epf3/implement-tests/<n>.md in the main checkout>   findings under "Round <k>"
Test dir:     <absolute path of the top-level test directory>

Findings:
  <test id>  TEST | HARNESS
    message    <one line>
    authority  L<level>: "<the spec, ticket or bundle line, quoted>"
    change     <one line from the triage: what must change on the test side>
    surface    <the triager's surface names for this test, names only>

A persisted failure, or the round after a failed hash check: add `Model row: run-tests escalation`
after `Skill dir:` and, after `Ledger:`, a `History:` line naming the rounds that ran; their
findings are the `## Round <k>` sections of the ledger the author already reads, and nothing else
is added to its read list. A repair with only `TEST` findings, none persisted: add
`Model row: repair step-down` after `Skill dir:`.

Read only the findings, the failing test file, the files defining its fixtures and the ledger's
`## Bundle` sections. Do not read the profiles, `edge-cases.md` or the rest of the ledger.
Repair only what is named. Re-derive every expected value from the quoted line. Record each
change as a Repair: line in the ledger. A finding whose quoted line supports no assertion is
an ambiguous row, and the case is removed, not weakened.
```

The author cannot commit. On `done`, the orchestrator stages the repaired files by path and
commits `test(<scope>): repair <what> per <spec item>` with `Refs: #<n>`.

## What comes back

The implementer's and the author's short reports, per their own prompts. The orchestrator
reads a status and a commit SHA or none, writes the `dispatch` line in the round, and runs
the suite itself. It does not read a worker's evidence line as proof of anything.

## If a subagent is not installed

Stop before the round, naming the missing agent or hook. Never `general-purpose`: it edits
tests, reads what it likes, and grades itself.
