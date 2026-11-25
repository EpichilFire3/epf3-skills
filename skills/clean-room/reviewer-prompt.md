# Reviewer dispatch

The review contract is not here. It is the system prompt of the `clean-room-reviewer` subagent,
staged at `agents/clean-room-reviewer.md` and linked into a repo's `.claude/agents/` by
`setup-skills`. This file is only the message each dispatch carries.

## The dispatch

```
Agent(
  subagent_type: clean-room-reviewer,
  description:   "Screen <slug> round <n>",
  prompt:        <the payload below, filled in>
)
```

Blocking. Do not name a model: the agent pins one. A fresh dispatch every round, never a
resumed one: a reviewer that remembers the last round reviews the fixes, not the document.

## Payloads

**Spec** (and addendum: name the addendum file as the handoff).

```
Screen this handoff.

Mode:        <clean | port>
Handoff:     <absolute path to handoff/spec.md or handoff/addendum-<n>.md>
Fixtures:    <absolute path to handoff/fixtures>
Source:      <absolute path to source/>
Scan:        <absolute paths to shared-idents-<n> and shared-shingles-<n>, clean mode only>
Skill dir:   <the installed skill link, <project dir>/.claude/skills/clean-room>
```

**Verify.**

```
Compare the new implementation with the original.

Mode:        verify
New code:    <absolute paths of the new implementation's source directories>
Spec:        <absolute path to the released .epf3/spec/<slug>.md>
Source:      <absolute path to source/>
Skill dir:   <the installed skill link, as above>
```

The orchestrator writes the returned block to `reviews/review-<n>.md` (or `verify/review.md`)
unchanged, because the documenter's fix round reads it from there.

Nothing else goes in the payload: no summary, no note on what was fixed since last round, no
request to focus anywhere.

## If the subagent is not installed

Say so and stop. A `general-purpose` reviewer can write, and a screen that edits the handoff
leaves no record of what it caught.
