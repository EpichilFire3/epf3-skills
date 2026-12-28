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
finished. Claude Code gives no event at the grant, so a long command keeps its row while nothing
waits on you. Selecting a row shows the message that first asked each item. A row with
options can be answered: the reply is typed into the session for you to send, or copied when its tab
is already open.

A session with nothing open is listed as working while it is busy or has background work, which
counts down as each finished task's notification arrives. If one arrives another way and the next
turn is interrupted or fails, an idle session stays listed as working until a later turn completes
or the session is resumed. That leftover count never puts it under "Needs you".

With wsl-notify installed, opening a row raises the owning window through it. A window with no folder
or an unsaved workspace may not come forward. Without wsl-notify it cannot be raised, and the board
says so. With wsl-notify the wrong VS Code window may be raised. After such a window's reload, a new
window may open instead.

## What is stored

`records.py`, the recording hook, runs in place from the main checkout on SessionStart,
UserPromptSubmit, PermissionRequest, PostToolBatch and Stop. It keeps one file per session in
`~/.local/state/claude-status-board/sessions/`, readable by you alone, holding the asking messages.
Nothing is sent off the machine. A record goes when its session's transcript does. `records.py list`
prints the board as JSON; `/whats-left` reads the same.
