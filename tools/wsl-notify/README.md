# claude-wsl-notify

Part of the [epf3 tools](../README.md).

Native Windows toasts for [Claude Code](https://claude.com/claude-code) running in WSL, with click-to-session
for the VS Code extension: click the toast and the right editor window comes forward with that exact chat
open, even when you run many sessions in parallel.

```
 Windows toast (Claude Code)                     VS Code, jsonrag [WSL: Ubuntu]
 +--------------------------------------+        +-----------------------------+
 | Your choice is needed in Claude      |  click | ...        | Claude Code    |
 | session "Refactor the parser"        | -----> |            | > Refactor the |
 +--------------------------------------+        |            |   parser       |
                                                  +-----------------------------+
```

## What you get

- A toast when a session needs you: "Your permission is needed" for a tool permission prompt, "Your
  choice is needed" when Claude asks a question. The toast names the session (your `/rename` title,
  else the auto title). The idle reminder Claude Code sends a minute after a turn does not toast.
- Toasts show as **Claude Code** with the Claude Desktop icon, not "Windows PowerShell". Clicking never
  launches Claude Desktop.
- **Click to session** (VS Code extension sessions): raises the editor window that owns the session and
  opens that chat. One already open in a tab or the sidebar is shown there; any other opens where
  `claudeCode.preferredLocation` says: the Claude sidebar for `sidebar`, an editor tab for `panel`.
  Works with several windows open.
- **One toast per session**: a newer toast replaces the older one, and the toast is removed from Action
  Center as soon as you reply, answer the question, or answer the permission prompt. A permission prompt
  you deny without telling Claude what to do instead ends the turn and fires no hook, so that toast
  goes when you next send a message.
- Optional: a toast when Claude finishes a turn (`--stop`), silent toasts (`--silent`).
- No dependencies to install: Python 3 in WSL and the PowerShell that ships with Windows.

## Install

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills/tools/wsl-notify
python3 detect.py              # read-only report of what works on this machine
python3 install.py --dry-run   # show what would change
python3 install.py             # options: --stop, --silent
```

Then reload each editor window (Developer: Reload Window) so the helper extension loads. Rerun
`install.py` any time to change options; it is idempotent. `python3 detect.py` doubles as a doctor.

## Assumptions

The setup this was built and tested on, and what each assumption costs you if it does not hold.

| Assumption | If it does not hold |
|---|---|
| Windows 10/11 with WSL 2 and Windows interop on (`powershell.exe` callable from WSL) | Nothing works. `detect.py` reports FAIL. |
| Windows PowerShell 5.1 (ships with Windows) | Toasts use WinRT through it; PowerShell 7 alone is not used. |
| Python 3.8+ in WSL | `detect.py` reports FAIL. |
| Claude Code runs inside WSL, settings at `~/.claude/settings.json` | Native-Windows Claude Code is not supported. |
| Windows notifications on, Focus Assist / Do Not Disturb off | Toasts are suppressed by Windows. `detect.py` checks the first. |
| Claude Desktop installed from the Microsoft Store (MSIX) | Optional: only the icon comes from it. Without it the toast uses a generic icon. |
| For click-to-session: a VS Code-family editor connected to WSL, with the Claude Code extension installed in the WSL server | Toasts still appear; clicking just dismisses them. |
| The editor's URI scheme (`vscode://`, `cursor://`, ...) is registered on Windows | Normal editor installs do this. Without it clicks do nothing. |
| Default `window.title`, or a custom one that includes `${rootName}` | The session still switches, but the window is not brought forward. `detect.py` warns. |
| Only one editor window per workspace folder | Each window is identified by its IPC socket, so this mostly does not matter; it only matters for raising the window, which matches by title. |
| Sessions started from a terminal (`claude` CLI) | Toast only. Clicking dismisses; focusing the terminal tab is not implemented. |

Tested on: Windows 11, WSL 2 Ubuntu, VS Code with the Claude Code extension 2.1.x. VS Code Insiders,
Cursor and Windsurf are detected and handled by the same code but are untested.

## How it works

