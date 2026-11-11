---
name: pause
description: "Make a session safe to restart VS Code in: block new subagents, stop every subagent and workflow run this session is running, record each in the dispatch journal, and say it is safe to restart. /recover picks them up afterwards. Optional: the journal already records every dispatch, so an unplanned restart is recoverable too. Use when the user types /pause."
disable-model-invocation: true
---

# Pause

`/pause` is the step before a planned VS Code restart or update. It stops everything this session
has running, so the restart can happen now instead of after the longest agent, and leaves the
dispatch journal saying exactly what was stopped. `/recover` continues it afterwards.

It never waits for an agent to report. Continuing an agent by its ID keeps its whole history, so
stopping one costs only the step it was on.

The journal script is `.claude/skills/recover/hooks/journal.py`; call it with `python3`.

## Steps

1. **Mark the session paused.**

   ```bash
   python3 .claude/skills/recover/hooks/journal.py pause
   ```

   This writes the paused line (from now on the session's Agent calls are refused until
   `/recover`) and prints JSON: `stop_agents` (each with `agent`, `label`, `role`) and
   `stop_workflows` (each with `run` and `task`). If the script is missing, say the install is
   missing `recover` and to run `/setup-skills`, and stop. If it exits non-zero, the paused line
   was not written: report "NOT PAUSED" with its error, say it is not safe to rely on the pause,
   and stop. Any later step whose journal call fails is reported with its error in the report.

2. **Stop each agent** in `stop_agents` with `TaskStop`, `task_id` set to its `agent`. Stop all of
   them, without waiting for any to finish. An agent that has already finished makes `TaskStop`
   fail; leave it out of the next step.

3. **Stop each workflow run** in `stop_workflows` with `TaskStop` on its `task`. A run the stop
   reports as not running had already finished: record it handled instead of stopped:

   ```bash
   python3 .claude/skills/recover/hooks/journal.py handled <run> "finished before pause"
   ```

4. **Record what was stopped**, agent IDs and run IDs together:

   ```bash
   python3 .claude/skills/recover/hooks/journal.py stopped <agent-or-run> ...
   ```

5. **Report** and end the turn. Nothing else this turn: no new work, no dispatches.

## Report

```
SAFE TO RESTART

  Stopped    <label>                       one line per agent; "(pipeline)" after a pipeline role
             workflow run <run>            one line per run
             (nothing was running)         when both lists were empty
  New agents blocked until /recover.

Restart or update VS Code now. Afterwards, in this chat (Ctrl+Shift+T or Session history brings
it back), type /recover.
```

A second `/pause` stops nothing and reports the same. `/pause` sends no notification of its own;
where wsl-notify is installed, its idle toast fires when this turn ends.
