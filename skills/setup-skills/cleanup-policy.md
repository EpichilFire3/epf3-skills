# The cleanup policy

What epf3 removes unasked, what it only reports, and who does each. Written here once. `ship`
(`../ship/SKILL.md`, step 13), the session-start sweep (`hooks/sweep.py`), `experiment`,
`research` and the hooks cite this file and never restate it. Any other worktree or working
file is removed only on the user's word.

## Words

- **Dirty**: a worktree with tracked changes or untracked files that are not ignored. Ignored
  files never make a worktree dirty and never block its removal.
- **Live**: a worktree with a live session's working directory in it or under it. Never removed,
  whatever its age or merge state.
- **Idle**: no commit, and no change to a tracked or unignored file, for the threshold. The
  sweep's leftover report calls a worktree idle at 7 days; removal needs 30.
- **Without force**: `git worktree remove <path>` and `git branch -d <branch>`, never `--force`
  or `-D`. A worktree git refuses to remove that way (dirty, locked) and a branch git refuses to
  delete (checked out, not merged) are left in place and listed.

## Removed unasked

| What | When | Who |
| --- | --- | --- |
| Worktree whose branch is merged into the integration branch, clean, not live | right after the merge; at every session start for any the sweep finds | `ship`; the sweep |
| Worktree whose branch is not merged, clean, idle 30 days or more, not live. The branch stays, locally and on the remote | at every session start | the sweep |
| Empty folders under the worktree root | after the sweep's removals | the sweep |
| The ticket's derived ship files: review diff, previous and fix diffs, sensor output, merge message, the visual folder. Its ledgers, in every working folder, stay | at the merge | `ship` |
| The brainstorm's docs worktree `.worktrees/docs-<slug>` and its `docs/<slug>` branch, once its `docs/` changes are committed into the epic's first ticket, without force | at `implement`'s Dispatch step 4, when the first ticket's worktree is made | `implement` |
| The experiment subrepo | in the step that writes the experiment record | `experiment` |
| Research scratch, where all generated data goes. Only the dossier and the index stay | before the run ends, abandoned runs included | `research` |
| Per-session scratch of Claude Code, whose session is dead by its journal process, or that nobody touched for 2 days | at every session start | the sweep |
| Dispatch journal files older than 30 days | at every session start | `recover/hooks/journal.py` |
| The hooks' per-session state files: `edit-count-<session>.json` and `context-nudge-<session>.json`, 30 days old; the one-shot run marker, when its ledger no longer reads running | when the hook next runs | `edit-counter.py`, `context-nudge.py`, `one-shot/hooks/run_guard.py` |
| A worktree a skill made for one check or one merge: `ship`'s `scratch-<sha7>` (`ship/commits.md`) and merge worktree (`ship/moved-target.md`), `diagnose`'s scratch worktree (`diagnose/investigate.md`), `one-shot`'s baseline worktree (`one-shot/SKILL.md`) | right after the check or the baseline run it was made for; the merge worktree after a refused push, and after the merge | the skill that made it: `ship`, `diagnose`, `one-shot` |

The last five rows were in force before this policy and are unchanged; naming them is what makes
the list complete. A branch is deleted with `git branch -d` only. When it refuses, `ship` says so,
keeps the branch and finishes the rest of its cleanup.

## Reported, never removed

- **A dirty worktree** is never removed automatically. The sweep's leftover report lists every
  one marked dirty, apart from the clean ones, each time it runs, whether or not its triggers
  fire. The user's confirmation in that report is the one path that removes it, in two steps: say
  what would be lost (`git -C <path> status --short`), remove without force, and only after the
  user confirms a second time force it. That is the one forced removal epf3 makes.
- **A worktree that cannot be removed without force**, selected by an automatic cleanup: left in
  place and listed. A locked one is listed marked locked, and nothing forces it: the user unlocks
  it by hand.
- **A clean unmerged worktree** idle under 30 days stays; the report lists it when it crosses its
  own triggers (idle 7 days, or the leftovers total over 2 GB). Removing it is the user's word.
- **A working folder over 1 GB** is listed with its size. Nothing is deleted for size.

## Never

Force a removal unasked, delete a branch with `-D`, `rm` a registered worktree, delete a dirty
worktree by age, or delete anything by size or by a status line read after the fact. Working data
goes only at the step where it becomes garbage (merge, record written, run end) or under the
worktree rules above.
