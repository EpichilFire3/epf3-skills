#!/usr/bin/env python3
"""Install claude-slash-enter. Safe to rerun (idempotent).

  python3 install.py [--dry-run]

Packs extension/ into a .vsix and installs it into every editor server in WSL that has the Claude
Code extension (found by its own *-server CLI). The extension patches Claude Code's
webview/index.js when its window loads; uninstall.py restores the stock file.
Writes ~/.local/share/claude-slash-enter/config.json, the file that marks the tool installed. Changes no
hook and nothing in ~/.claude/settings.json. A real install from a linked worktree is refused.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from vscode_ext import eligible_editors, install_into_editors

HOME = os.path.expanduser("~")
EXT_ID = "epichilfire3.claude-slash-enter"
DATA_DIR = os.path.join(HOME, ".local", "share", "claude-slash-enter")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")


def step(msg: str, dry: bool) -> None:
    print(("[dry-run] " if dry else "") + msg)


def refuse_linked_worktree() -> None:
    dirs = subprocess.run(["git", "-C", HERE, "rev-parse", "--git-dir", "--git-common-dir"],
                          capture_output=True, text=True).stdout.splitlines()
    if len(dirs) == 2 and len({os.path.realpath(os.path.join(HERE, d)) for d in dirs}) == 2:
        sys.exit("Refusing to install from a linked worktree: the installed extension should be the merged one. "
                 "Run the installer from the main checkout (or use --dry-run).")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    if not dry:
        refuse_linked_worktree()

    targets = eligible_editors(HOME)
    if not targets:
        sys.exit("No editor with Claude Code found in WSL; nothing installed.")

    installed = install_into_editors(os.path.join(HERE, "extension"), EXT_ID, targets, dry,
                                     lambda msg: step(msg, dry))
    if not dry and not installed:
        sys.exit("The extension was not installed into any editor.")

    step(f"write {CONFIG_PATH}", dry)
    if not dry:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"extension": EXT_ID}, f, indent=2)
            f.write("\n")

    print("Dry run only; nothing changed." if dry else "Done. Reload each editor window (Developer: Reload Window) so the extension is active.")


if __name__ == "__main__":
    main()
