#!/usr/bin/env python3
"""Install claude-weekly-warning. Safe to rerun (idempotent); rerun to change the threshold.

  python3 install.py [--dry-run] [--threshold PERCENT]

  --threshold  weekly utilization, in percent (1-99), from which the warning shows (default: 95)
  --dry-run    print what would change, change nothing

Patches every native Claude Code version found now, and wires patch.py, run in place from this
folder, as a SessionStart hook in ~/.claude/settings.json so versions installed or replaced later
are patched too. A real install from a linked worktree is refused.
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
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
import patch
from settings_file import load_json, strip_hooks

CLAUDE_SETTINGS = os.path.join(patch.HOME, ".claude", "settings.json")
HOOK_PATH = os.path.join(HERE, "patch.py")
MARKER = "claude-weekly-warning"  # substring that identifies our hook command in settings.json
TOOL_DIR_MARKER = "/tools/weekly-warning/"  # and a hook command that runs from the tools folder
HOOK_CMD = f"python3 {shlex.quote(HOOK_PATH)} 2>/dev/null || true"


def step(msg: str, dry: bool) -> None:
    print(("[dry-run] " if dry else "") + msg)


def load_settings() -> dict:
    try:
        return load_json(CLAUDE_SETTINGS, {}, strict=True)
    except ValueError:
        sys.exit(f"{CLAUDE_SETTINGS} is not valid JSON; fix it and rerun.")


def strip_ours(settings: dict) -> dict:
    return strip_hooks(settings, lambda h: MARKER in h.get("command", "") or TOOL_DIR_MARKER in h.get("command", ""))


def refuse_linked_worktree() -> None:
    """Hooks wired to a linked worktree would dangle once its branch is merged and cleaned up."""
    dirs = subprocess.run(["git", "-C", HERE, "rev-parse", "--git-dir", "--git-common-dir"],
                          capture_output=True, text=True).stdout.splitlines()
    if len(dirs) == 2 and len({os.path.realpath(os.path.join(HERE, d)) for d in dirs}) == 2:
        sys.exit("Refusing to install from a linked worktree: the hooks would point at a folder that "
                 "later disappears. Run the installer from the main checkout (or use --dry-run).")


def wire_hook(settings: dict) -> dict:
    settings = strip_ours(settings)
    # Patching copies a ~340 MB binary, which can be slow on a machine short of memory.
    group = {"hooks": [{"type": "command", "command": HOOK_CMD, "timeout": 120}]}
    settings.setdefault("hooks", {}).setdefault("SessionStart", []).append(group)
    return settings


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
    ap.add_argument("--threshold", type=int, default=None)
    args = ap.parse_args()
    dry = args.dry_run
    if not dry:
        refuse_linked_worktree()

    threshold = args.threshold if args.threshold is not None else patch.configured_threshold()
    if not patch.valid_threshold(threshold):
        sys.exit(f"--threshold {threshold} must be a whole percent from 1 to 99.")
    settings = load_settings()

    step(f"hook runs {HOOK_PATH} in place", dry)
    step(f"write config -> {patch.CONFIG_PATH}: threshold = {threshold}", dry)
    if not dry:
        os.makedirs(patch.INSTALL_DIR, exist_ok=True)
        with open(patch.CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"threshold": threshold}, f, indent=2)
            f.write("\n")

    # 2. patch every version installed now
    files = patch.binaries()
    if not files:
        print(f"No native Claude Code found in {patch.VERSIONS_DIR}; the hook will patch it once installed.")
    changed = False
    for path in files:
        label = os.path.basename(path)
        if dry:
            st = patch.state(path, threshold)
            step(f"{'leave' if st != 'stale' else 'patch'} {label} ({st})", dry)
            continue
        result = patch.apply(path, threshold)
        changed |= result == "patched"
        print(f"{result:<11} {label}")

    # 3. SessionStart hook, so versions from later updates are patched too
    step(f"wire SessionStart hook in {CLAUDE_SETTINGS}", dry)
    write_settings(wire_hook(settings), dry)

    print()
    print("Dry run only; nothing changed." if dry else "Done.")
    if changed:
        print("Sessions started from now on show the weekly warning only from "
              f"{threshold}%; running sessions keep the old behaviour until restarted.")
    print("Check anytime with: python3 patch.py --check")


if __name__ == "__main__":
    main()
