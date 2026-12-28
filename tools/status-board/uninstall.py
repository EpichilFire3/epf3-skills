#!/usr/bin/env python3
"""Remove everything install.py added, and the records the hook wrote.

  python3 uninstall.py [--dry-run]
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from install import CLAUDE_SETTINGS, DATA_DIR, EXT_ID, HOME, STATE_DIR, strip_ours
from settings_file import load_settings, write_settings
from vscode_ext import uninstall_from_editors


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    tag = "[dry-run] " if dry else ""

    if os.path.exists(CLAUDE_SETTINGS):
        print(f"{tag}remove the hooks from {CLAUDE_SETTINGS}")
        write_settings(CLAUDE_SETTINGS, strip_ours(load_settings(CLAUDE_SETTINGS)), dry)

    uninstall_from_editors(EXT_ID, HOME, dry, lambda msg: print(tag + msg))

    for folder in (DATA_DIR, STATE_DIR):
        print(f"{tag}delete {folder}")
        if not dry:
            shutil.rmtree(folder, ignore_errors=True)

    print("Dry run only; nothing changed." if dry else "Uninstalled. Reload editor windows.")


if __name__ == "__main__":
    main()
