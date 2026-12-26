#!/usr/bin/env python3
"""Connect Claude Code to the browser already open on Windows. Safe to rerun (idempotent).

  python3 install.py [--browser chrome|edge|brave] [--dry-run]
  python3 install.py --decline

Registers the chrome-devtools MCP server at user scope through the `claude` CLI and writes
~/.local/share/claude-browser/config.json, the file that marks the tool installed. Works from WSL
and from native Windows. Never starts, closes or restarts a browser. --decline only records that
the browser is not wanted. A real install from a linked worktree is refused.
"""
import argparse
import base64
import json
import os
import shlex
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SETUP_SKILLS = os.path.join(HERE, "..", "..", "skills", "setup-skills")
sys.path.insert(0, os.path.join(SETUP_SKILLS, "shared"))
from settings_file import load_json
from skill_loader import load_hook

HOME = os.path.expanduser("~")
DATA_DIR = os.path.join(HOME, ".local", "share", "claude-browser")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
DECLINED_PATH = os.path.join(DATA_DIR, "declined")

SERVER_NAME = "chrome-devtools"
PACKAGE = "chrome-devtools-mcp"
# Pinned: the server attaches to a signed-in browser, so a new release is taken on purpose.
PACKAGE_VERSION = "1.17.0"

# name -> (user data folder under %LOCALAPPDATA%, prefix of the ProgId that opens https)
BROWSERS = {
    "chrome": (r"Google\Chrome\User Data", "ChromeHTML"),
    "edge": (r"Microsoft\Edge\User Data", "MSEdgeHTM"),
    "brave": (r"BraveSoftware\Brave-Browser\User Data", "BraveHTML"),
}

# A TCP connect only: a DevTools handshake would raise the browser's Allow prompt.
PROBE = r"""
$choice = 'HKCU:\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice'
$found = @{}
foreach ($b in @(__BROWSERS__)) {
    $dir = Join-Path $env:LOCALAPPDATA $b[1]
    $port = Join-Path $dir 'DevToolsActivePort'
    $debugging = $false
    if (Test-Path -LiteralPath $port) {
        $client = New-Object Net.Sockets.TcpClient
        try { $client.Connect('127.0.0.1', [int](Get-Content -LiteralPath $port -TotalCount 1)); $debugging = $true } catch {}
        $client.Close()
    }
    $found[$b[0]] = @{ profile = (Test-Path -LiteralPath $dir); debugging = $debugging }
}
@{
    localappdata = $env:LOCALAPPDATA
    drive = $env:SystemDrive
    node = [bool](Get-Command node -ErrorAction SilentlyContinue)
    progid = (Get-ItemProperty $choice -ErrorAction SilentlyContinue).ProgId
    browsers = $found
}
""".replace("__BROWSERS__", ", ".join(f"@('{name}', '{folder}')" for name, (folder, _) in BROWSERS.items()))


def step(msg: str, dry: bool) -> None:
    print(("[dry-run] " if dry else "") + msg)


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
        return subprocess.run(["wslpath", "-u", win_path], capture_output=True, text=True,
                              timeout=30).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def server_entry(profile: str, drive_root=None) -> dict:
    """The user-scope MCP server entry for the Windows user data folder `profile`. `drive_root` is
    the WSL path of the Windows system drive; None builds the native Windows entry."""
    npx = ["npx", "-y", f"{PACKAGE}@{PACKAGE_VERSION}", "--autoConnect", "--userDataDir", profile,
           "--no-usage-statistics", "--no-performance-crux"]
    if drive_root is None:
        return {"type": "stdio", "command": "cmd", "args": ["/c", *npx]}
    # cmd.exe cannot use a WSL folder as its working directory
    script = f"cd {shlex.quote(drive_root)} && exec " + shlex.join(["cmd.exe", "/c", *npx])
    return {"type": "stdio", "command": "bash", "args": ["-c", script]}


def read_entry():
    """The user-scope server of our name in Claude Code's config file, or None."""
    path = load_hook(SETUP_SKILLS, "setup-skills", "hooks", "guard-dispatch.py").get_config_path()
    return (load_json(path, strict=True) or {}).get("mcpServers", {}).get(SERVER_NAME)


def read_config():
    """The tool's config, or None when it is missing. One that cannot be read stops the run: it
    holds the only copy of a replaced hand-made entry."""
    try:
        return load_json(CONFIG_PATH, strict=True)
    except (OSError, ValueError) as e:
        sys.exit(f"{CONFIG_PATH} cannot be read ({e}); nothing changed. Fix it, then run this again.")


