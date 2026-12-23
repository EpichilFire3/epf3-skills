# claude-slash-enter

Part of the [epf3 tools](../README.md).

In the [Claude Code](https://claude.com/claude-code) VS Code chat box, a half-typed slash command
such as `/rev` followed by Enter runs the highlighted command at once. With this tool the first Enter
completes the command's name (`/review `) and a second Enter sends it. A command typed out in full, or
by one of its aliases, still runs on the first Enter.

## How it works

The extension has no setting for this. A small VS Code extension (Claude Slash Enter,
`epichilfire3.claude-slash-enter`) rewrites one condition in Claude Code's `webview/index.js`, found by
its shape because minified names change between versions. The stock file is kept first as
`webview/index.js.slash-enter-orig`. The extension re-applies the patch at startup and whenever
extensions change, so a Claude Code update is patched again, and offers a window reload when it did. If
an update changes the slash menu code so the patch no longer fits, it says so and leaves that build
alone.

The commands `Claude Slash Enter: Apply Patch Now` and `Claude Slash Enter: Restore Stock Claude Code`
do it by hand, and the setting `claudeSlashEnter.enabled` turns the automatic patching off.

## Install

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills/tools/slash-enter
python3 install.py --dry-run          # show what would change
python3 install.py
```

Then reload each editor window (Developer: Reload Window); the patch is applied when the extension
starts, and a second reload loads the patched chat box. It installs into every editor server in WSL
(`~/.vscode-server`, `-insiders`, `~/.cursor-server`, `~/.windsurf-server`) that has the Claude Code
extension.

## Uninstall

```bash
python3 uninstall.py --dry-run
python3 uninstall.py                  # restores stock Claude Code, removes the extension, deletes the data folder
```

Uninstalling the extension alone would leave the patch in place, so `uninstall.py` first copies each
`webview/index.js.slash-enter-orig` back over `webview/index.js` and deletes it.

## What it changes

- `~/.local/share/claude-slash-enter/config.json`: the marker that the tool is installed.
- The extension, in each editor server's `extensions` folder, installed and removed through that
  server's own CLI.
- `<editor server>/extensions/anthropic.claude-code-*/webview/index.js`, with the stock file saved as
  `index.js.slash-enter-orig` beside it, put back on uninstall.

No hooks, and nothing in `~/.claude/settings.json`.
