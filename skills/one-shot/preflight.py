#!/usr/bin/env python3
"""One-shot prereqs: what the environment must already have before the user walks away.

Prints one row per check, `ok`, `WARN` or `FAIL`, with the fix for anything not ok, and exits 1
when any row fails. It changes nothing except `git fetch origin`. It never prints a secret: an
API key row says present or missing, never the value.

Checks: the checkout (GitHub origin over SSH, clean tree, the integration branch, development or
main in a main-only repo, and how far it is from origin), the install and onboarding gaps the session brief reports, the
identity (git user, the SSH login and the gh login agree with the origin's owner), the tools the
pipeline runs (gh, prek), memory and disk (under WSL, the Windows host's memory and the drive
behind the virtual disk too), the API keys the repo declares in an env example file,
and the session (no /pause, no other one-shot run bound to another session). Credentials inside a
URL (https://user:token@host) are masked in every row.

Usage: preflight.py [--keys KEY,KEY]   extra keys the run will need, beyond the example file
"""
import os
import platform
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.normpath(os.path.join(HERE, ".."))
PATHS = os.path.join(SKILLS, "setup-skills", "hooks", "paths.py")
SESSION_BRIEF = os.path.join(SKILLS, "setup-skills", "hooks", "session-brief.py")
GUARD_GIT = os.path.join(SKILLS, "ship", "hooks", "guard-git.py")
URL_CREDENTIALS = re.compile(r"(://)[^/@\s]+@")
ENV_EXAMPLES = (".env.example", ".env.sample", ".env.template", ".env.dist", "example.env")
MEM_WARN_GB, MEM_FAIL_GB = 4.0, 1.5
DISK_WARN_GB, DISK_FAIL_GB = 10.0, 3.0
# WSL keeps its files in a virtual disk, by default on C:, which can be full while the virtual disk
# still reports hundreds of GB free.
HOST_DRIVE = "/mnt/c"
# /proc/meminfo under WSL is the virtual machine's memory, so the host is asked. In KB.
HOST_MEMORY = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
               "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"]

rows = []


def row(level, name, detail, fix=""):
    rows.append((level, name, URL_CREDENTIALS.sub(r"\1***@", detail), fix))


def run(cmd, cwd=None, timeout=20):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, str(exc)


def git(root, *args, timeout=20):
    code, out = run(["git", "-C", root, *args], timeout=timeout)
    return out if code == 0 else ""


sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in the checkout
sys.path.insert(0, os.path.join(HERE, "hooks"))
import run_guard  # noqa: E402  the hooks directory joins the path on the line above


