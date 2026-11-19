#!/usr/bin/env python3
"""Install claude-wsl-notify. Safe to rerun (idempotent); rerun after changing options.

  python3 install.py [--dry-run] [--stop | --no-stop] [--silent | --sound]

  --stop      also toast when Claude finishes a turn (off by default)
  --silent    toasts without sound
  --dry-run   print what would change, change nothing
"""
import argparse
import datetime
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "extension"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from _common import (AUMID, CLAUDE_SETTINGS, CONFIG_PATH, COPIED_HOOK_PATH, DEFAULT_CONFIG, HOOK_PATH, INSTALL_DIR, STATE_DIR, is_ours, powershell)
from settings_file import load_json, strip_hooks
import build_vsix
import detect

PS_REGISTER = r"""
$dst = Join-Path $env:LOCALAPPDATA 'ClaudeCodeNotify'
New-Item -ItemType Directory -Force $dst | Out-Null
$icon = Join-Path $dst 'claude.png'
$src = '__ICON_SRC__'
if ($src -and -not (Test-Path $icon)) { Copy-Item $src $icon -Force }
$key = 'HKCU:\SOFTWARE\Classes\AppUserModelId\__AUMID__'
New-Item -Path $key -Force | Out-Null
New-ItemProperty -Path $key -Name DisplayName -Value 'Claude Code' -PropertyType String -Force | Out-Null
if (Test-Path $icon) { New-ItemProperty -Path $key -Name IconUri -Value $icon -PropertyType String -Force | Out-Null }
'ok'
"""

HOOK_CMD = f"python3 {shlex.quote(HOOK_PATH)} 2>/dev/null || true"
WIRING = {  # event -> matcher (None = all)
    "Notification": None,
    "PreToolUse": "AskUserQuestion",
    "Stop": None,  # always wired; config.events.stop decides whether it toasts
    "UserPromptSubmit": None,  # clears this session's toast once you reply
    "PostToolUse": "AskUserQuestion",  # clears it once you answer a question
    "PostToolBatch": None,  # clears it once the agent that asked has its permission prompt answered
    "PermissionRequest": None,  # records which agent's prompt is pending; never prints a decision
}


def step(msg: str, dry: bool) -> None:
    print(("[dry-run] " if dry else "") + msg)


def strip_ours(settings: dict) -> dict:
    return strip_hooks(settings, lambda h: is_ours(h.get("command", "")))


def refuse_linked_worktree() -> None:
    """Hooks wired to a linked worktree would dangle once its branch is merged and cleaned up."""
    dirs = subprocess.run(["git", "-C", HERE, "rev-parse", "--git-dir", "--git-common-dir"],
                          capture_output=True, text=True).stdout.splitlines()
    if len(dirs) == 2 and len({os.path.realpath(os.path.join(HERE, d)) for d in dirs}) == 2:
        sys.exit("Refusing to install from a linked worktree: the hooks would point at a folder that "
                 "later disappears. Run the installer from the main checkout (or use --dry-run).")


def wire_hooks(settings: dict) -> dict:
    settings = strip_ours(settings)
    hooks = settings.setdefault("hooks", {})
    for event, matcher in WIRING.items():
        group = {"hooks": [{"type": "command", "command": HOOK_CMD, "async": True}]}
        if matcher:
            group = {"matcher": matcher, **group}
        hooks.setdefault(event, []).append(group)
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
    ap.add_argument("--stop", dest="stop", action="store_true", default=None)
    ap.add_argument("--no-stop", dest="stop", action="store_false")
    ap.add_argument("--silent", dest="sound", action="store_false", default=None)
    ap.add_argument("--sound", dest="sound", action="store_true")
    args = ap.parse_args()
    dry = args.dry_run
    if not dry:
        refuse_linked_worktree()

    report = detect.detect()
    fails = [c for c in report["checks"] if c["status"] == "fail"]
    if fails:
        for c in fails:
            print(f"FAIL {c['name']}: {c['detail']}")
        sys.exit("Cannot install; run `python3 detect.py` for the full report.")

    step(f"hooks run {HOOK_PATH} in place", dry)
    config = load_json(CONFIG_PATH) or json.loads(json.dumps(DEFAULT_CONFIG))
    if args.stop is not None:
        config["events"]["stop"] = args.stop
    if args.sound is not None:
        config["sound"] = args.sound
    step(f"write config -> {CONFIG_PATH}: {json.dumps(config)}", dry)
    if not dry:
        os.makedirs(INSTALL_DIR, exist_ok=True)
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
            f.write("\n")

    # 2. Windows toast identity
    icon_src = report["env"].get("claude_icon_src", "")
    step(f"register toast identity {AUMID} (\"Claude Code\", icon: {icon_src or 'generic'})", dry)
    if not dry:
        out = powershell(PS_REGISTER.replace("__AUMID__", AUMID).replace("__ICON_SRC__", icon_src.replace("'", "''")))
        if "ok" not in out:
            print("  warning: could not register the toast identity; toasts will not appear")

    # 3. helper extension, per editor that has Claude Code in its WSL server
    targets = [e for e in report["editors"] if e["claude_ext"] and e["server_cli"]]
    if not targets:
        print("No editor with Claude Code found in WSL; skipping the helper extension (toasts still work).")
    with tempfile.TemporaryDirectory() as tmp:
        vsix = build_vsix.build(tmp)
        for ed in targets:
            step(f"install helper extension into {ed['name']} ({ed['server_cli']})", dry)
            if not dry:
                res = subprocess.run([ed["server_cli"], "--install-extension", vsix, "--force"],
                                     capture_output=True, text=True)
                if res.returncode != 0:
                    print(f"  warning: install failed: {(res.stderr or res.stdout).strip()}")

    # 4. Claude Code hooks
    settings = load_json(CLAUDE_SETTINGS, {})
    if settings is None:
        sys.exit(f"{CLAUDE_SETTINGS} is not valid JSON; fix it and rerun.")
    step(f"wire hooks in {CLAUDE_SETTINGS}: " + ", ".join(f"{e}{'(' + m + ')' if m else ''}" for e, m in WIRING.items()), dry)
    write_settings(wire_hooks(settings), dry)

    if os.path.exists(COPIED_HOOK_PATH):
        step(f"delete the copied hook {COPIED_HOOK_PATH}", dry)
        if not dry:
            os.remove(COPIED_HOOK_PATH)

    others = [c for c in report["checks"] if c["name"] == "Other notification hooks"]
    print()
    if others:
        print("Note: " + others[0]["detail"])
    print("Done." if not dry else "Dry run only; nothing changed.")
    if targets and not dry:
        print("Reload each editor window (Developer: Reload Window) so the helper extension is active.")
    print("Check anytime with: python3 detect.py")


if __name__ == "__main__":
    main()
