# Architecture

## What this repo is

A collection of small, independent tools that improve Claude Code. Each tool is its own folder under
the tools folder with its own README, installer and uninstaller, so a user can take one tool without the
others. Today there are seven tools. status-board: a VS Code panel listing what is blocked on the user
across every Claude Code session. wsl-notify: native Windows toasts for Claude Code sessions
running inside WSL, where clicking a toast brings the owning VS Code window forward with that
session open. input-cap: a lower height cap on the Claude Code VS Code chat
input, kept across extension updates. weekly-warning: Claude Code's weekly usage-limit warning
shown only from 95% instead of 70%, kept across Claude Code updates. group-right: a helper VS Code
extension that keeps the Claude Code editor group the rightmost one. slash-enter: a helper VS Code
extension that patches Claude Code's chat box so the first Enter on a half-typed slash command
completes its name.
browser: connects Claude Code to the browser already open on Windows, through an MCP server.

## Codemap

- `README.md` - the tool table and the rules for adding a tool.
- `wsl-notify/` - three parts:
  - setup scripts (`detect.py`, `install.py`, `uninstall.py`, sharing `_common.py`) that run once,
    from the repo checkout, in WSL; they pack and install the extension through
    `skills/setup-skills/shared/vscode_ext.py`, which also holds the editor server folders and the
    server CLI lookup;
  - the hook (`hook/notify.py`), run in place from the main checkout by Claude Code on every
    hooked event;
  - the helper VS Code extension (`extension/extension.js`, `extension/package.json`), installed
    into each editor's WSL server and running in every editor window.
- `input-cap/` - `patch.py` appends one marked rule to each Claude Code build's `webview/index.css`.
  Install wires it, run in place from the main checkout, as a `SessionStart` hook, so a build installed by
  an extension update is capped at the next session start. `install.py` and `uninstall.py` run once
  from the checkout and import `patch.py`.
- `weekly-warning/` - `patch.py` rewrites one gate in each native Claude Code binary under
  `~/.local/share/claude/versions/`, same length and in place, so weekly usage warnings need the
  configured threshold. Wired the same way as input-cap, as a `SessionStart` hook run in place, so a
  version an update installs or Claude Code restores to stock is patched at the next session start.
