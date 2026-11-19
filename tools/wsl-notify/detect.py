#!/usr/bin/env python3
"""Detect the WSL / Windows / editor environment and report what claude-wsl-notify can do here.

  python3 detect.py          human-readable report (also the "doctor" after install)
  python3 detect.py --json   machine-readable, used by install.py

Read-only: changes nothing.
"""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "skills", "setup-skills", "shared"))
from _common import (AUMID, CLAUDE_SETTINGS, EDITORS, EXT_ID, HOME, HOOK_PATH, claude_extension_dir,
                     editor_server_cli, is_ours, powershell_json, wslpath)
from settings_file import load_json

OK, WARN, FAIL = "ok", "warn", "fail"

PS_PROBE = r"""
$pkg = Get-AppxPackage -Name Claude -ErrorAction SilentlyContinue | Select -First 1
$aumid = Get-ItemProperty "HKCU:\SOFTWARE\Classes\AppUserModelId\__AUMID__" -ErrorAction SilentlyContinue
$push = Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\PushNotifications' -ErrorAction SilentlyContinue
[pscustomobject]@{
  ps_version    = $PSVersionTable.PSVersion.ToString()
  userprofile   = $env:USERPROFILE
  localappdata  = $env:LOCALAPPDATA
  appdata       = $env:APPDATA
  claude_pkg    = if ($pkg) { $pkg.InstallLocation } else { $null }
  aumid_name    = if ($aumid) { $aumid.DisplayName } else { $null }
  aumid_icon    = if ($aumid) { $aumid.IconUri } else { $null }
  toast_enabled = if ($push -and $push.PSObject.Properties['ToastEnabled']) { [int]$push.ToastEnabled } else { 1 }
}
""".replace("__AUMID__", AUMID)

# Strings the helper depends on inside the Claude Code extension bundle (an internal, undocumented API).
CLAUDE_EXT_CANARIES = ['"claude-vscode.editor.open"', "honor-preferred-location", "activateInSidebar"]


def check(results, name, status, detail):
    results.append({"name": name, "status": status, "detail": detail})


