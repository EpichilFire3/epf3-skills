# status-board

A panel in VS Code's right sidebar listing what is blocked on you across every Claude Code session on
this machine: sessions with open items first, newest first, then sessions still working.

```bash
python3 install.py --dry-run
python3 install.py                  # refuses a linked worktree; reload the editor windows afterwards
python3 uninstall.py --dry-run
```

## Open items

Two things make one: a permission prompt, and an answer that ends with this block:

```
**Open for you**
1. Which database should the service use?
   - Postgres
   - SQLite
2. Send me the staging URL.
```

The top-level lines are the items, the indented list lines their options. Claude writes the block
because your `~/.claude/CLAUDE.md` tells it to; the tool does not add that rule.

A question dialog asks through a permission prompt, so it shows as a permission row. Your next
message in the session closes its items, and so does Dismiss. A background task waking the session
closes nothing. A permission item closes when the prompt is refused, or when the allowed tool has
finished. Selecting a row shows the message that first asked each item. A row with
options can be answered: the reply is typed into the session for you to send, or copied when its tab
is already open. With wsl-notify installed, opening a row raises the owning window through it.
Without it, a window with an unsaved workspace or no folder
cannot be raised, and the board says so.

## What is stored

`records.py`, the recording hook, runs in place from the main checkout on SessionStart,
UserPromptSubmit, PermissionRequest, PostToolBatch and Stop. It keeps one file per session in
`~/.local/state/claude-status-board/sessions/`, readable by you alone, holding the asking messages.
Nothing is sent off the machine. A record goes when its session's transcript does. `records.py list`
prints the board as JSON; `/whats-left` reads the same.
