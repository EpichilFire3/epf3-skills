#!/usr/bin/env python3
"""Remove everything install.py added, and undo the patch.

  python3 uninstall.py [--dry-run]

Restores the stock webview/index.js in every Claude Code folder that still has the patch's backup,
uninstalls the extension from every editor server in WSL and deletes ~/.local/share/claude-slash-enter/.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from install import DATA_DIR, EXT_ID, HOME
from vscode_ext import EDITOR_SERVERS, editor_server_cli

# The same name extension/patch.js writes its backup under; change one, change both.
BACKUP = "index.js.slash-enter-orig"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    tag = "[dry-run] " if dry else ""

    for ed in EDITOR_SERVERS:
        server = os.path.join(HOME, ed["server"])
        # The extension's deactivate restores nothing, so the patch outlives it unless it is undone here.
        for backup in glob.glob(os.path.join(server, "extensions", "anthropic.claude-code-*", "webview", BACKUP)):
            target = os.path.join(os.path.dirname(backup), "index.js")
            print(f"{tag}restore stock {target}")
            if not dry:
                shutil.copyfile(backup, target)
                os.remove(backup)
        cli = editor_server_cli(server)
        if cli:
            print(f"{tag}uninstall {EXT_ID} from {ed['name']}")
            if not dry:
                subprocess.run([cli, "--uninstall-extension", EXT_ID], capture_output=True, text=True)

    print(f"{tag}delete {DATA_DIR}")
    if not dry:
        shutil.rmtree(DATA_DIR, ignore_errors=True)

    print("Dry run only; nothing changed." if dry else "Uninstalled. Reload editor windows to load the stock Claude Code.")


if __name__ == "__main__":
    main()
