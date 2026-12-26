#!/usr/bin/env python3
"""Remove everything install.py added.

  python3 uninstall.py [--dry-run]

Removes the user-scope chrome-devtools server while it is still the one install.py wrote, puts back
the entry it replaced, and deletes ~/.local/share/claude-browser/.
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from install import CONFIG_PATH, DATA_DIR, SERVER_NAME, add_entry, claude_mcp, read_entry, step
from settings_file import load_json


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run

    saved = load_json(CONFIG_PATH) or {}
    replaced = saved.get("replaced")
    current = read_entry()
    if current is None or current == saved.get("server"):
        if current is not None:
            step(f"remove the user-scope {SERVER_NAME} server", dry)
            if not dry and not claude_mcp("remove", SERVER_NAME):
                sys.exit("The server entry could not be removed; nothing deleted.")
        if replaced:
            step(f"put back the {SERVER_NAME} entry the install replaced", dry)
            if not dry and not add_entry(replaced):
                sys.exit("The old entry could not be put back; run this again.")
    else:
        step(f"leave the user-scope {SERVER_NAME} server: it is not the one install.py wrote", dry)
        if replaced:
            print(f"The entry the install replaced was: {json.dumps(replaced)}")

    step(f"delete {DATA_DIR}", dry)
    if not dry:
        shutil.rmtree(DATA_DIR, ignore_errors=True)

    print("Dry run only; nothing changed." if dry else "Uninstalled. New Claude Code sessions no longer have it.")


if __name__ == "__main__":
    main()