def claude_mcp(*args: str) -> bool:
    """One `claude mcp` command at user scope; False, with its output shown, when it fails."""
    claude = shutil.which("claude")
    if not claude:
        print("The `claude` command is not on the PATH.")
        return False
    try:
        res = subprocess.run([claude, "mcp", *args, "-s", "user"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(e)
        return False
    if res.returncode != 0:
        print((res.stdout + res.stderr).strip())
    return res.returncode == 0


def add_entry(entry: dict) -> bool:
    return claude_mcp("add-json", SERVER_NAME, json.dumps(entry))


def write_config(config) -> None:
    """None removes the file, so a failed install leaves the tool as it was."""
    if config is None:
        if os.path.exists(CONFIG_PATH):
            os.remove(CONFIG_PATH)
        return
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
        f.write("\n")


def refuse_linked_worktree() -> None:
    dirs = subprocess.run(["git", "-C", HERE, "rev-parse", "--git-dir", "--git-common-dir"],
                          capture_output=True, text=True).stdout.splitlines()
    if len(dirs) == 2 and len({os.path.realpath(os.path.join(HERE, d)) for d in dirs}) == 2:
        sys.exit("Refusing to install from a linked worktree: the installed server entry should be the merged one. "
                 "Run the installer from the main checkout (or use --dry-run).")


def choose_browser(wanted, probe: dict) -> str:
    """`wanted` (the flag, else the saved browser), else the Windows default browser."""
    progid = probe.get("progid") or ""
    name = wanted or next((n for n, (_, prefix) in BROWSERS.items() if progid.startswith(prefix)), None)
    if name not in BROWSERS:
        present = [n for n in BROWSERS if probe["browsers"][n]["profile"]]
        sys.exit("The Windows default browser is not one of " + ", ".join(BROWSERS) + " (Firefox is not supported). "
                 + (f"Choose one of those on this machine with --browser {'|'.join(present)}." if present
                    else "None of them has a profile folder on this machine."))
    if not probe["browsers"][name]["profile"]:
        sys.exit(f"{name} has no profile folder on Windows ({BROWSERS[name][0]} under %LOCALAPPDATA%). "
                 "Nothing changed.")
    return name


def connect(entry: dict, current, config: dict, saved) -> None:
    """Make the user-scope entry `entry`, putting `current` back when the add fails."""
    write_config(config)  # first, so a hand-made entry is on disk before it is removed
    if current is not None and not claude_mcp("remove", SERVER_NAME):
        write_config(saved)
        sys.exit("The old server entry could not be removed; nothing changed.")
    if add_entry(entry):
        return
    if current is not None and not add_entry(current):
        sys.exit(f"The add failed and the old entry could not be put back. It was: {json.dumps(current)}")
    write_config(saved)
    sys.exit("The server entry could not be added; Claude Code's config is as it was.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--browser", choices=list(BROWSERS))
    ap.add_argument("--decline", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    dry = args.dry_run

    if args.decline:
        if os.path.isfile(CONFIG_PATH):
            sys.exit("The browser is connected, so it cannot be declined; disconnect it with "
                     f"{os.path.join(HERE, 'uninstall.py')}. Nothing changed.")
        step(f"write {DECLINED_PATH}", dry)
        if not dry:
            os.makedirs(DATA_DIR, exist_ok=True)
            open(DECLINED_PATH, "w", encoding="utf-8").close()
        return
    if not dry:
        refuse_linked_worktree()

    native = os.name == "nt"
    if not native and not (shutil.which("powershell.exe") and shutil.which("wslpath")):
        sys.exit("This tool needs a Windows browser: run it in native Windows, or in WSL with powershell.exe "
                 "reachable. Nothing changed.")
    probe = powershell_json(PROBE)
    if not probe:
        sys.exit("PowerShell did not answer; nothing changed.")
    saved = read_config()
    name = choose_browser(args.browser or (saved or {}).get("browser"), probe)
    if not probe["node"]:
        sys.exit("Node.js is not on the Windows PATH. Install it on Windows and run this again. Nothing changed.")
    drive_root = None
    if not native:
        drive_root = wslpath(probe["drive"] + "\\")
        if not drive_root:
            sys.exit(f"wslpath could not place {probe['drive']} in WSL; nothing changed.")

    entry = server_entry(probe["localappdata"] + "\\" + BROWSERS[name][0], drive_root)
    current = read_entry()
    if current is not None and not any(PACKAGE in str(part) for part in
                                       [current.get("command"), *current.get("args", [])]):
        sys.exit(f"A user-scope MCP server named {SERVER_NAME} is there and does not run {PACKAGE}; it is left "
                 "alone. Remove or rename it, then run this again.")
    config = {"browser": name, "server": entry}
    replaced = (saved or {}).get("replaced")
    if not replaced and current not in (None, entry, (saved or {}).get("server")):
        replaced = current
    if replaced:
        config["replaced"] = replaced

    step(f"browser: {name}", dry)
    if current == entry:
        step(f"the user-scope {SERVER_NAME} server is already as wanted", dry)
    else:
        step(f"{'replace' if current else 'add'} the user-scope {SERVER_NAME} server: {json.dumps(entry)}", dry)
        if current and current == replaced:
            step("save the entry it replaces; uninstall.py puts it back", dry)
    step(f"write {CONFIG_PATH}", dry)
    if dry:
        if current == entry:
            step(f"server entry: {json.dumps(entry)}", dry)
        print("Dry run only; nothing changed.")
        return
    if current == entry:
        write_config(config)
    else:
        connect(entry, current, config, saved)
    if os.path.exists(DECLINED_PATH):
        os.remove(DECLINED_PATH)

    if probe["browsers"][name]["debugging"]:
        print("Done. Start a new Claude Code session; click Allow when the browser asks.")
    else:
        print("Done, but remote debugging is off. Only you can turn it on: open "
              f"{name}://inspect/#remote-debugging, turn it on, and click Allow when the browser asks.")


if __name__ == "__main__":
    main()
