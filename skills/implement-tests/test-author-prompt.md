# Test-author dispatch

The authoring contract is not here. It is the system prompt of the `test-author` subagent,
staged at `agents/test-author.md` and linked into a repo's `.claude/agents/` by
`setup-skills`. The two scripts in this skill's `hooks/` run through the linked
`.claude/skills/implement-tests/`: the write and read guard from `guards.py`, the hygiene check
from the agent's frontmatter. This file is only the message that dispatch
carries, and when to send it.

## The dispatch

```
Agent(
  subagent_type:     test-author,
  description:       "Tests for #<n> <KEY>",
  prompt:            <the payload below, filled in>,
  run_in_background: <true at three or more tickets, else false>
)
```

No `isolation: worktree`: the orchestrator has already checked the ticket branch out and the
payload names that path. The author writes only test files there and cannot commit; the
orchestrator commits by path after the gate.

The first-suite dispatch names no model. `agents/test-author.md` pins `opus`. A repair dispatched
by `run-tests` may name one; that rule is in `../run-tests/triager-prompt.md`.

## Payload

```
Write the tests for this ticket.

Ticket:       #<n>  <KEY> · <title>
Repo:         <owner/repo>, checked out at <absolute path of the checkout>
Branch:       <branch>, already checked out. Do not switch branches.
Profile:      <core only | python-pytest | typescript-jest>
Skill dir:    <the installed skill link, <project dir>/.claude/skills/implement-tests>
Ledger:       <absolute path to .epf3/implement-tests/<n>.md in the main checkout>
Test dir:     <absolute path of the top-level test directory>
```

Nothing else. The ledger carries the ticket, the spec items, and the surface bundle. No
summary of the conversation, no description of what was implemented, no diff, no file list
from outside the test directory. If the author needs a fact that is in none of those, the
right outcome is a `needs surface` report, not a fuller payload.

## Resume payloads

The same agent is resumed, never re-dispatched, for `needs surface`, a gate failure, a
hygiene finding, or a matrix check failure. The message is the new material and nothing else:

```
Surface added to the ledger under "Bundle, round <k>": <symbol names>.
```

```
Collect gate, round <k>. These lines are import or type errors from collecting your files;
no test ran:
<the error lines, verbatim, nothing after them>
```

```
Hygiene, round <k>:
<the sensor output>
```

```
Matrix check, round <k>: <row> has status <s> but names no test on disk; ...
```

## Repair payloads from run-tests

`run-tests` dispatches a fresh `test-author` for `TEST` and test-side `HARNESS` verdicts. The
payload is the one above plus a findings block, and the ledger it names is the
`.epf3/implement-tests/<n>.md` ledger, which `run-tests` has appended the round history to:

```
Findings:
  <test id>  TEST
    message    <the runner's message, one line>
    authority  <level>: <the spec, ticket or bundle line, quoted>
    change     <what the triage says must change on the test side>
```

The model of a repair dispatch is set by `run-tests`, by a row of the model table, and the rule
lives in `../run-tests/triager-prompt.md`, not here.

The author repairs only what is named, re-derives every expected value from the quoted line,
and records each change as a `Repair:` ledger line.

## What comes back

Under fifteen lines: the status, the files with test counts, the six matrix counts, the
`Not written` line, the seams, the `needs surface` list, the ledger path. The orchestrator handles each status per
`SKILL.md` step 6.

## If the subagent is not installed

The dispatch fails when `test-author` is not in `.claude/agents/` or `~/.claude/agents/`, and
the hooks silently do not fire when `.claude/skills/implement-tests/hooks/` is missing or the
repo folder is not trusted. Check all three before dispatching; say what is missing and stop.

Do not fall back to a `general-purpose` dispatch, and do not write the tests in the main
thread. A general-purpose agent has `Bash`, reads the source, and writes tests that mirror it.
The main thread already holds the implementation in context. Either one produces the suite
this skill exists to avoid.
