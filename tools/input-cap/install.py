#!/usr/bin/env python3
"""Install claude-input-cap. Safe to rerun (idempotent); rerun to change the height.

  python3 install.py [--dry-run] [--max-height CSS]

  --max-height  CSS max-height for the chat input (default: min(120px, 25vh), about five lines)
  --dry-run     print what would change, change nothing

Copies patch.py to ~/.local/share/claude-input-cap/, caps the input in every Claude Code build found
now, and wires patch.py as a SessionStart hook in ~/.claude/settings.json so builds installed by
later extension updates are capped too.
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch

CLAUDE_SETTINGS = os.path.join(patch.HOME, ".claude", "settings.json")
HOOK_PATH = os.path.join(patch.INSTALL_DIR, "patch.py")
MARKER = "claude-input-cap"  # substring that identifies our hook command in settings.json
HOOK_CMD = f"python3 {HOOK_PATH} 2>/dev/null || true"
assert MARKER in HOOK_CMD


def step(msg: str, dry: bool) -> None:
    print(("[dry-run] " if dry else "") + msg)


def load_settings() -> dict:
    if not os.path.exists(CLAUDE_SETTINGS):
        return {}
    try:
        with open(CLAUDE_SETTINGS, encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        sys.exit(f"{CLAUDE_SETTINGS} is not valid JSON; fix it and rerun.")


def strip_ours(settings: dict) -> dict:
    hooks = settings.get("hooks", {})
    for event in list(hooks):
        groups = []
        for g in hooks[event]:
            kept = [h for h in g.get("hooks", []) if MARKER not in h.get("command", "")]
            if kept:
                groups.append({**g, "hooks": kept})
        if groups:
            hooks[event] = groups
        else:
            del hooks[event]
    if not hooks:
        settings.pop("hooks", None)
    return settings


def wire_hook(settings: dict) -> dict:
    settings = strip_ours(settings)
    group = {"hooks": [{"type": "command", "command": HOOK_CMD, "timeout": 15}]}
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
    ap.add_argument("--max-height", default=None)
    args = ap.parse_args()
    dry = args.dry_run

    value = args.max_height if args.max_height is not None else patch.configured_max_height()
    if not patch.valid_max_height(value):
        sys.exit(f"--max-height {value!r} is not a plain CSS length (letters, digits, . % ( ) + - * / , and spaces).")
    settings = load_settings()

    # 1. installed hook script + config
    step(f"copy patch.py -> {HOOK_PATH}", dry)
    step(f"write config -> {patch.CONFIG_PATH}: max_height = {value}", dry)
    if not dry:
        os.makedirs(patch.INSTALL_DIR, exist_ok=True)
        shutil.copy2(os.path.join(HERE, "patch.py"), HOOK_PATH)
        os.chmod(HOOK_PATH, 0o755)
        with open(patch.CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"max_height": value}, f, indent=2)
            f.write("\n")

    # 2. cap every build installed now
    files = patch.css_files()
    if not files:
        print("No Claude Code extension found; the hook will cap it once it is installed.")
    changed = False
    for path in files:
        label = patch.build_label(path)
        if dry:
            st = patch.state(path, value)
            step(f"{'leave' if st == 'capped' else 'cap'} {label} ({st})", dry)
            continue
        result = patch.apply(path, value)
        changed |= result == "patched"
        print(f"{result:<11} {label}")

    # 3. SessionStart hook, so builds from later updates are capped too
    step(f"wire SessionStart hook in {CLAUDE_SETTINGS}", dry)
    write_settings(wire_hook(settings), dry)

    print()
    print("Dry run only; nothing changed." if dry else "Done.")
    if changed:
        print("Reload each editor window (Developer: Reload Window) to see the new input height.")
    print("Check anytime with: python3 patch.py --check")


if __name__ == "__main__":
    main()