```
Claude Code (in WSL) --hook--> notify.py --powershell.exe--> WinRT toast (AUMID "ClaudeCode.Notify")
                                                                   | click
                                                                   v
          <scheme>://epichilfire3.claude-session-focus/focus?session=<id>&ipc=<socket>&folder=<cwd>
                                                                   |
   editor delivers the URI to some window --> helper writes ~/.local/state/claude-wsl-notify/focus-request.json
                                                                   |
   every window's helper watches that file; the one whose VSCODE_IPC_HOOK_CLI matches:
     1. raises its own window (Win32 SetForegroundWindow via powershell.exe)
     2. runs Claude Code's `claude-vscode.editor.open <session>`
```

Pieces:

- `hook/notify.py`: the Claude Code hook (stdlib only). Hooks run it in place from the tools folder of the main checkout, so a change there is live at the next event.
- `extension/`: the helper extension, `epichilfire3.claude-session-focus`, installed into each editor's WSL
  server with that server's own CLI (no editor window needed). Built into a `.vsix` without Node.
- `detect.py`, `install.py`, `uninstall.py`: one-time setup, all with `--dry-run` where it matters.

What install changes:

| Where | What |
|---|---|
| `~/.claude/settings.json` | Hooks on Notification, PreToolUse/PostToolUse (AskUserQuestion), Stop, UserPromptSubmit, PostToolBatch, PermissionRequest. Backed up first. Existing hooks are kept. |
| `~/.local/share/claude-wsl-notify/` | `config.json` (a `notify.py` copied by an older install is deleted) |
| `~/.local/state/claude-wsl-notify/` | debounce stamps, the pending permission-prompt record per session, click requests, per-window records, `focus.log` |
| Each editor's WSL server | the helper extension |
| Windows registry `HKCU\Software\Classes\AppUserModelId\ClaudeCode.Notify` | toast name and icon |
| `%LOCALAPPDATA%\ClaudeCodeNotify\claude.png` | copy of the Claude Desktop icon |

## Configuration

`~/.local/share/claude-wsl-notify/config.json` (or rerun `install.py` with flags):

```json
{
  "events": { "input": true, "stop": false },
  "sound": true,
  "debounce_seconds": 5,
  "clear_on_answer": true
}
```

Claude also ends its turn to wait for background subagents or background commands. While one of
those has not reported back, the "finished" toast is not shown, so it arrives only at the real end. A task
whose output file has not changed for 15 minutes no longer counts, so a task orphaned by a
restarted Claude Code process cannot hold toasts back for good.

## Known fragility

- **Undocumented Claude Code internals.** Click-to-session calls the extension's internal command
  `claude-vscode.editor.open` with `{programmatic: 'honor-preferred-location'}`, which shows a session
  that is already open where it is, opens any other where `claudeCode.preferredLocation` says, and
  leaves that setting alone. The public `vscode://anthropic.claude-code/open?session=` link ignores the
  setting and opens a session that is not already open in an editor tab, which is why this exists.
  `detect.py` checks the extension bundle for the strings this depends on and warns when an update
  removes them.
- **Window raise matches by title** (`<workspace> [WSL: <distro>] ... <app name>`).
- **Windows caches toast icons per AUMID.** If you change the icon, change `AUMID` in the code too.

## Troubleshooting

- `python3 detect.py` first.
- Clicks: `~/.local/state/claude-wsl-notify/focus.log` records every click: received, handled, raised.
- No toast at all: check Windows notification settings for "Claude Code" and Focus Assist.
- Two toasts per event: an older notification hook is still wired; `detect.py` lists likely duplicates.

## Uninstall

```bash
python3 uninstall.py --dry-run
python3 uninstall.py
```

Removes the hooks (with a backup of `settings.json`), the helper extension, the registry key, the icon
copy, and both data folders.

## Prior art

- [anthropics/claude-code#67220](https://github.com/anthropics/claude-code/issues/67220): the native
  `windows_toast` request (closed, not planned); its follow-up explains the AUMID and icon-cache pitfalls.
- [777genius/agent-notifications](https://github.com/777genius/agent-notifications),
  [mylee04/code-notify](https://github.com/mylee04/code-notify),
  [kmio11/cc-notification](https://github.com/kmio11/cc-notification): broader or native-Windows tools.
  Use them if you are not on WSL + VS Code.

## License

MIT, see [LICENSE](../LICENSE).
