"""Shared helpers for detect.py, install.py and uninstall.py (not used by the hook)."""
import base64
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills", "setup-skills", "shared"))
from vscode_ext import EDITOR_SERVERS  # noqa: E402  the shared folder joins the path on the line above

HOME = os.path.expanduser("~")
INSTALL_DIR = os.path.join(HOME, ".local", "share", "claude-wsl-notify")
STATE_DIR = os.path.join(HOME, ".local", "state", "claude-wsl-notify")
CONFIG_PATH = os.path.join(INSTALL_DIR, "config.json")
HOOK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hook", "notify.py")
COPIED_HOOK_PATH = os.path.join(INSTALL_DIR, "notify.py")  # where earlier installs copied the hook
CLAUDE_SETTINGS = os.path.join(HOME, ".claude", "settings.json")

AUMID = "ClaudeCode.Notify"
EXT_PUBLISHER = "epichilfire3"
EXT_NAME = "claude-session-focus"
EXT_ID = f"{EXT_PUBLISHER}.{EXT_NAME}"
MARKER = "claude-wsl-notify"  # substring that identifies a copied-script hook command in settings.json
TOOL_DIR_MARKER = "/tools/wsl-notify/"  # and a hook command that runs from the tools folder


def is_ours(command: str) -> bool:
    """True for a hook command this tool wired: the old copied-script identifier or the tools folder."""
    return MARKER in command or TOOL_DIR_MARKER in command


# scheme = URI scheme the Windows app registers; settings = its settings.json under %APPDATA%.
_EDITOR_WINDOWS = {
    "VS Code": {"scheme": "vscode", "settings": r"Code\User\settings.json"},
    "VS Code Insiders": {"scheme": "vscode-insiders", "settings": r"Code - Insiders\User\settings.json"},
    "Cursor": {"scheme": "cursor", "settings": r"Cursor\User\settings.json"},
    "Windsurf": {"scheme": "windsurf", "settings": r"Windsurf\User\settings.json"},
}
EDITORS = [{**ed, **_EDITOR_WINDOWS[ed["name"]]} for ed in EDITOR_SERVERS]

DEFAULT_CONFIG = {
    "events": {"input": True, "stop": False},
    "sound": True,
    "debounce_seconds": 5,
    "clear_on_answer": True,
}


def powershell(script: str, timeout: int = 30) -> str:
    """Run a PowerShell script on the Windows side; returns stdout ('' if unavailable)."""
    enc = base64.b64encode(("$ProgressPreference='SilentlyContinue'\n" + script).encode("utf-16-le")).decode()
    try:
        out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                             capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.replace("\r", "")


def powershell_json(script: str):
    out = powershell("& {\n" + script + "\n} | ConvertTo-Json -Depth 4 -Compress")
    try:
        return json.loads(out.strip() or "null")
    except ValueError:
        return None


def wslpath(win_path: str) -> str:
    try:
        return subprocess.run(["wslpath", "-u", win_path], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""
