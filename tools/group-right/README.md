# claude-group-right

Part of the [epf3 tools](../README.md).

Keeps the [Claude Code](https://claude.com/claude-code) editor group as the rightmost editor group in
VS Code. Open a file to the side, split the editor or close a group, and the group holding the Claude
Code chat moves back to the right edge, so the chat does not end up in the middle of your files.

## How it works

A small VS Code extension (Claude Group Right, `epichilfire3.claude-group-right`) watches the editor
groups. When groups open or close, or a Claude Code tab opens, it finds the group made mostly of Claude
Code tabs and moves it right with the built-in group commands, then restores your focus. It does
nothing while editors split downwards. Its command `Claude Group: Move to Right Edge` moves the group
once, and the setting `claudeGroupRight.enabled` turns the automatic move off.

## Install

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills/tools/group-right
python3 install.py --dry-run          # show what would change
python3 install.py
```

Then reload each editor window (Developer: Reload Window). It installs into every editor server in WSL
(`~/.vscode-server`, `-insiders`, `~/.cursor-server`, `~/.windsurf-server`) that has the Claude Code
extension. Rerun it to update the extension.

## Uninstall

```bash
python3 uninstall.py --dry-run
python3 uninstall.py
```

## What it changes

- `~/.local/share/claude-group-right/config.json`: the marker that the tool is installed.
- The extension, in each editor server's `extensions` folder, installed and removed through that
  server's own CLI.

No hooks, and nothing in `~/.claude/settings.json`.
