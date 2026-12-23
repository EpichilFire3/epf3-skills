#!/usr/bin/env python3
"""Remove everything install.py added.

  python3 uninstall.py [--dry-run]

Removes our hooks from ~/.claude/settings.json (with a backup), the helper extension from every
detected editor, the Windows toast identity and copied icon, and the install/state folders.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from _common import AUMID, CLAUDE_SETTINGS, EDITORS, EXT_ID, HOME, INSTALL_DIR, STATE_DIR, powershell
from settings_file import load_json
from vscode_ext import editor_server_cli
from install import strip_ours, write_settings

PS_UNREGISTER = r"""
Remove-Item -Path 'HKCU:\SOFTWARE\Classes\AppUserModelId\__AUMID__' -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path (Join-Path $env:LOCALAPPDATA 'ClaudeCodeNotify') -Recurse -Force -ErrorAction SilentlyContinue
'ok'
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    tag = "[dry-run] " if dry else ""

    settings = load_json(CLAUDE_SETTINGS)
    if settings is not None:
        print(f"{tag}remove claude-wsl-notify hooks from {CLAUDE_SETTINGS}")
        write_settings(strip_ours(settings), dry)

    for ed in EDITORS:
        cli = editor_server_cli(os.path.join(HOME, ed["server"]))
        if cli:
            print(f"{tag}uninstall helper extension from {ed['name']}")
            if not dry:
                subprocess.run([cli, "--uninstall-extension", EXT_ID], capture_output=True, text=True)

    print(f"{tag}remove Windows toast identity {AUMID} and copied icon")
    if not dry:
        powershell(PS_UNREGISTER.replace("__AUMID__", AUMID))

    for d in (INSTALL_DIR, STATE_DIR):
        print(f"{tag}delete {d}")
        if not dry:
            shutil.rmtree(d, ignore_errors=True)

    print("Dry run only; nothing changed." if dry else "Uninstalled. Reload editor windows to unload the helper.")


if __name__ == "__main__":
    main()
