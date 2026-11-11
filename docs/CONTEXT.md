# Glossary

Terms used across the epf3 skills. Definitions only.

## Restarts and recovery

**Window reload.** VS Code's "Developer: Reload Window". The extension host restarts; the VS Code
application stays up.

**Full restart.** Quitting VS Code and launching it again, including the relaunch an update does.
Not the same as a window reload.

**Dispatch.** One call to the Agent tool, identified by the agent ID the harness gives it.

**Pipeline dispatch.** A dispatch whose agent is a pipeline role (implementer, test-author,
test-triager, ship-reviewer, spec-reviewer, experimenter, debugger, clean-room-documenter,
clean-room-reviewer). It belongs to the skill that sent it and is recovered by retyping that
skill's command.

**Ad hoc dispatch.** Any dispatch that is not a pipeline dispatch: Explore, research, a
general-purpose agent. Recovered by continuing the agent by its ID.

**Workflow run.** One call to the Workflow tool, identified by its run ID. Not a dispatch; recovered
by relaunching it from its run ID in the session that started it.

**Dispatch journal.** The per-session, append-only record of dispatches starting and stopping,
written by hooks whether or not the user paused.

**Unfinished dispatch.** A dispatch with no stop line and no handled line in the journal after its
latest start line. A stopped-by-pause line does not finish it.

**Handled.** Marked in the journal as dealt with without the agent finishing: handed back by
`/recover` as a command to retype, could not be recovered, relaunched (a workflow run), dropped,
or a workflow run `/pause` found already finished.

**Pause.** The `/pause` command: stop sending new dispatches, deal with the running ones, and tell
the user it is safe to restart.

**Recover.** The `/recover` command: read the dispatch journal and pick up every unfinished
dispatch, after a pause or after a restart nobody planned.

**Orphan process.** The Claude process from before a restart that is still running after it.
