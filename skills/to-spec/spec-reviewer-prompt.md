# Spec reviewer dispatch

The review contract is not here. It is the system prompt of the `spec-reviewer` subagent, staged
at `agents/spec-reviewer.md` and linked into a repo's `.claude/agents/` by `setup-skills`. This file is only
the message that dispatch carries.

Keeping the contract in one place is deliberate. A copy of it here would be a second document to
maintain, and the two would disagree on the run where it mattered.

## The dispatch

```
Agent(
  subagent_type: spec-reviewer,
  description:   "Review spec against ledger",
  prompt:        <the payload below, with the round and both paths filled in>
)
```

Do not name a model. `agents/spec-reviewer.md` pins one, and a model named on the dispatch
overrides it.

Blocking. `to-spec` waits for the result and fixes what it returns before reporting.

## Payload

```
Review this spec against the ledger it was written from.

Round:  review | re-review
Spec:   <SPEC_PATH>
Ledger: <LEDGER_PATH>
```

Keep the returned agent id. The re-review, sent once after the fixes, resumes that agent, which
has already read the spec and the ledger:

```
SendMessage(to: <reviewer id>, message: <the payload below>)
```

```
Re-review this spec.

Round:    re-review
Findings: <the findings the fixes answered, verbatim, one per line>
Changed:  <the spec sections the fixes edited, by heading>
```

When it cannot be resumed (a new session, an expired id, a send that errors), dispatch a fresh
`spec-reviewer` with the first payload, `Round: re-review`, and the `Findings` and `Changed` lines.

Nothing else goes in the payload. No summary of the design, no note about which parts you were
unsure of, no request to focus on a section. Every one of those tells the reviewer what to think
before it has read anything, and the review is worth less for it. If the spec needs a caveat to be
understood, the caveat belongs in the spec.

## If the dispatch returns nothing

A dispatch that errors, times out or returns no `SPEC REVIEW` block did not review. Send it once
more. If that fails too, the review is `not run`: write no `Review:` line and say so in the report.
A re-review that is not run leaves the first review standing; the fixes went unchecked, so the
header reads `findings open`. Never read a missing block as `approved`.

## If the subagent is not installed

The dispatch fails when `spec-reviewer` is not in `.claude/agents/` or `~/.claude/agents/`. Say so
and stop. Do not fall back to a `general-purpose` dispatch: that agent can write, and a reviewer
holding Edit rewrites the spec instead of reporting on it, which loses the review and the record of
what was wrong with it in one step.
