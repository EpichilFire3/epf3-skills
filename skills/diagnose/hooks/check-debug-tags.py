#!/usr/bin/env python3
"""Stop guard for the debugger subagent, and the check diagnose runs itself.

As a Stop hook (agents/debugger.md) it blocks the debugger from finishing
while an added line in a diagnose worktree carries a debug tag, [DEBUG-<hex>],
so instrumentation never survives into a diagnosis or a fix. The reason lists
each tagged line; the agent removes them and stops again.

As a command (`python3 check-debug-tags.py <worktree>...`) it prints the tagged
lines in each working tree named and exits 1 when there are any, which is how
diagnose checks the tree after each dispatch.

In hook mode the trees scanned are the repository's worktrees that a diagnosis ledger
records (a `Worktree: <role> <absolute path>` line in the diagnose working folder of the main
checkout) and git's worktree list still shows, found from the hook's cwd. The debugger works
there by absolute path while its shell may sit elsewhere, and the user's own checkout,
which may carry tags of their own, is never scanned. When the hook has already
blocked once (stop_hook_active), it lets the stop through: diagnose runs the
same check as a command afterwards, so a loop here buys nothing.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

TAG = re.compile(r"\[DEBUG-[0-9a-fA-F]{4,8}\]")
RECORDED = re.compile(r"^Worktree: \S+ (/.+?)\s*$", re.M)
PATHS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "setup-skills", "hooks",
                     "paths.py")


def git(cwd: str, *args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, check=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError, NotADirectoryError):
        return ""


def diagnose_worktrees(cwd: str) -> list:
    top = git(cwd, "rev-parse", "--show-toplevel").strip()
    if not top:
        return []
    sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
    spec = importlib.util.spec_from_file_location("paths", PATHS)
    paths = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paths)
    folder = paths.get_work_dir(top, "diagnose")
    recorded = set()
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        if name.endswith(".md"):
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                recorded.update(os.path.realpath(path) for path in RECORDED.findall(f.read()))
    return [path for path, _ in paths.list_worktrees(top) or []
            if os.path.realpath(path) in recorded]


def tagged_lines(tree: str) -> list:
    out = []
    current = None
    for line in git(tree, "diff", "HEAD", "--unified=0", "--no-color").splitlines():
        if line.startswith("+++ "):
            current = line[len("+++ b/"):] if line.startswith("+++ b/") else None
        elif line.startswith("+") and current and TAG.search(line):
            out.append(f"{os.path.join(tree, current)}: {line[1:].strip()[:120]}")
    for name in git(tree, "ls-files", "--others", "--exclude-standard").splitlines():
        path = os.path.join(tree, name)
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                for lineno, text in enumerate(fh, 1):
                    if TAG.search(text):
                        out.append(f"{path}:{lineno}: {text.strip()[:120]}")
        except OSError:
            continue
    return out


def main() -> None:
    if len(sys.argv) > 1:
        trees = sys.argv[1:]
        as_hook = False
    else:
        try:
            event = json.load(sys.stdin)
        except json.JSONDecodeError:
            event = {}
        if event.get("stop_hook_active"):
            sys.exit(0)
        trees = diagnose_worktrees(event.get("cwd") or os.getcwd())
        as_hook = True

    findings = [f for tree in trees for f in tagged_lines(tree)]
    if not findings:
        sys.exit(0)
    text = "\n".join(findings)
    if as_hook:
        sys.stderr.write(
            "Debug instrumentation is still in the worktree. Remove every tagged line, "
            "re-run the loop, then finish:\n" + text + "\n"
        )
        sys.exit(2)
    print(text)
    sys.exit(1)


if __name__ == "__main__":
    main()
