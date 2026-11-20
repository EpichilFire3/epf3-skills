---
name: recover
description: "Pick up the subagents and workflow runs a VS Code restart, crash or /pause cut off, from the dispatch journal hooks keep for every session. Continues ad hoc agents by agent ID, hands pipeline work back as the command to retype, relaunches workflow runs from their run ID, hands over reports an old process finished, and leaves anything still running alone. In a fresh session it says which session owns the work. Arguments: none, drop, kill. Use when the user types /recover."
disable-model-invocation: true
---

# Recover

A restart kills every subagent and workflow run inside the session's Claude process. Hooks write
each one to the dispatch journal (`.dispatch/<session-id>.jsonl`, gitignored) as it starts,
finishes or is stopped, so what was cut off is on disk whether or not anyone paused. `/recover`
reads it and picks the work up.

The journal is the only source. Never read a session or agent transcript to work out what was
running. The harness may also have told this session that a background agent did not finish; if
you already continued that agent, the journal shows it running in this process and this skill
leaves it alone.

The journal script is `.claude/skills/recover/hooks/journal.py`; call it with `python3`. If it is
missing, say the install is missing `recover` and to run `/setup-skills`, and stop.

## Arguments

- `/recover`: recover as below.
- `/recover drop`: the user abandons this session's unfinished work. Run
  `python3 .claude/skills/recover/hooks/journal.py drop`, then `recovered`, report what was
  dropped, and stop. Nothing is continued.
- `/recover kill`: first run `python3 .claude/skills/recover/hooks/journal.py kill`, which kills
  this session's old Claude processes that are still alive (process ID and start time checked;
  never another session's, never this one). Put its output in the report (killed, no orphan
  process, or the error), then recover as below. Only on this argument; never kill on your own
  judgement.

## Steps

1. **Read the state.**

   ```bash
   python3 .claude/skills/recover/hooks/journal.py status --json
   ```

   `current` is this session (null when it has no journal), `others` every other session in the
   repo with unfinished work. In `current`: `unfinished` (each with `agent`, `type`, `description`,
   `role`, `cmd`, `status`), `workflows`, `undelivered`, `skipped` (damaged lines). The journal records the agent that
   dispatched each one (its parent): `unfinished` lists only the topmost cut-off agent of each
   tree, and `folded` holds the cut-off agents beneath one. A folded agent is never listed or
   retyped on its own. A journal call
   in any later step that exits non-zero is reported with its error under could-not-recover.

2. **For each entry in `current.unfinished`, by `status`:**

   - `running`: still running in this process. Leave it.
   - `orphan`: still running in an old Claude process. Leave it; list it. Running `/recover`
     again later picks it up once it finishes or its process is gone.
   - `dead` or `paused`, role `ad hoc`: continue it with `SendMessage`, `to` set to the agent ID:
     "You were interrupted by a VS Code restart (or /pause). Carry on with your task from where
     you stopped; check the state of any files you were changing before you continue." Never
     dispatch it again as a new Agent call. If the send fails, list it under could-not-recover
     with the error and run `handled <agent> "could not recover: <error>"`.
   - `dead` or `paused`, role `orchestrator` (a ticket orchestrator): never continue it with
     `SendMessage`. List it for re-dispatch by the epic orchestrator, which dispatches a fresh
     `ticket-orchestrator` for the ticket; that one resumes from the stage ledgers and runs no
     finished stage again. Then `handled <agent> "handed back"`, and the same for each agent in
     `current.folded`.
   - `dead` or `paused`, role `pipeline` (with or without a restart): never continue or re-send it. List its `cmd` for the user
     to retype (`/implement 412` and so on; the skill picks the ticket up from its own ledger), or,
     with no `cmd`, "rerun the step in the skill that sent it". Then
     `handled <agent> "handed back"`.

   A continued agent reports back like any background agent; its report arrives later in this
   conversation.

3. **For each entry in `current.workflows`** (a run whose process is gone, or stopped by `/pause`):
   relaunch it with the `Workflow` tool, `resumeFromRunId` set to its run ID, so it replays from
   its saved results (a run that had already finished replays from cache). Then
   `handled <run> "relaunched"`. A failed relaunch goes under could-not-recover with the error,
   then `handled <run> "could not recover: <error>"`.

4. **For each entry in `current.undelivered`**: an agent an old process finished after this one
   took over; nobody saw its report. Show the report to the user, then
   `delivered <agent>`.

5. **Other sessions** (`others`): never act on them. For each, list its session ID, last-active
   time and each unfinished dispatch and workflow run. If its process is gone: "reopen it from
   Session history (by the time and descriptions above) or Ctrl+Shift+T, and type /recover
   there", plus the `cmd` of each pipeline dispatch, which works from any session. If its process
   is alive: "still running in process <pid>", and no commands.

6. **Lift the pause and report.**

   ```bash
   python3 .claude/skills/recover/hooks/journal.py recovered
   ```

   Always, even with nothing to recover. It clears a `/pause`.

## Report

```
RECOVERED

  Continued          <type> <agent> (<description>)        reports arrive as they finish
  Old-process report <type> <agent>: <report>
  Still running      <type> <agent> in old process <pid>   run /recover again later, or /recover kill
  Retype             /implement 412                         <description>
  Workflows          <run> relaunched
  Could not recover  <type> <agent>: <error>
  Damaged lines      <n> skipped

  Other sessions
    <session> (last active <time>, process gone): <n> unfinished. Reopen it and type /recover there.
      Retype: <cmd>
    <session> (process <pid> alive): still running there.
```

Drop empty rows. With nothing anywhere: "Nothing to recover." and, if the session was paused,
"Pause lifted."
