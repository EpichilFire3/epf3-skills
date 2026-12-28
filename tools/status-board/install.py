#!/usr/bin/env python3
"""Install claude-status-board. Safe to rerun (idempotent).

  python3 install.py [--dry-run]

Wires the recording hook (records.py, run in place from this folder) into ~/.claude/settings.json
for every session on the machine, installs the board's VS Code extension into every editor server
in WSL that has Claude Code, and writes ~/.local/share/claude-status-board/config.json, the file
that marks the tool installed. A real install from a linked worktree is refused.
"""
import argparse
import datetime
import json
import os
import shlex
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from settings_file import load_json, strip_hooks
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


def refuse_linked_worktree() -> None:
    dirs = subprocess.run(["git", "-C", HERE, "rev-parse", "--git-dir", "--git-common-dir"],
                          capture_output=True, text=True).stdout.splitlines()
    if len(dirs) == 2 and len({os.path.realpath(os.path.join(HERE, d)) for d in dirs}) == 2:
        sys.exit("Refusing to install from a linked worktree: the hooks would point at a folder that "
                 "later disappears. Run the installer from the main checkout (or use --dry-run).")


def load_settings() -> dict:
    try:
        return load_json(CLAUDE_SETTINGS, {}, strict=True)
    except (OSError, ValueError) as error:
        sys.exit(f"Cannot read {CLAUDE_SETTINGS} ({error}); fix it and rerun.")


def strip_ours(settings: dict) -> dict:
    return strip_hooks(settings, lambda h: MARKER in h.get("command", ""))


def write_settings(settings: dict, dry: bool) -> None:
    if dry:
        return
    if os.path.exists(CLAUDE_SETTINGS):
        backup = f"{CLAUDE_SETTINGS}.bak-{datetime.datetime.now():%Y%m%d-%H%M%S}"
        shutil.copy2(CLAUDE_SETTINGS, backup)
        print(f"  backup: {backup}")
    os.makedirs(os.path.dirname(CLAUDE_SETTINGS), exist_ok=True)
    tmp = CLAUDE_SETTINGS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")
    os.replace(tmp, CLAUDE_SETTINGS)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    if not dry:
        refuse_linked_worktree()
    settings = strip_ours(load_settings())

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
    write_settings(settings, dry)

    step(f"write {CONFIG_PATH}", dry)
    if not dry:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"reader": RECORDER}, f, indent=2)
            f.write("\n")

    print("Dry run only; nothing changed." if dry else "Done. Reload each editor window (Developer: Reload Window) so the board appears.")


if __name__ == "__main__":
    main()
