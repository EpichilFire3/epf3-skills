#!/usr/bin/env python3
"""Remove everything install.py added.

  python3 uninstall.py [--dry-run]

Restores the stock warning gate in every native Claude Code version, removes our SessionStart hook
from ~/.claude/settings.json (with a backup), and deletes ~/.local/share/claude-weekly-warning/.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch
from install import CLAUDE_SETTINGS, load_settings, strip_ours, write_settings


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    tag = "[dry-run] " if dry else ""

    for path in patch.list_binaries():
        gate = patch.find_gate(path)
        if gate is None or gate.kind != "patched":
            continue
        name = os.path.basename(path)
        if dry:
            print(f"{tag}restore the stock warning gate in {name}")
        elif patch.remove(path):
            print(f"restored the stock warning gate in {name}")
        else:
            print(f"could not restore the stock warning gate in {name}; left as it is")

    if os.path.exists(CLAUDE_SETTINGS):
        print(f"{tag}remove claude-weekly-warning hook from {CLAUDE_SETTINGS}")
        write_settings(strip_ours(load_settings()), dry)

    print(f"{tag}delete {patch.INSTALL_DIR}")
    if not dry:
        shutil.rmtree(patch.INSTALL_DIR, ignore_errors=True)

    print("Dry run only; nothing changed." if dry else
          "Uninstalled. New sessions show the stock weekly warning from 70% again.")


if __name__ == "__main__":
    main()
