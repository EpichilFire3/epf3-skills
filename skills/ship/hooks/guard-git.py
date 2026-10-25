#!/usr/bin/env python3
"""PreToolUse guard on Bash: git hooks are never skipped, nothing is
force-pushed, nothing is pushed to the default branch, nothing is squash- or
rebase-merged. The one exception is epf3-skills itself: it has no integration
branch, so pushes to its main are allowed (still never forced).

Wired from .claude/settings.json (see skills/ship/hooks.md). The git hooks are
the commit gate, and every one of them is skipped by a flag or an environment
variable; this guard is what makes them binding on an agent. Settings-file
hooks fire inside subagents, so dispatched workers are covered. A human at a
terminal is not, by design: they own their own --no-verify.

Reads the hook JSON on stdin; prints a deny decision or nothing.
"""
import json
import re
import shlex
import subprocess
import sys

SEGMENT = re.compile(r"&&|\|\||;|\||\n")
# Every documented way to switch a hook manager off from the environment.
BYPASS_ENV = {"SKIP", "PREK_SKIP", "HUSKY", "LEFTHOOK", "LEFTHOOK_EXCLUDE",
              "PRE_COMMIT_ALLOW_NO_CONFIG", "GIT_CONFIG_PARAMETERS"}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
COMMIT_SHORT_WITH_VALUE = set("mFCctS")
# Repos that take commits straight on the default branch.
MAIN_ONLY_REPOS = {"epf3-skills"}


def deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


def tokens(segment: str) -> list[str]:
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def git_out(cwd: str, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", cwd, *args], capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def default_branch(cwd: str) -> set[str]:
    ref = git_out(cwd, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return {ref.split("/", 1)[1]} if "/" in ref else {"main", "master"}


def main_only(cwd: str) -> bool:
    origin = git_out(cwd, "remote", "get-url", "origin").removesuffix(".git")
    return re.split(r"[/:]", origin)[-1] in MAIN_ONLY_REPOS


def check_commit(args: list[str]) -> None:
    for tok in args:
        if tok == "--no-verify":
            deny("git commit --no-verify skips the pre-commit and commit-msg hooks. Fix what "
                 "the hook reported and commit again; a hook that is wrong is a finding for "
                 "setup, not a flag.")
        if re.fullmatch(r"-[A-Za-z]+", tok):
            for ch in tok[1:]:
                if ch == "n":
                    deny("git commit -n is --no-verify. Fix what the hook reported instead.")
                if ch in COMMIT_SHORT_WITH_VALUE:
                    break


def check_push(args: list[str], cwd: str) -> None:
    positional = []
    for tok in args:
        if tok == "--no-verify":
            deny("git push --no-verify skips the pre-push hook. Fix what it reported.")
        if tok in ("-f", "--force", "--mirror", "--all") or tok.startswith("--force"):
            deny(f"git push {tok}: never force, never push every branch. A diverged branch "
                 "is merged, not overwritten; see ship's checks.md.")
        if re.fullmatch(r"-[A-Za-z]+", tok) and "f" in tok:
            deny("git push -f: never force. A diverged branch is merged, not overwritten.")
        if not tok.startswith("-"):
            positional.append(tok)
    refspecs = positional[1:]
    if any(r.startswith("+") for r in refspecs):
        deny("A '+' refspec is a force push. Never force.")
    current = git_out(cwd, "branch", "--show-current")
    targets = {(r.split(":", 1)[1] if ":" in r else r) for r in refspecs} or {current}
    targets = {current if t == "HEAD" else t.removeprefix("refs/heads/") for t in targets}
    hit = targets & default_branch(cwd)
    if hit and not main_only(cwd):
        deny(f"Push to {hit.pop()}, the default branch. Everything reaches it through a PR "
             "merged with --merge (manage-tickets/github.md, Branch flow).")


def check_gh(args: list[str]) -> None:
    if args[:2] == ["pr", "merge"]:
        for tok in args[2:]:
            if tok in ("--squash", "-s", "--rebase", "-r"):
                deny("Squash and rebase merges rewrite the commits the issue timelines point "
                     "at. Merge with --merge (manage-tickets/github.md).")


def check_segment(segment: str, cwd: str) -> None:
    toks = tokens(segment.strip())
    while toks and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", toks[0]):
        name = toks.pop(0).split("=", 1)[0]
        if name in BYPASS_ENV:
            deny(f"{name}= switches git hooks off. Fix what the hook reported instead.")
    if toks and toks[0] == "env":
        toks.pop(0)
        return check_segment(shlex.join(toks), cwd)
    if not toks:
        return
    if toks[0].endswith("gh"):
        return check_gh(toks[1:])
    if not toks[0].endswith("git"):
        return
    i = 1
    while i < len(toks) and toks[i].startswith("-"):
        opt = toks[i].split("=", 1)[0]
        value = toks[i + 1] if opt in GIT_OPTS_WITH_VALUE and "=" not in toks[i] and i + 1 < len(toks) else ""
        if opt == "-c" and value.lower().startswith("core.hookspath"):
            deny("git -c core.hooksPath=... points git away from the installed hooks.")
        if opt == "-C" and value:
            cwd = value
        i += 2 if value else 1
    if i >= len(toks):
        return
    sub, rest = toks[i], toks[i + 1:]
    if "--no-verify" in rest and sub in ("merge", "rebase", "cherry-pick", "revert", "am"):
        deny(f"git {sub} --no-verify skips the commit-msg hook. Fix what it reported.")
    if sub == "config" and any(t.lower() == "core.hookspath" for t in rest):
        deny("Changing core.hooksPath disables the installed hooks. Hooks are setup's to change.")
    if sub == "commit":
        check_commit(rest)
    if sub == "push":
        check_push(rest, cwd)


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if event.get("tool_name") != "Bash":
        return
    command = (event.get("tool_input") or {}).get("command", "")
    cwd = event.get("cwd") or "."
    for segment in SEGMENT.split(command):
        check_segment(segment, cwd)


if __name__ == "__main__":
    main()
