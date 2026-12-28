#!/usr/bin/env python3
"""Install claude-status-board. Safe to rerun (idempotent).

  python3 install.py [--dry-run]

Wires the recording hook (records.py, run in place from this folder) into ~/.claude/settings.json
for every session on the machine, installs the board's VS Code extension into every editor server
in WSL that has Claude Code, and writes ~/.local/share/claude-status-board/config.json, the file
that marks the tool installed. A real install from a linked worktree is refused.
"""
import argparse
import json
import os
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from settings_file import load_settings, refuse_linked_worktree, strip_hooks, write_settings
from vscode_ext import eligible_editors, install_into_editors

HOME = os.path.expanduser("~")
EXT_ID = "epichilfire3.claude-status-board"
DATA_DIR = os.path.join(HOME, ".local", "share", "claude-status-board")
STATE_DIR = os.path.join(HOME, ".local", "state", "claude-status-board")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
CLAUDE_SETTINGS = os.path.join(HOME, ".claude", "settings.json")
RECORDER = os.path.join(HERE, "records.py")
MARKER = "/tools/status-board/"
EVENTS = ("SessionStart", "UserPromptSubmit", "PermissionRequest", "PostToolBatch", "Stop")


def step(msg: str, dry: bool) -> None:
    print(("[dry-run] " if dry else "") + msg)


def strip_ours(settings: dict) -> dict:
    return strip_hooks(settings, lambda h: MARKER in h.get("command", ""))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    if not dry:
        refuse_linked_worktree(HERE)
    settings = strip_ours(load_settings(CLAUDE_SETTINGS))

    targets = eligible_editors(HOME)
    if targets:
        installed = install_into_editors(os.path.join(HERE, "extension"), EXT_ID, targets, dry,
                                         lambda msg: step(msg, dry))
        if not dry and not installed:
            sys.exit("The extension was not installed into any editor.")
    else:
        sys.exit("No editor with Claude Code found in WSL; nothing installed.")

    command = f"python3 {shlex.quote(RECORDER)} 2>/dev/null || true"
    hooks = settings.setdefault("hooks", {})
    for event in EVENTS:
        # Not async: two events of one turn must be recorded in the order they happen.
        hooks.setdefault(event, []).append({"hooks": [{"type": "command", "command": command, "timeout": 10}]})
    step(f"wire hooks in {CLAUDE_SETTINGS}: {', '.join(EVENTS)}", dry)
    write_settings(CLAUDE_SETTINGS, settings, dry)

    step(f"write {CONFIG_PATH}", dry)
    if not dry:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"reader": RECORDER}, f, indent=2)
            f.write("\n")

    print("Dry run only; nothing changed." if dry else "Done. Reload each editor window (Developer: Reload Window) so the board appears.")


if __name__ == "__main__":
    main()
