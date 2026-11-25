# Documenter dispatch

The contract is not here. It is the system prompt of the `clean-room-documenter` subagent,
staged at `agents/clean-room-documenter.md` and linked into a repo's `.claude/agents/` by
`setup-skills`. This file is only the message each dispatch carries.

## The dispatch

```
Agent(
  subagent_type: clean-room-documenter,
  description:   "Document <slug> (<mode>)",
  prompt:        <the payload below, filled in>
)
```

Blocking. Do not name a model: the agent pins one. Resume the same agent with `SendMessage` for
review findings and for an answer to `needs input`, so it keeps what it learned about the
original; dispatch fresh only when the agent is gone.

## Payloads

**Spec.**

```
Document this original.

Mode:        <clean | port>
Quarantine:  <absolute path to ~/.cleanroom/<slug>>
Target:      <new name>, <language>, in <absolute target repo path>
Scope:       <whole public surface | the entry points named>
Skill dir:   <the installed skill link, <project dir>/.claude/skills/clean-room>
```

**Fix round.** `Review findings: <absolute path to reviews/review-<n>.md>. Fix the handoff.`

**Gap.**

```
Answer this spec gap with an addendum.

Mode:        <clean | port>
Quarantine:  <absolute path>
Addendum:    <n>
Question:    <the question, verbatim from the ticket or the command>
Skill dir:   <the installed skill link, as above>
```

**Verify.**

```
Run the held-out cases against the new implementation.

Quarantine:  <absolute path>
Target repo: <absolute path>, at origin/<integration branch>
Skill dir:   <the installed skill link, as above>
```

Nothing else goes in any payload. No summary of the original, no reading of the question, no
hint about which parts matter. Every fact the documenter needs is in the quarantine or the repo.

## If the subagent is not installed

The dispatch fails when `clean-room-documenter` is not in `.claude/agents/`, and
`guard-dispatch.py` refuses it when the quarantine guard is not linked. Say so and stop. Never
fall back to a `general-purpose` agent: it can write into the target repo, and nothing
separates what it read from what it writes.
