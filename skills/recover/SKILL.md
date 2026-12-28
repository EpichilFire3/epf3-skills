---
name: recover
description: "Pick up the subagents and workflow runs a VS Code restart, crash or /pause cut off, from the dispatch journal hooks keep for every session. Continues ad hoc agents by agent ID, hands pipeline work back as the command to retype, relaunches workflow runs from their run ID, hands over reports an old process finished, and leaves anything still running alone. In a fresh session it says which session owns the work. Arguments: none, drop, kill. Use when the user types /recover."
disable-model-invocation: true
---

# Recover

A restart kills every subagent and workflow run inside the session's Claude process. Hooks write
each one to the dispatch journal (`.epf3/dispatch/<session-id>.jsonl`, gitignored) as it starts,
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
  dropped, and stop. Nothing is continued. It also sets `Status: stopped` on a one-shot or epic run
  ledger that reads `running` when no other live session works in the repo, and prints a line for
  each (and for each it left, with the reason): a run ledger a crash left behind blocks the
  `/sync-skills` migration until then. While the migration has not moved them, it reaches the old
  top-level run ledgers and this session's old journal too.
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
   `role`, `cmd`, `status`), `workflows`, `undelivered`, `skipped` (damaged lines). The journal
   records the agent that dispatched each one (its parent): `unfinished` lists a dead ticket
   orchestrator and not the cut-off agents beneath it, which `folded` holds. A folded agent is never
   listed or retyped on its own. A journal call in any later step that exits non-zero is reported
   with its error under could-not-recover.

2. **For each entry in `current.unfinished`, by `status`:**

   - `running`: still running in this process. Leave it.
   - `orphan`: still running in an old Claude process, or waiting there on background work it
     started (`waiting` is true; its turn ended, but it starts again when that work finishes and
     has not reported). Leave it; list it. Running `/recover` again later picks it up once it
     finishes or its process is gone.
   - `dead` or `paused`, role `ad hoc`: continue it with `SendMessage`, `to` set to the agent ID:
     "You were interrupted by a VS Code restart (or /pause). Carry on with your task from where
     you stopped; check the state of any files you were changing before you continue." Never
     dispatch it again as a new Agent call. If the send fails, list it under could-not-recover
     with the error and run `handled <agent> "could not recover: <error>"`.
   - `dead` or `paused`, role `orchestrator` (a ticket orchestrator): never continue it with
     `SendMessage`, and never dispatch one yourself. List it only, naming the run's command
     (`/implement epic <e>` or `/one-shot <slug>`; `status` prints it: the one-shot run bound to
     this session, as one-shot's run guard reads it (`.epf3/oneshot/active.json` names the session and
     the run ledger reads `Status: running`), else the one `.epf3/implement/epic-*.md` reading
     `Status: running`, else both forms): re-dispatch belongs to the epic run, when the user runs
     that command again, which dispatches a fresh `ticket-orchestrator` unless the ticket is held
     or has an open referral;
     that one resumes from the stage ledgers and runs no finished stage again. Then
     `handled <agent> "handed back"`, and the same for each agent in `current.folded`.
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
   `delivered <agent>`. Until then the user is told on every prompt (`undelivered report from
   <agent>, type /recover`, from the journal hook); the hook never carries the report, and
   `delivered` is what stops it.

5. **Other sessions** (`others`): never act on them. For each, list its title (Report, below), last-active
   time and each unfinished dispatch and workflow run. If its process is gone: "reopen it from
   Session history (by the time and descriptions above) or Ctrl+Shift+T, and type /recover
   there", plus the `cmd` of each pipeline dispatch, which works from any session, and for a
   ticket orchestrator the line print_status prints: the epic run re-dispatches it when its command
   runs again. If its process is alive: "still running in process <pid>", and no commands.

6. **Lift the pause and report.**

   ```bash
   python3 .claude/skills/recover/hooks/journal.py recovered
   ```

   Always, even with nothing to recover. It clears a `/pause`.

## Report

Name a session by its title, never by its ID. The title is the last `customTitle`, else the last
`aiTitle`, in `~/.claude/projects/<project>/<session id>.jsonl`: search for those two fields and
read nothing else of the file. Give the ID only when neither is there.

```
RECOVERED

  Continued          <type> <agent> (<description>)        reports arrive as they finish
  Old-process report <type> <agent>: <report>
  Still running      <type> <agent> in old process <pid>   run /recover again later, or /recover kill
  Retype             /implement 412                         <description>
  Ticket orchestrator <agent> (<description>)               run <the run's command, as status prints it> again
  Workflows          <run> relaunched
  Could not recover  <type> <agent>: <error>
  Damaged lines      <n> skipped

  Other sessions
    <title> (last active <time>, process gone): <n> unfinished. Reopen it and type /recover there.
      Retype: <cmd>
    <title> (process <pid> alive): still running there.
```

Drop empty rows. With nothing anywhere: "Nothing to recover." and, if the session was paused,
"Pause lifted."