def check_checkout(root):
    origin = git(root, "remote", "get-url", "origin")
    if not origin:
        row("FAIL", "origin", "no origin remote", "add the GitHub remote over SSH")
        return None
    if not origin.startswith("git@github.com:"):
        row("FAIL", "origin", f"{origin} is not GitHub over SSH",
            "git remote set-url origin git@github.com:<owner>/<repo>.git")
    else:
        row("ok", "origin", origin)
    owner = re.split(r"[:/]", origin.removesuffix(".git"))[-2] if "/" in origin else ""

    dirty = git(root, "status", "--porcelain", "--untracked-files=normal")
    if dirty:
        n = len(dirty.splitlines())
        row("FAIL", "working tree", f"{n} uncommitted or untracked path(s)",
            "commit, ship or set aside the changes; a run starts from a clean tree")
    else:
        row("ok", "working tree", "clean")

    code, out = run(["git", "-C", root, "fetch", "origin", "--quiet"], timeout=60)
    if code != 0:
        row("FAIL", "fetch", out.splitlines()[-1] if out else "git fetch origin failed",
            "fix network or SSH access to GitHub")
    guard = run_guard.load_module(GUARD_GIT, "guard_git")
    integration = "main" if guard.main_only(root) else "development"
    if git(root, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{integration}"):
        local = git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{integration}")
        if not local:
            row("WARN", "integration branch", f"no local {integration} branch",
                f"git branch {integration} origin/{integration}")
        else:
            behind = git(root, "rev-list", "--count", f"{integration}..origin/{integration}")
            ahead = git(root, "rev-list", "--count", f"origin/{integration}..{integration}")
            if ahead and ahead != "0":
                row("FAIL", "integration branch", f"local {integration} is {ahead} commit(s) "
                    "ahead of origin", "push or reset it deliberately before the run")
            elif behind and behind != "0":
                # git refuses to fetch into the branch the checkout has open, so that one merges.
                fix = (f"git merge --ff-only origin/{integration}"
                       if git(root, "branch", "--show-current") == integration
                       else f"git fetch origin {integration}:{integration}")
                row("WARN", "integration branch", f"local {integration} is {behind} behind origin",
                    fix)
            else:
                row("ok", "integration branch", f"{integration} matches origin")

    return owner


def check_onboarding(root):
    try:
        found = run_guard.load_module(SESSION_BRIEF, "session_brief").gaps(root)
    except Exception as exc:
        row("WARN", "install/onboarding", f"could not run the session brief's checks: {exc}")
        return
    for gap in found:
        fix = re.search(r"\((/[^)]+|python3[^)]+)\)", gap)
        row("FAIL", "install/onboarding", gap.split(" (")[0], fix.group(1) if fix else "")
    if not found:
        row("ok", "install/onboarding", "agents, skills, trust, commit gate and onboarding present")


def check_identity(root, owner):
    email = git(root, "config", "user.email")
    name = git(root, "config", "user.name")
    if email:
        row("ok", "git identity", f"{name} <{email}>")
    else:
        row("FAIL", "git identity", "user.email is not set", "git config --global user.email ...")

    if not shutil.which("gh"):
        row("FAIL", "gh", "not installed", "install the GitHub CLI, then gh auth login")
        login = ""
    else:
        code, login = run(["gh", "api", "user", "--jq", ".login"])
        if code != 0:
            row("FAIL", "gh login", "gh is not logged in", "gh auth login")
            login = ""
        elif owner and login.lower() != owner.lower():
            row("FAIL", "gh login", f"logged in as {login}, the origin belongs to {owner}",
                f"gh auth switch to {owner}")
        else:
            row("ok", "gh login", login)

    code, out = run(["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                     "git@github.com"], timeout=20)
    hit = re.search(r"Hi ([A-Za-z0-9-]+)!", out)
    if not hit:
        row("FAIL", "ssh", out.splitlines()[-1] if out else "no answer from git@github.com",
            "check the SSH key and core.sshCommand")
    elif owner and hit.group(1).lower() != owner.lower():
        row("FAIL", "ssh", f"SSH authenticates as {hit.group(1)}, the origin belongs to {owner}",
            "fix core.sshCommand or the key in use")
    else:
        row("ok", "ssh", f"authenticates as {hit.group(1)}")


def check_tools():
    for tool, fix in (("prek", "python3 <epf3-skills>/skills/setup-skills/setup.py installs it"),
                      ("python3", "install Python 3.9 or later")):
        if shutil.which(tool) or (tool == "prek" and shutil.which("pre-commit")):
            row("ok", tool, "on the path")
        else:
            row("FAIL", tool, "not on the path", fix)


def is_wsl():
    return "microsoft" in platform.release().lower()


def read_host_memory_gb():
    """The Windows host's free memory, or None when it does not say."""
    code, out = run(HOST_MEMORY)
    return int(out) / 1048576 if code == 0 and out.isdigit() else None


def read_host_drive_gb():
    """The free space of the drive behind WSL's virtual disk, or None when it cannot be read."""
    try:
        return shutil.disk_usage(HOST_DRIVE).free / 1e9 if os.path.ismount(HOST_DRIVE) else None
    except OSError:
        return None


def check_memory(wsl):
    try:
        with open("/proc/meminfo") as f:
            info = {k: int(v.split()[0]) for k, v in (line.split(":", 1) for line in f)}
    except (OSError, ValueError):
        row("WARN", "memory", "could not read /proc/meminfo")
        return
    gb = info.get("MemAvailable", 0) / 1048576
    detail = f"{gb:.1f} GB available"
    unread = False
    if wsl:
        host = read_host_memory_gb()
        if host is not None:
            detail += f" inside WSL, {host:.1f} GB free on Windows"
            gb = min(gb, host)
        else:
            detail += " inside WSL, the Windows host's memory could not be read"
            unread = True
    level = "FAIL" if gb < MEM_FAIL_GB else "WARN" if gb < MEM_WARN_GB or unread else "ok"
    fix = ""
    if gb < MEM_WARN_GB:
        fix = "close what is eating memory; parallel agents and test runs need it"
    elif unread:
        fix = "check the free memory in Windows' Task Manager; powershell.exe did not answer"
    row(level, "memory", detail, fix)


def check_resources(root):
    wsl = is_wsl()
    check_memory(wsl)
    free = shutil.disk_usage(root).free / 1e9
    detail = f"{free:.1f} GB free where the repo lives"
    unread = False
    if wsl:
        host = read_host_drive_gb()
        if host is not None:
            detail += f", {host:.1f} GB free on C: behind its virtual disk"
            free = min(free, host)
        else:
            detail += ", C: behind its virtual disk could not be read, so not checked"
            unread = True
    level = "FAIL" if free < DISK_FAIL_GB else "WARN" if free < DISK_WARN_GB or unread else "ok"
    fix = ""
    if free < DISK_WARN_GB:
        fix = "free space; each worktree is a full checkout"
    elif unread:
        fix = f"mount C: at {HOST_DRIVE}, or check its free space in Windows"
    row(level, "disk", detail, fix)


def check_env_keys(root, extra):
    declared, source = [], None
    for name in ENV_EXAMPLES:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            source = name
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    m = re.match(r"\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=", line)
                    if m:
                        declared.append(m.group(1))
            break
    wanted = list(dict.fromkeys(declared + [k for k in extra if k]))
    if not wanted:
        row("ok", "api keys", "the repo declares none" + ("" if source else " (no env example file)"))
        return
    have = {}
    for name in (".env", ".env.local"):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    m = re.match(r"\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=\s*(.*)", line)
                    if m and m.group(2).strip().strip("'\""):
                        have[m.group(1)] = True
    missing = [k for k in wanted if not os.environ.get(k) and not have.get(k)]
    if missing:
        row("FAIL", "api keys", f"missing or empty: {', '.join(missing)}",
            "put them in .env (gitignored) or the environment, or say the run does not need them")
    else:
        row("ok", "api keys", f"{len(wanted)} present" + (f" (declared in {source})" if source else ""))


def check_session(root):
    try:
        marker = run_guard.read_json(os.path.join(run_guard.find_run_dir(root), run_guard.MARKER))
        me = run_guard.find_current_session()
    except Exception as exc:
        row("WARN", "one-shot", f"could not read the run marker: {exc}")
        row("WARN", "pause", "could not tell which session this is")
        return
    if marker and marker.get("session") != me:
        row("WARN", "one-shot", f"run {marker.get('slug')} is bound to session {marker.get('session')}",
            "resume it with /one-shot " + str(marker.get("slug")) + " (takes it over) or end it")
    else:
        row("ok", "one-shot", "no other run bound")
    paused = run_guard.is_paused({"session_id": me, "cwd": root}) if me else None
    if paused:
        row("FAIL", "pause", "this session is paused, so no subagent can start", "/recover lifts it")
    elif paused is None:
        row("WARN", "pause", "the dispatch journal could not say whether this session is paused")
    else:
        row("ok", "pause", "not paused")


def main():
    extra = []
    if "--keys" in sys.argv:
        i = sys.argv.index("--keys")
        extra = sys.argv[i + 1].split(",") if i + 1 < len(sys.argv) else []
    cwd = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if run(["git", "-C", cwd, "rev-parse", "--git-dir"])[0] != 0:
        print("FAIL  checkout: not inside a git repository")
        return 1
    # The main checkout, even from a worktree: the run, its ledgers and the install live there.
    root = run_guard.load_module(PATHS, "paths").find_main_checkout(cwd)
    owner = check_checkout(root)
    check_onboarding(root)
    check_identity(root, owner)
    check_tools()
    check_resources(root)
    check_env_keys(root, extra)
    check_session(root)

    width = max(len(r[1]) for r in rows)
    for level, name, detail, fix in rows:
        line = f"{level:<4}  {name:<{width}}  {detail}"
        print(line + (f"\n      {'':<{width}}  fix: {fix}" if fix else ""))
    failed = sum(1 for r in rows if r[0] == "FAIL")
    warned = sum(1 for r in rows if r[0] == "WARN")
    print(f"\n{failed} failing, {warned} warning, {len(rows) - failed - warned} ok")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
