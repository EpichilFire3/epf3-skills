# Mistakes

Recurring classes of bug in this repo, one entry per class. Each bug's own root cause is in its
fix commit (`git log --grep '^Root cause:'`). Maintained by `diagnose`. Correct an entry's
`Instead` line by hand when it is wrong; leave `Seen` alone.

Status: `candidate` (seen once), `recurring` (seen twice or more, mechanism pending), `encoded`
(a type, lint rule, helper, check or test now fails on it).

## hook-event-name-not-meaning: a hook event's name is read as what it means

Pattern:  code treats a Claude Code hook event as the lifecycle fact its name suggests (SubagentStop as "the agent finished") when the harness fires it on a narrower or broader condition (every turn end, including a turn ended to wait on its own background shell)
Where:    skills/recover/hooks/journal.py; any hook that records or acts on Stop, SubagentStop or SessionStart
Origin:   spec gap (pause-resume: Behaviour 5 and the TC "Only a stop line or a handled line finishes a run")
Instead:  check the harness docs for when the event fires and probe the edge cases (background work, resume, reload) before giving it a meaning; record the signal that actually distinguishes the states
Seen:     #135 2026-11-21
Status:   candidate
