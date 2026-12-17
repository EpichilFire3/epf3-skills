# claude-input-cap

Part of the [epf3 tools](../README.md).

Caps the height of the chat input in the [Claude Code](https://claude.com/claude-code) VS Code extension,
so a long multi-line draft scrolls inside the box instead of growing over the conversation you are
trying to read.

```
 before                              after
 +---------------------------+       +---------------------------+
 | Claude's reply ...        |       | Claude's reply ...        |
 |                           |       | ... still readable ...    |
 +---------------------------+       | ...                       |
 | your draft, line 1        |       +---------------------------+
 | line 2                    |       | your draft, line 6      ^ |
 | ...                       |       | ...                     # |
 | line 8                    |       | line 10                 v |
 +---------------------------+       +---------------------------+
```

## How it works

The extension has no setting for this. Stock builds cap the input at a fixed `200px`. This tool appends
one marked rule to the extension's `webview/index.css`, lowering that cap (default
`min(120px, 25vh)`, about five lines, and never more than a quarter of the panel). The input already
scrolls past its cap, so nothing else changes.

An extension update installs a new, unpatched folder. So `install.py` also wires `patch.py`, run in place from the tools folder, as a Claude
Code `SessionStart` hook: every session start re-applies the cap to any build that lacks it, and says
so with a one-line notice asking you to reload the window. When nothing changed it prints nothing.

If a future Claude Code build renames the input's classes, the hook leaves that build alone and says
once that the layout changed.

## Install

```bash
git clone https://github.com/EpichilFire3/epf3-skills.git
cd epf3-skills/tools/input-cap
python3 install.py --dry-run          # show what would change
python3 install.py                    # option: --max-height '<css length>', e.g. 8em, 30vh, min(150px, 30vh)
```

Then reload each editor window (Developer: Reload Window). Rerun `install.py` with a new `--max-height`
to change the height.

Covers the Claude Code extension in WSL editor servers (`~/.vscode-server`, `-insiders`,
`~/.cursor-server`, `~/.windsurf-server`) and native Linux installs (`~/.vscode`, `~/.cursor`, ...).

## Check and uninstall

```bash
python3 patch.py --check              # each build: capped, stale or unsupported
python3 uninstall.py --dry-run
python3 uninstall.py                  # strips the rule, removes the hook, deletes the install dir
```

## What it changes

- `~/.local/share/claude-input-cap/`: `config.json` (`max_height`); a `patch.py` copied by an older install is deleted.
- `~/.claude/settings.json`: one `SessionStart` hook (backed up first). It runs `patch.py` in place from the
  `tools/input-cap/` folder of the main checkout, and is found again by the old `claude-input-cap`
  identifier or its tools-folder location; other hooks are left alone.
- `<editor>/extensions/anthropic.claude-code-*/webview/index.css`: one block between
  `/* claude-input-cap:begin */` and `/* claude-input-cap:end */`, removed byte-exact on uninstall.
