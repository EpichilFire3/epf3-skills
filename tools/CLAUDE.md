# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repo layout

A collection of independent Claude Code tools. Each tool is its own folder under the `tools` folder with its own `README.md`,
and tools never import from each other's folders (install-time code may come from
`skills/setup-skills/shared`). A tool that changes `~/.claude/settings.json` or anything else
outside the repo ships an `install.py` and an `uninstall.py` that reverses it, both with `--dry-run`.
New tools also get a row in the table in `tools/README.md`.

There is no build system or linter. The tests live at the repo root, under `tests/tool_install/`,
`tests/tools_import/`, `tests/setup_tools/` and `tests/status_board/`, and run with pytest. Everything is stdlib-only Python 3.8+ (no `match`, no
`X | Y` type unions) plus plain-JS VS Code extensions with no npm dependencies (`wsl-notify`, `group-right`, `slash-enter`, `status-board`).

## wsl-notify

Windows toasts for Claude Code running in WSL. Clicking a toast raises the VS Code window that owns the
session and opens that chat: where it is already open, else where `claudeCode.preferredLocation` says
(the Claude sidebar or an editor tab).

### Commands (run from `wsl-notify/`)

```bash
python3 detect.py                 # read-only environment report; also the post-install doctor
python3 detect.py --json          # the same data install.py consumes
python3 install.py --dry-run      # show what would change (options: --stop/--no-stop, --silent/--sound)
python3 install.py                # idempotent; rerun to change options
python3 uninstall.py --dry-run
```

These only work on Windows + WSL 2 with `powershell.exe` reachable. `install.py` and `uninstall.py`
without `--dry-run` change the real `~/.claude/settings.json` (backed up first), the Windows registry
and the editor's WSL server, so prefer `--dry-run` when checking a change. Click handling is logged to
`~/.local/state/claude-wsl-notify/focus.log`.

### How the pieces connect

1. `install.py` registers the toast
   AUMID `ClaudeCode.Notify` in the registry, then builds the `.vsix` and installs it into every editor's WSL
   server via that server's own CLI with the shared `install_into_editors` (it, `editor_server_cli` and `build_vsix` live in `skills/setup-skills/shared/vscode_ext.py`; `uninstall.py` uses `uninstall_from_editors`),
   then wires the hook into `~/.claude/settings.json` on the events in `install.WIRING`.
2. Claude Code runs `hook/notify.py` in place from the main checkout on each event; `install.py` deletes the copy older installs left in `~/.local/share/claude-wsl-notify/`. `kind_of()` maps the event to `input`,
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

- **`hook/notify.py` is standalone on purpose** (it reads only its config from the data dir). It
  duplicates `AUMID`, `EXT_ID`, the state and config paths and the default config from `_common.py`, and
  `extension.js` duplicates the state dir. Change one, change them all.
- **`MARKER = "claude-wsl-notify"`** (copied-script hooks) or the `/tools/wsl-notify/` path (in-place hooks) must appear in every hook command, since `install.strip_ours` (also
  used by `uninstall.py`) finds our hooks in `settings.json` by that substring (through `strip_hooks` in
  `skills/setup-skills/shared`, which the skills installer, input-cap and weekly-warning use too). Hooks belonging to
  anyone else are left alone.
- **`detect.CLAUDE_EXT_CANARIES`** lists strings in Claude Code's extension bundle that `extension.js`
  depends on (`claude-vscode.editor.open`, `honor-preferred-location`). If you change how the extension
  opens a session, update the canaries too.
- **Windows caches toast icons per AUMID.** Changing the icon means changing `AUMID` everywhere it is
  defined.
- PowerShell scripts are passed as `-EncodedCommand` (UTF-16LE base64), and values substituted into them
  are base64-encoded or quote-escaped first, so they cannot inject code. Keep it that way.
- `_common.EDITORS` adds each editor's `scheme` and `settings` to `vscode_ext.EDITOR_SERVERS` (name and server folder).
- `install.py` imports `detect`, and `uninstall.py` imports from `install`, so
  those module-level names are a shared API within the tool.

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

- **`patch.py` is standalone on purpose**: it runs as the hook in place from the main checkout and keeps its config in `~/.local/share/claude-input-cap/`. `install.py` and `uninstall.py` import it for its paths and functions, and `uninstall.py` imports
  `strip_ours`, `write_settings` and friends from `install`.
- **`MARKER = "claude-input-cap"`** or the `/tools/input-cap/` path must appear in the hook command; `strip_ours` finds our hook by either.
- **Real installs refuse a linked worktree** (`refuse_linked_worktree`), in all seven tools: the hook tools because their hooks point into the checkout, the two extension tools so the installed extension is the merged one, browser so the installed server entry is the merged one; `--dry-run` still works.
- **Both input layers are capped together.** The input is a `contenteditable` (`messageInput_<hash>`)
  under a mirror that draws the coloured text (`mentionMirror_<hash>`). The class names are read from each
  build's CSS, and a build missing either is left alone and reported once as unsupported.
- **The value is validated** (`SAFE_VALUE`) before it is written into CSS, so it cannot close the rule.
- In hook mode `patch.py` prints only a JSON `systemMessage`, only on a change, and never exits non-zero.

## weekly-warning

Shows Claude Code's weekly usage-limit warning only from a threshold (default 95%) instead of the stock
70%, by rewriting one gate in each native binary under `~/.local/share/claude/versions/`, and re-applies
it from a `SessionStart` hook because updates bring unpatched binaries and Claude Code restores a
modified one when it switches versions.

