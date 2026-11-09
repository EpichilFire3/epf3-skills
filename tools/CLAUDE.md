# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repo layout

A collection of independent Claude Code tools. Each tool is a top-level folder with its own `README.md`,
and tools never import across folders. A tool that changes `~/.claude/settings.json` or anything else
outside the repo ships an `install.py` and an `uninstall.py` that reverses it, both with `--dry-run`.
New tools also get a row in the table in the root `README.md`.

There is no build system, test suite or linter. Everything is stdlib-only Python 3.8+ (no `match`, no
`X | Y` type unions) plus, for `wsl-notify`, one plain-JS VS Code extension with no npm dependencies.

## wsl-notify

Windows toasts for Claude Code running in WSL. Clicking a toast raises the VS Code window that owns the
session and switches its Claude sidebar to that chat.

### Commands (run from `wsl-notify/`)

```bash
python3 detect.py                 # read-only environment report; also the post-install doctor
python3 detect.py --json          # the same data install.py consumes
python3 install.py --dry-run      # show what would change (options: --stop/--no-stop, --silent/--sound)
python3 install.py                # idempotent; rerun to change options
python3 uninstall.py --dry-run
python3 extension/build_vsix.py <out_dir>   # pack the helper extension into a .vsix (no Node/vsce)
```

These only work on Windows + WSL 2 with `powershell.exe` reachable. `install.py` and `uninstall.py`
without `--dry-run` change the real `~/.claude/settings.json` (backed up first), the Windows registry
and the editor's WSL server, so prefer `--dry-run` when checking a change. Click handling is logged to
`~/.local/state/claude-wsl-notify/focus.log`.

### How the pieces connect

1. `install.py` copies `hook/notify.py` to `~/.local/share/claude-wsl-notify/`, registers the toast
   AUMID `ClaudeCode.Notify` in the registry, builds the `.vsix` with `extension/build_vsix.py` and
   installs it into every editor's WSL server via that server's own CLI (found by `_common.editor_server_cli`),
   then wires the hook into `~/.claude/settings.json` on the events in `install.WIRING`.
2. Claude Code runs the installed `notify.py` on each event. `kind_of()` maps the event to `input`,
   `stop`, `clear` or nothing. It shows a toast tagged with the session id (a newer toast replaces the
   older one, and `clear` removes it from Action Center), with a launch URI
   `<scheme>://epichilfire3.claude-session-focus/focus?session=&ipc=&folder=`.
3. The editor delivers that URI to some window. `extension/extension.js` in that window writes
   `focus-request.json` to the shared state dir. Every window watches the file, and the one whose
   `VSCODE_IPC_HOOK_CLI` matches raises itself (Win32 via PowerShell, matching on the window title) and
   calls Claude Code's internal `claude-vscode.editor.open` command.
4. On activation each window writes `windows/<ipc-socket>.json` with its URI scheme, which the hook reads
   to choose `vscode://`, `cursor://` and so on.

### Invariants that span files

- **`hook/notify.py` is standalone on purpose** (it runs from the install dir, not the repo). It
  duplicates `AUMID`, `EXT_ID`, the state and config paths and the default config from `_common.py`, and
  `extension.js` duplicates the state dir. Change one, change them all.
- **`MARKER = "claude-wsl-notify"`** must appear in every hook command, since `install.strip_ours` (also
  used by `uninstall.py`) finds our hooks in `settings.json` by that substring. Hooks belonging to anyone
  else are left alone.
- **`detect.CLAUDE_EXT_CANARIES`** lists strings in Claude Code's extension bundle that `extension.js`
  depends on (`claude-vscode.editor.open`, `honor-preferred-location`). If you change how the extension
  opens a session, update the canaries too.
- **Windows caches toast icons per AUMID.** Changing the icon means changing `AUMID` everywhere it is
  defined.
- PowerShell scripts are passed as `-EncodedCommand` (UTF-16LE base64), and values substituted into them
  are base64-encoded or quote-escaped first, so they cannot inject code. Keep it that way.
- `install.py` imports `detect` and `extension/build_vsix`, and `uninstall.py` imports from `install`, so
  those module-level names are a shared API within the tool.

## Agent workflow

This repo uses the epf3 skills. Install them once per clone: clone epf3-skills
next to this repo and run `python3 skills/setup-skills/setup.py` there. The session brief
lists the lanes; start work through them.

- Codebase map: docs/ARCHITECTURE.md (committed) and .recon/index.md (derived). Ask Explore where
  things live; it reads the map first.
- Recurring bug classes and what prevents them: docs/MISTAKES.md. Read the entries whose Where matches the files you are changing.
- Integration branch: none. Like epf3-skills, this repo takes work straight on main; there is no development branch.

## input-cap

Caps the height of the Claude Code VS Code chat input by appending one marked rule to the extension's
`webview/index.css`, and re-applies it from a `SessionStart` hook so extension updates do not lose it.

### Commands (run from `input-cap/`)

```bash
python3 patch.py --check            # read-only: each build is capped, stale or unsupported
python3 install.py --dry-run        # option: --max-height '<css length>'
python3 uninstall.py --dry-run
```

`install.py` and `uninstall.py` without `--dry-run` change the real `~/.claude/settings.json` (backed up
first) and the installed extension's CSS.

### Invariants

- **`patch.py` is standalone on purpose**: the installed copy in `~/.local/share/claude-input-cap/` is the
  hook. `install.py` and `uninstall.py` import it for its paths and functions, and `uninstall.py` imports
  `strip_ours`, `write_settings` and friends from `install`.
- **`MARKER = "claude-input-cap"`** must appear in the hook command; `strip_ours` finds our hook by it.
- **Both input layers are capped together.** The input is a `contenteditable` (`messageInput_<hash>`)
  under a mirror that draws the coloured text (`mentionMirror_<hash>`). The class names are read from each
  build's CSS, and a build missing either is left alone and reported once as unsupported.
- **The value is validated** (`SAFE_VALUE`) before it is written into CSS, so it cannot close the rule.
- In hook mode `patch.py` prints only a JSON `systemMessage`, only on a change, and never exits non-zero.