- `group-right/` and `slash-enter/` - each a helper VS Code extension (`extension/`) with an
  `install.py` that packs and installs it with the shared `install_into_editors` (`build_vsix` and each editor
  server's CLI), and an `uninstall.py`. They wire no hook. slash-enter's `extension/patch.js` rewrites
  `webview/index.js` and keeps `index.js.slash-enter-orig`; its `uninstall.py` restores from that backup.
- `status-board/` - `records.py`, the recording hook (SessionStart, UserPromptSubmit, PermissionRequest,
  PostToolBatch, Stop; run in place from the main checkout) and the reader the panel and `/whats-left`
  share; `extension/`, the panel; `install.py` and `uninstall.py`. State lives in
  `~/.local/state/claude-status-board/`: `sessions/` (one record each), `request.json` (the window
  asked to open a row tells the one that owns it) and `windows/` (each window's folders, so the board
  knows which one to bring forward).
- `browser/` - `install.py` asks Windows (one PowerShell probe) for the browser, its profile folder and
  Node, then registers `chrome-devtools-mcp` as a user-scope MCP server through the `claude` CLI;
  `uninstall.py` removes it and restores what it replaced. No hooks.

In wsl-notify, `install.py` imports `detect` and installs the extension with the shared `install_into_editors`; `uninstall.py` imports `strip_ours` and
`write_settings` from `install`. All three tools' installers (input-cap, wsl-notify, weekly-warning) also import `load_json` and `strip_hooks` from `skills/setup-skills/shared`, the
same two helpers the skills installer uses. status-board's installer also takes reading and rewriting
`settings.json` and the linked-worktree refusal from there. The hook and the extension import nothing from the repo.

## Boundaries and entry points

- **User -> setup scripts.** `python3 detect.py` (read-only report, `--json` for install),
  `python3 install.py [--dry-run] [--stop|--no-stop] [--silent|--sound]`,
  `python3 uninstall.py [--dry-run]`.
- **Setup scripts -> outside the repo.** Install writes `~/.claude/settings.json` (hooks, backed up
  first), `~/.local/share/claude-wsl-notify/` (`config.json`; a hook copied there by an older install is deleted),
  `~/.local/state/claude-wsl-notify/`, the registry key
  `HKCU\Software\Classes\AppUserModelId\ClaudeCode.Notify`, `%LOCALAPPDATA%\ClaudeCodeNotify\` and
  the helper extension in each editor's WSL server (via that server's own `*-server` CLI).
  Uninstall reverses each one.
- **Claude Code -> hook.** The hook reads the event payload as JSON on stdin. Wired events:
  Notification, PreToolUse and PostToolUse on AskUserQuestion, Stop, UserPromptSubmit,
  PostToolBatch, PermissionRequest. It also reads the session transcript named in the payload:
  for the session title, and for background tasks still running, which it finds by the wording of Claude Code's launch results (the task's
  output file) and the `<tool-use-id>` in each `<task-notification>`. That wording is undocumented;
  if it changes, pauses toast again as before rather than toasts going missing.
- **Hook -> Windows.** Every Windows call goes through `powershell.exe -EncodedCommand`
  (UTF-16LE base64): show a WinRT toast under the AUMID, or remove the session's toast from
  Action Center.
- **Toast click -> editor.** The toast's launch URI is
  `<scheme>://epichilfire3.claude-session-focus/focus?session=<id>&ipc=<socket>&folder=<cwd>`.
  The editor hands it to an arbitrary window.
- **Extension windows <-> each other and the hook, through files** in
  `~/.local/state/claude-wsl-notify/`: `focus-request.json` (the receiving window broadcasts a
  click; every window watches it and the owner acts), `windows/<ipc-socket>.json` (each window's
  URI scheme, read by the hook), `stamps/` (hook debounce), `asking/` (which agent's permission prompt is pending, per
  session), `focus.log`.
- **Extension -> Claude Code extension.** The internal command `claude-vscode.editor.open` with
  `{programmatic: 'honor-preferred-location'}`, which shows a session already open where it is,
  opens any other where `claudeCode.preferredLocation` says, and does not write that setting.
- **Extension -> Windows.** Raises its own window with Win32 calls through PowerShell, matching
  the window title on the workspace name and the editor's app name.
- **browser -> outside the repo.** The user-scope `chrome-devtools` entry in Claude Code's config
  (through `claude mcp`) and `~/.local/share/claude-browser/`. Claude Code then starts `npx` on
  Windows (`cmd.exe` from WSL), and the server attaches to the open browser.

## Invariants

- No tool imports from another tool's folder.
- A tool that changes anything outside the repo ships an uninstaller that reverses it, and both
  support `--dry-run`.
- Everything is stdlib-only Python 3.8+ or dependency-free JavaScript. No installer installs with
  pip or npm, and the `.vsix` is built without Node. The one exception to npm is browser's server:
  `npx` fetches the pinned `chrome-devtools-mcp` on Windows when Claude Code starts it.
- `hook/notify.py` imports nothing from the repo: it reads only its config from the install folder. So it repeats
  the AUMID, the extension id, the state and config paths and the default config from
  `_common.py`, and `extension.js` repeats the state path. These copies must agree.
- Every hook command install writes runs a script under the tool's folder in the tools folder of the main
  checkout, never a linked worktree: a real install from one is refused. Install and uninstall find and
  remove only commands containing `claude-wsl-notify` (earlier installs) or `/tools/wsl-notify/`, and
  never touch anyone else's hooks.
- No value reaches a PowerShell script unescaped: it is base64-encoded or single-quote-escaped
  before substitution.
- One toast per session: the toast tag is the session id, so a newer toast replaces an older one
  and a clear finds it.
- The extension acts only on a request whose IPC socket matches its own (or, with no socket,
  whose folder is inside its workspace), and only within 15 seconds of the click.
- `detect.py`'s canary strings are exactly the internal Claude Code API that `extension.js`
  calls. If one changes, so does the other.
- The toast icon is cached by Windows per AUMID: a new icon needs a new AUMID.

## Vocabulary

- **AUMID** - the Windows AppUserModelId the toasts are shown under (`ClaudeCode.Notify`). It
  gives the toast its "Claude Code" name and icon and keeps clicks from launching Claude Desktop.
- **Helper extension** - `epichilfire3.claude-session-focus`, the VS Code extension in this repo.
  Not the Claude Code extension, which it drives.
- **Server CLI** - the `<server>/bin/<commit>/bin/*-server` binary inside an editor's WSL server
  folder, used to install extensions without an editor window.
- **Kind** - what the hook does for an event: `input`, `stop`, `clear`, or nothing.
- **Warning gate** - the one check in Claude Code's bundled JavaScript that drops a server usage
  warning below the 70% cutoff (`if(e.utilization!==void 0&&e.utilization<Ae)return null;`).
  weekly-warning matches it by shape, since minified names change per version.
- **Canaries** - strings `detect.py` looks for in the Claude Code extension bundle to tell
  whether click-to-session still works after an update.

## Setup and CI

No build, linter or CI. The tests live at the repo root (`tests/tool_install/`, `tests/tools_import/`,
`tests/setup_tools/`, `tests/status_board/`) and run with pytest. Each tool runs from its folder; for wsl-notify,
`python3 detect.py` is both the pre-install check and the doctor, and `--dry-run` on install and
uninstall shows every change without making it. They only work on Windows with WSL 2 and
`powershell.exe` reachable from WSL.

The epf3-skills commit gate and ignore rules apply to this folder; it has no config of its own.