def detect() -> dict:
    results, env = [], {}

    # --- WSL --------------------------------------------------------------
    try:
        version = open("/proc/version").read()
    except OSError:
        version = ""
    is_wsl = "microsoft" in version.lower()
    env["distro"] = os.environ.get("WSL_DISTRO_NAME", "")
    check(results, "WSL", OK if is_wsl else FAIL,
          f"distro {env['distro'] or '?'}" if is_wsl else "not running under WSL")
    check(results, "python3", OK if sys.version_info >= (3, 8) else FAIL, sys.version.split()[0])

    # --- Windows side -----------------------------------------------------
    ps_path = shutil.which("powershell.exe")
    probe = powershell_json(PS_PROBE) if ps_path else None
    if not probe:
        check(results, "powershell.exe", FAIL,
              "not reachable from WSL (Windows interop off, or not on PATH)" if not ps_path else "probe failed")
        return {"env": env, "checks": results, "editors": []}
    env.update(probe)
    check(results, "powershell.exe", OK, f"PowerShell {probe['ps_version']} at {ps_path}")
    check(results, "Windows user", OK, probe["userprofile"])
    check(results, "Windows notifications", OK if probe["toast_enabled"] else FAIL,
          "enabled" if probe["toast_enabled"] else "turned off in Settings > System > Notifications")

    icon_src = ""
    if probe["claude_pkg"]:
        cand = probe["claude_pkg"] + r"\assets\Square44x44Logo.targetsize-256_altform-unplated.png"
        icon_src = cand if os.path.exists(wslpath(cand)) else ""
    env["claude_icon_src"] = icon_src
    check(results, "Claude Desktop icon", OK if icon_src else WARN,
          icon_src or "Claude Desktop (MSIX) not found; toasts will use a generic icon")

    if probe["aumid_name"]:
        check(results, "Toast identity", OK, f"{AUMID} -> \"{probe['aumid_name']}\" icon {probe['aumid_icon'] or 'none'}")
    else:
        check(results, "Toast identity", WARN, f"{AUMID} not registered yet (install.py does it)")

    # --- Editors ----------------------------------------------------------
    editors = []
    for ed in EDITORS:
        server = os.path.join(HOME, ed["server"])
        if not os.path.isdir(server):
            continue
        claude_dir = claude_extension_dir(server)
        cli = editor_server_cli(server)
        helper = any(n.startswith(EXT_ID + "-") for n in os.listdir(os.path.join(server, "extensions"))) \
            if os.path.isdir(os.path.join(server, "extensions")) else False
        info = {**ed, "server_dir": server, "server_cli": cli, "claude_ext": claude_dir, "helper_installed": helper}

        if claude_dir:
            try:
                bundle = open(os.path.join(claude_dir, "extension.js"), encoding="utf-8").read()
                missing = [c for c in CLAUDE_EXT_CANARIES if c not in bundle]
            except OSError:
                missing = CLAUDE_EXT_CANARIES
            info["click_to_session"] = not missing
            check(results, f"{ed['name']}: Claude extension", OK if not missing else WARN,
                  os.path.basename(claude_dir) + ("" if not missing else
                  f"; internal API changed ({', '.join(missing)} missing): click falls back to raising the window only"))
        else:
            info["click_to_session"] = False
            check(results, f"{ed['name']}: Claude extension", WARN, "not installed in this editor's WSL server")

        check(results, f"{ed['name']}: server CLI", OK if cli else WARN,
              cli or "no <server>/bin/*/bin/*-server; open a WSL window in this editor once, then rerun")
        check(results, f"{ed['name']}: helper extension", OK if helper else WARN,
              "installed" if helper else "not installed (install.py does it)")

        settings_win = os.path.join(probe["appdata"] or "", ed["settings"]) if probe.get("appdata") else ""
        user_settings = load_json(wslpath(settings_win), {}) if settings_win else {}
        title = (user_settings or {}).get("window.title") if isinstance(user_settings, dict) else None
        if title and "${rootName}" not in title and "${rootNameShort}" not in title:
            check(results, f"{ed['name']}: window.title", WARN,
                  f"custom title {title!r} has no ${{rootName}}; clicking cannot find the window to raise")
        editors.append(info)
    if not editors:
        check(results, "Editors", WARN, "no VS Code-family WSL server found; toasts work, clicking just dismisses")

    # --- Claude Code settings ----------------------------------------------
    settings = load_json(CLAUDE_SETTINGS, None)
    if settings is None and os.path.exists(CLAUDE_SETTINGS):
        check(results, "~/.claude/settings.json", FAIL, "exists but is not valid JSON; fix it before installing")
    else:
        ours = [h["command"] for groups in (settings or {}).get("hooks", {}).values() for g in groups
                for h in g.get("hooks", []) if is_ours(h.get("command", ""))]
        check(results, "Claude Code hooks", OK if ours else WARN,
              f"{len(ours)} claude-wsl-notify hook(s) wired" if ours else "not wired yet (install.py does it)")
        others = [h.get("command", "") for groups in (settings or {}).get("hooks", {}).values() for g in groups
                  for h in g.get("hooks", []) if re.search(r"toast|notif", h.get("command", ""), re.I)
                  and not is_ours(h.get("command", ""))]
        if others:
            check(results, "Other notification hooks", WARN,
                  "possible duplicates: " + "; ".join(others) + " (remove them to avoid double toasts)")
    check(results, "Hook script", OK if os.path.exists(HOOK_PATH) else WARN,
          f"runs in place from {HOOK_PATH}" if os.path.exists(HOOK_PATH) else f"missing: {HOOK_PATH}")

    return {"env": env, "checks": results, "editors": editors}


def main() -> None:
    report = detect()
    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
        return
    mark = {OK: " ok ", WARN: "warn", FAIL: "FAIL"}
    for c in report["checks"]:
        print(f"[{mark[c['status']]}] {c['name']}: {c['detail']}")
    fails = [c for c in report["checks"] if c["status"] == FAIL]
    print("\n" + ("Cannot install: fix the FAIL lines above." if fails else "Ready."))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
