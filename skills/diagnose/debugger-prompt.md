# Debugger dispatch

The debugger's contract is not here. It is the system prompt of the `debugger` subagent, staged at
`agents/debugger.md` and linked into a repo's `.claude/agents/` by `setup-skills`. Its `Stop`
hook runs `hooks/check-debug-tags.py` beside this file, through the linked `.claude/skills/diagnose/`.
This file holds only the message each dispatch carries, and when to send it.

## Diagnose

One dispatch per bug, blocking (`run_in_background: false`). Nothing else can happen until the
diagnosis is in.

```
Agent(
  subagent_type: debugger,
  description:   "Diagnose <#n or id>",
  prompt:        <the payload below, filled in>
)
```

Do not name a model. The agent pins `opus`: a wrong root cause buys a wrong fix, and the input is
one bug.

```
Diagnose this bug.

Phase:     diagnose
Id:        <#n or id>
Repo:      <owner/repo>
Worktree:  <absolute path>, detached at <base sha> (origin/<integration>)
Evidence:  <absolute path to .epf3/diagnose/<id>/evidence/ in the main checkout>
Ticket:    #<n> | none
Report:    <the user's words or the ticket's symptom, verbatim, redacted>
Ledger:    <absolute path to .epf3/diagnose/<id>.md in the main checkout>
Skill:     <the installed skill link, <project dir>/.claude/skills/diagnose>
```

Write the returned agent's id into the ledger header. The Fix dispatch resumes that agent.

A second Diagnose dispatch, after a write-scope violation or a loop that was not red, adds one line:

```
Violation: <what the check found, verbatim>
```

## Fix

After the gate, to the same agent:

```
SendMessage(to: <debugger id>, message: <the payload below>)
```

```
Fix it.

Phase:     fix
Branch:    fix/<n>-<slug>, checked out in the worktree
Plan:      <the plan the gate approved, verbatim, with any change the user made>
Frozen:    <each test path and its hash>
Ticket:    #<n>
Ledger:    <absolute path to .epf3/diagnose/<n>.md; renamed from the Diagnose payload's path when step 5 filed the ticket>
Evidence:  <absolute path to .epf3/diagnose/<n>/evidence/, likewise>
```

When the harness cannot resume the agent (a new session, an expired id), dispatch a fresh
`debugger` with the Diagnose payload's fields, then the Fix fields, then
`Resume: the ledger holds the diagnosis; read it first`. The ledger is the memory either way.

## Findings

A failed check from step 8, or the blocking findings from the review, go to the same agent, once
per wave:

```
Fix these.

Phase:     fix
Findings:  <each failed check or blocking finding verbatim, one per line>
Frozen:    <unchanged>
```

## What never goes in a payload

No theory of the cause, no suspected file, no "it is probably", and no fix you would make, beyond
what the report itself says. The report and the evidence are the input. A payload that names the
answer gets that answer back.

## If the subagent is not installed

The dispatch fails when `debugger` is not in `.claude/agents/` or `~/.claude/agents/`. Say so and
stop.

Do not investigate in the main thread, and do not use `general-purpose`. Neither carries the
`Stop` hook. And the main thread holds the gate, so investigating there would have the gate judge
its own work.
