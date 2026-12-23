#!/usr/bin/env python3
"""Remove everything install.py added.

  python3 uninstall.py [--dry-run]

Uninstalls the extension from every editor server in WSL and deletes ~/.local/share/claude-group-right/.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from install import DATA_DIR, EXT_ID, HOME
from vscode_ext import EDITOR_SERVERS, editor_server_cli


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    tag = "[dry-run] " if dry else ""

    for ed in EDITOR_SERVERS:
        cli = editor_server_cli(os.path.join(HOME, ed["server"]))
        if cli:
            print(f"{tag}uninstall {EXT_ID} from {ed['name']}")
            if not dry:
                subprocess.run([cli, "--uninstall-extension", EXT_ID], capture_output=True, text=True)

    print(f"{tag}delete {DATA_DIR}")
    if not dry:
        shutil.rmtree(DATA_DIR, ignore_errors=True)

    print("Dry run only; nothing changed." if dry else "Uninstalled. Reload editor windows to unload the extension.")


if __name__ == "__main__":
    main()
