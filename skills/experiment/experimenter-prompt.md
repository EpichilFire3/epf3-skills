# Experimenter dispatch

The run contract is not here. It is the system prompt of the `experimenter` subagent, staged at
`agents/experimenter.md` and linked into a repo's `.claude/agents/` by `setup-skills`. This file is only the
message that dispatch carries.

## The dispatch

```
Agent(
  subagent_type:     experimenter,
  description:       "Run experiment <slug>",
  prompt:            <the payload below, with both paths filled in>,
  run_in_background: true
)
```

Do not name a model. `agents/experimenter.md` pins one, and a model named on the dispatch
overrides it.

Background, always. A run takes minutes to an hour, and nothing in the main thread should sit
waiting on it. Several dispatches may run at once. The agent handles the shared machine through its
measurement lock.

## Payload

```
Run the experiment in this subrepo against this main repo.

Subrepo:   <absolute path to .epf3/experiment/<slug> in the main checkout>
Main repo: <absolute path to the main repo root>
```

Nothing else goes in the payload. No summary of the conversation, no hint about which arm you
expect to win, no request to look at something in particular. The card carries everything the run
needs, and it was approved as written. Anything added here is a second, unapproved card. If the
experimenter needs a fact to do the run, the fact belongs in the card, and the card goes back
through gate 1.

## If the subagent is not installed

The dispatch fails when `experimenter` is not in `.claude/agents/` or `~/.claude/agents/`. Say so
and stop.

Do not fall back to a `general-purpose` dispatch, and do not run the experiment in the main thread.
A general-purpose agent carries none of the run contract, it can dispatch agents of its own, and it
has no reason to leave the card alone. A main-thread run floods the caller's context with benchmark
output, and it runs timed measurements on the same machine as whatever the main thread does next.