### Commands (run from `weekly-warning/`)

```bash
python3 patch.py --check            # read-only: each version is patched, stale or unsupported
python3 install.py --dry-run        # option: --threshold <percent>
python3 uninstall.py --dry-run
```

`install.py` and `uninstall.py` without `--dry-run` change the real `~/.claude/settings.json` (backed up
first) and the installed Claude Code binaries.

### Invariants

- **The edit is the same length.** The binary carries its JavaScript as text inside a compiled layout,
  so the patched gate is padded with spaces to the stock gate's length, and a threshold that would not
  fit leaves that version unsupported. `remove` rebuilds the stock gate from the captured names, byte
  for byte.
- **The gate is matched by shape, exactly once** (`STOCK_RE`, `PATCHED_RE`): minified names change per
  version. Zero or several matches leave the version alone, reported once through `warned.txt`.
- **Writes go to a copy renamed over the original**, so running sessions keep their binary and a
  failed write leaves the stock file. Files are read through `mmap`, never whole: a binary is ~340 MB.
- **`seen.json` skips versions already handled** by size and mtime, so a quiet session start reads
  nothing.
- **`MARKER = "claude-weekly-warning"`** or the `/tools/weekly-warning/` path must appear in the hook
  command; `strip_ours` finds our hook by either.
- In hook mode `patch.py` prints only a JSON `systemMessage`, only on a change, and never exits non-zero.

## group-right

Keeps the Claude Code editor group as the rightmost editor group, through a helper VS Code extension
(`epichilfire3.claude-group-right`). No hooks, nothing in `~/.claude/settings.json`.

### Commands (run from `group-right/`)

```bash
python3 install.py --dry-run
python3 install.py                  # refuses a linked worktree; reload the editor windows afterwards
python3 uninstall.py --dry-run
```

`install.py` packs `extension/` with `build_vsix` from `skills/setup-skills/shared/vscode_ext.py`,
installs it with `--install-extension <vsix> --force` through each editor server's own CLI (every
editor in `EDITOR_SERVERS` with a CLI and the Claude Code extension), and writes
`~/.local/share/claude-group-right/config.json`, the installed marker.

## slash-enter

Makes the first Enter on a half-typed slash command in the Claude Code chat box complete its name, by
patching Claude Code's `webview/index.js` from a helper VS Code extension
(`epichilfire3.claude-slash-enter`) that re-applies the patch after Claude Code updates. No hooks.

### Commands (run from `slash-enter/`)

```bash
python3 install.py --dry-run
python3 install.py                  # refuses a linked worktree; reload the editor windows afterwards
python3 uninstall.py --dry-run
```

Installed the same way as `group-right`, marker `~/.local/share/claude-slash-enter/config.json`.

### Invariants

- **`patch.js` and `uninstall.py` share the backup name `index.js.slash-enter-orig`** (`BACKUP` in
  both). `patch.js` writes it beside `webview/index.js` before the first patch; `uninstall.py` copies
  it back over `index.js` and deletes it in every `anthropic.claude-code-*` folder of each editor
  server. The extension's `deactivate` restores nothing, so without that step an uninstall leaves the
  patch in place.

## status-board

A panel in VS Code's right sidebar listing what is blocked on the user across every Claude Code
session. `records.py` is both the recording hook and the one reader (`list`, `dismiss`).

### Commands (run from `status-board/`)

```bash
python3 install.py --dry-run
python3 install.py                  # refuses a linked worktree; reload the editor windows afterwards
python3 uninstall.py --dry-run
python3 records.py list             # the board as JSON
```

`install.py` and `uninstall.py` without `--dry-run` change the real `~/.claude/settings.json` (backed up
first) and the editor's WSL server. `uninstall.py` also deletes the records.

### Invariants

- **`records.py` is standalone on purpose**: it runs as the hook in place from the main checkout.
- **The panel and `/whats-left` read only through `records.py list`**, found by the `reader` entry of
  `~/.local/share/claude-status-board/config.json`.
- **A hook failure never reaches the session**: hook mode catches everything and the command ends in
  `|| true`.
- **`MARKER = "/tools/status-board/"`** must appear in the hook command; `strip_ours` finds our hook by it.
- Records are mode 0600 in a 0700 folder, and nothing is sent off the machine.

## browser

Registers `chrome-devtools-mcp`, at the pinned `PACKAGE_VERSION`, as the user-scope MCP server
`chrome-devtools`, pointed at the Windows browser's profile folder. No hooks, nothing in
`~/.claude/settings.json`.

### Commands (run from `browser/`)

```bash
python3 install.py --dry-run        # options: --browser chrome|edge|brave, --decline
python3 install.py                  # refuses a linked worktree
python3 uninstall.py --dry-run
```

`install.py` and `uninstall.py` without `--dry-run` change the user-scope MCP servers through the
`claude` CLI.

### Invariants

- **The server entry is static.** The profile path, the drive root and the launch form are resolved
  at install time.
- **The version is pinned**, never `@latest`: the server attaches to a signed-in browser.
- **The browser is never started, closed or restarted**, and the debugging check is a TCP connect,
  since a DevTools handshake would raise the browser's Allow prompt.
- **Only an entry that runs `chrome-devtools-mcp` is replaced**, and a hand-made one is kept as
  `replaced` in the config for uninstall.
- `skills/setup-skills/setup.py` reads `~/.local/share/claude-browser/` (`config.json`, `declined`),
  and `uninstall.py` imports from `install`.
