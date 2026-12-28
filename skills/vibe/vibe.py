#!/usr/bin/env python3
"""Vibe mode: the code and UI rules as advice, and two hard stops, a commit that holds a secret
and a force-push over main, or over the default branch of a repo that has no main.

    vibe.py advice code|ui     SessionStart hook of a vibe project: the rules, as context
    vibe.py session            what /vibe prints
    vibe.py guard              PreToolUse hook on Bash that /vibe turns on for its session
    vibe.py check <git hook>   run by the git hooks; exit REFUSED refuses, anything else does not

Both get the hard stops the same way: a folder of git hooks that run the stops and then the hooks
the project had, named as core.hooksPath. A vibe project keeps the folder in its .git and names it
in its own config (setup.py). A /vibe session leaves the project alone: its folder sits in the
user's skills folder, and the guard has Claude's own git commands name it, so git itself hands
them the content it is about to record.

Everything here fails open. Python 3.9 or later, standard library only.
"""
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1]

# Not 1: a crash exits 1, and a crash must not refuse.
REFUSED = 3
MARK = "# epf3 (setup-skills): vibe hard stop"
STOP_HOOKS = ("pre-commit", "pre-merge-commit", "pre-push")
# Every hook git looks for by name in core.hooksPath, which replaces the project's own folder, so
# each one needs a file that hands over to the project's.
ALL_HOOKS = STOP_HOOKS + (
    "applypatch-msg", "pre-applypatch", "post-applypatch", "prepare-commit-msg", "commit-msg",
    "post-commit", "pre-rebase", "post-checkout", "post-merge", "post-rewrite", "pre-auto-gc",
    "post-index-change", "reference-transaction", "sendemail-validate", "pre-receive", "update",
    "post-receive", "post-update", "p4-changelist", "p4-prepare-changelist", "p4-post-changelist",
    "p4-pre-submit")
# git does this work itself when the hook is absent, so only a project that has one gets a file.
REPLACING_HOOKS = ("push-to-checkout", "proc-receive")
# Under the common git directory of a vibe project.
HOOKS_DIR = "epf3-hooks"
GUARDED = ("commit", "merge", "push", "pull")
# What may stand before `git` in a command that still runs it.
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!"}
WRAPPERS = {"command", "env", "exec", "nice", "nohup", "setsid", "stdbuf", "sudo", "time", "timeout",
            "xargs"}
ADVICE = {"code": "implement/profiles/core.md", "ui": "implement/profiles/frontend-visual.md"}
PREFACE = ("VIBE MODE. The {kind} rules below are advice, not gates: no ticket, spec, lane, commit "
           "format, trailer or branch name is asked of you, and what they say about tickets and "
           "reports does not apply. Two things are refused: a commit that holds a secret and a "
           "force-push over main. Never pass --no-verify.\nRules file: {path}\n\n")


def load_module(path, name):
    """A script of another skill, loaded by path; no __pycache__ is written in the checkout."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def guard_git():
    return load_module(SKILLS / "ship" / "hooks" / "guard-git.py", "guard_git")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def user_skills_dir():
    path = SKILLS / "setup-skills" / "hooks" / "guard-dispatch.py"
    return Path(load_module(path, "guard_dispatch").get_user_dir()) / "skills"


def session_hooks_dir():
    return user_skills_dir() / "vibe" / "hooks"


def state(cwd):
    """'vibe' or 'full' for a project with that epf3 setup, else 'none'. A clone of an onboarded
    repo that was never installed into has the full setup too: its CLAUDE.md says so."""
    git = guard_git().git_out
    root = git(cwd, "rev-parse", "--show-toplevel") if cwd and os.path.isdir(cwd) else ""
    if not root:
        return "none"
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    manifest = read_json(os.path.join(common, "epf3-install.json"))
    if manifest is not None:
        return "vibe" if manifest.get("vibe") else "full"
    claude_md = Path(root, "CLAUDE.md")
    if claude_md.exists() and "uses the epf3 skills" in claude_md.read_text("utf-8", "replace"):
        return "full"
    return "none"


def get_project_hooks_dir(cwd):
    """A vibe project's hooks folder, shared by its worktrees."""
    common = guard_git().git_out(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / HOOKS_DIR


def stops_are_on(cwd):
    """Whether git in this project runs the hooks of its vibe setup."""
    folder = get_project_hooks_dir(cwd)
    named = guard_git().git_out(cwd, "config", "--type=path", "--get", "core.hooksPath")
    return (bool(named) and os.path.realpath(os.path.join(cwd, named)) == os.path.realpath(folder)
            and (folder / "pre-commit").is_file())


def get_stops_off_note(cwd):
    """What a session of a vibe project is told when git no longer runs the hard stops, or None."""
    if state(cwd) != "vibe" or stops_are_on(cwd):
        return None
    named = guard_git().git_out(cwd, "config", "--get", "core.hooksPath") or "unset"
    return (f"epf3 vibe: the two hard stops are OFF: core.hooksPath is {named}, not "
            f"{get_project_hooks_dir(cwd).as_posix()}, so no commit or push is checked. A tool can "
            "reset it (husky does on install). To turn them on, run /setup-skills vibe.")


def scanner_config():
    """The secret scanner of the full setup's commit gate, alone: its block in that template."""
    template = (SKILLS / "ship" / "hooks" / "pre-commit-config.yaml").read_text("utf-8")
    block = re.search(r"^  - repo: \S+/gitleaks\n(?:    .*\n)+", template, re.M)
    return "repos:\n" + block.group(0)


def run_prek(cwd, *args):
    """prek with the scanner's config: (exit code, output), or (None, why) when it did not run."""
    prek = shutil.which("prek") or shutil.which("prek", path=str(Path.home() / ".local" / "bin"))
    if not prek:
        return None, "prek is not installed"
    with tempfile.TemporaryDirectory() as folder:
        config = Path(folder, "vibe-scan.yaml")
        config.write_text(scanner_config(), encoding="utf-8")
        try:
            done = subprocess.run([prek, *args, "-c", str(config), "--color", "never"], cwd=cwd,
                                  capture_output=True, encoding="utf-8", errors="replace",
                                  timeout=600)
        except (OSError, subprocess.TimeoutExpired) as e:
            return None, str(e)
    return done.returncode, (done.stdout + done.stderr).strip()


def check_commit():
    """REFUSED when the scanner finds a secret in the staged change."""
    code, out = run_prek(os.getcwd(), "run")
    if code == 0:
        return 0
    files = sorted(set(re.findall(r"^\s*File:\s+(.+?)\s*$", out, re.M)))
    if code is not None and files:
        print(f"epf3 vibe: commit refused, a secret is staged in {', '.join(files)}\n{out}",
              file=sys.stderr)
        return REFUSED
    print(f"epf3 vibe: not scanned for secrets: {(out.splitlines() or ['no output'])[-1]}",
          file=sys.stderr)
    return 0


def is_protected(branch, remote):
    """main, or in a repo that has no main, the default branch of the remote pushed to."""
    if branch == "main":
        return True
    git = guard_git().git_out
    if git(".", "for-each-ref", "refs/heads/main", "refs/remotes/*/main"):
        return False
    try:
        listed = subprocess.run(["git", "ls-remote", "--symref", remote, "HEAD", "refs/heads/main"],
                                capture_output=True, encoding="utf-8", errors="replace",
                                timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        listed = ""
    if "\trefs/heads/main" in listed:  # a main this clone never fetched
        return False
    head = re.search(r"^ref: refs/heads/(\S+)\tHEAD$", listed, re.M)
    if head:
        return branch == head.group(1)
    known = git(".", "symbolic-ref", f"refs/remotes/{remote}/HEAD")
    return branch == (known.removeprefix(f"refs/remotes/{remote}/") or "master")


def check_push(lines, remote):
    """REFUSED for a push that overwrites or removes a protected branch. git drops an unforced
    non-fast-forward before this hook, except over commits this clone never fetched: forced or
    not, those look the same here."""
    for line in lines:
        fields = line.split()
        if len(fields) != 4 or not fields[2].startswith("refs/heads/") or not fields[3].strip("0"):
            continue
        local, ref, old = fields[1], fields[2], fields[3]
        code = None
        if local.strip("0"):
            code = subprocess.run(["git", "merge-base", "--is-ancestor", old, local],
                                  capture_output=True, timeout=60).returncode
        name = ref.removeprefix("refs/heads/")
        if code == 0 or not is_protected(name, remote):
            continue
        why = f"never force-push over {name}"
        if code not in (None, 1):  # the remote's commit is not in this clone
            why = (f"{name} on the remote has commits this clone never fetched, and {name} is "
                   "never overwritten. Fetch and merge them, then push again")
        print(f"epf3 vibe: push refused, {why}", file=sys.stderr)
        return REFUSED
    return 0


def hook_script(name, python, own):
    """One git hook file: the hard stop, if `name` has one, then the hook git would have run
    without this folder. `own` is the shell word that names that file."""
    lines = ["#!/bin/sh", f"{MARK}. setup.py writes this file."]
    feed = ""
    if name == "pre-push":  # the stop and the project's hook both read the pushed refs
        lines.append("input=$(cat; echo .); input=${input%.}")
        feed = "printf '%s' \"$input\" | "
    if name in STOP_HOOKS:
        lines.append(f"{feed}'{python}' '{(SKILLS / 'vibe' / 'vibe.py').as_posix()}' "
                     f"check {name} \"$@\"")
        unscanned = ("" if name == "pre-push"
                     else "*) echo 'epf3 vibe: not scanned for secrets' >&2 ;; ")
        lines.append(f"case $? in 0) ;; {REFUSED}) exit 1 ;; {unscanned}esac")
    lines += [f"own={own}", f'if [ -x "$own" ]; then {feed}"$own" "$@"; exit $?; fi']
    return "\n".join(lines + ["exit 0", ""])


def write_hooks(folder, python, chain=None):
    """Fill `folder` with the hooks. `chain` is the project's hooks folder; without one, each hook
    asks git for it when it runs, the /vibe session's case."""
    folder.mkdir(parents=True, exist_ok=True)
    names = ALL_HOOKS
    if chain:
        names += tuple(n for n in REPLACING_HOOKS
                       if os.path.isfile(os.path.join(folder.parents[1], chain, n)))
    for name in names:
        own = (shlex.quote(f"{chain}/{name}") if chain else
               f"$(unset GIT_CONFIG_PARAMETERS; git rev-parse --git-path hooks/{name})")
        path = folder / name
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(hook_script(name, python, own))
        os.chmod(path, 0o755)


def clear_hooks(folder):
    """Take the hooks this file wrote out of `folder`, and the folder once nothing is left."""
    if not folder.is_dir():
        return
    for path in folder.iterdir():
        if path.is_file() and MARK in path.read_text(encoding="utf-8", errors="replace"):
            path.unlink()
    if not any(folder.iterdir()):
        folder.rmdir()


def advice(part):
    path = SKILLS / ADVICE[part]
    kind = "UI" if part == "ui" else part
    return PREFACE.format(kind=kind, path=path.as_posix()) + path.read_text("utf-8")


def session_text(cwd):
    found = state(cwd)
    if found == "full":
        return ("This project has the full epf3 setup and keeps it: /vibe changes nothing here. "
                "For a small change use minidiff.")
    if found == "vibe":
        return "Vibe mode is already on in this project: /vibe changes nothing."
    return "\n\n".join([
        "Vibe mode is on for this session. Run your own git commit, merge, push and pull as\n"
        f'    git -c core.hooksPath="{session_hooks_dir().as_posix()}" <command> ...\n'
        "so the two hard stops see them. Create no files in the project for vibe mode.",
        advice("code"), advice("ui")])


def unwrap(words):
    """The words from the command that really runs: `then git ...` and `timeout 60 git ...` run
    git."""
    for i, word in enumerate(words):
        if os.path.basename(word) in WRAPPERS:
            # Their options and operands differ, so skip to the git they run.
            return next((words[j:] for j in range(i + 1, len(words))
                         if os.path.basename(words[j]) == "git"), [])
        if word not in KEYWORDS and not re.fullmatch(r"[A-Za-z_]\w*=.*", word):
            return words[i:]
    return []


def refusal(command, cwd):
    """Why this Bash command would slip past the hard stops, or None."""
    git = guard_git()
    hooks = os.path.normpath(session_hooks_dir())
    for toks, cwd in git.walk(command, cwd, unwrap):
        if os.path.basename(toks[0]) != "git":
            continue
        where, hooked, i = cwd, False, 1
        while i < len(toks) and toks[i].startswith("-"):
            takes = toks[i] in git.GIT_OPTS_WITH_VALUE and i + 1 < len(toks)
            value = toks[i + 1] if takes else ""
            if toks[i] == "-C":
                where = git.resolve(where, value)
            if toks[i] == "-c" and value.lower().startswith("core.hookspath="):
                hooked = os.path.normpath(value.split("=", 1)[1]) == hooks
            i += 2 if takes else 1
        if i >= len(toks) or toks[i] not in GUARDED or state(where) != "none":
            continue
        sub, rest = toks[i], toks[i + 1:]
        short = [t[1:] for t in rest if sub == "commit" and re.fullmatch(r"-[A-Za-z]+", t)]
        skips = "--no-verify" in rest or any(
            "n" in re.split("[" + "".join(git.COMMIT_SHORT_WITH_VALUE) + "]", s)[0] for s in short)
        if skips:
            return "Vibe mode: --no-verify skips the two hard stops. Drop it."
        if not hooked:
            return (f"Vibe mode: run this as git -c core.hooksPath=\"{Path(hooks).as_posix()}\" "
                    f"{sub} ..., so a secret or a force-push over main is caught.")
    return None


def guard():
    event = json.load(sys.stdin)
    if event.get("tool_name") != "Bash":
        return
    reason = refusal((event.get("tool_input") or {}).get("command", ""),
                     event.get("cwd") or os.getcwd())
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": reason}}))


def main():
    command, args = sys.argv[1], sys.argv[2:]
    if command == "advice":
        note = get_stops_off_note(os.getcwd()) if args[0] == "code" else None
        text = advice(args[0])
        reply = {"hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": f"{note}\nTell the user.\n\n{text}" if note else text}}
        if note:
            reply["systemMessage"] = note
        print(json.dumps(reply))
    elif command == "session":
        print(session_text(os.getcwd()))
    elif command == "guard":
        guard()
    elif command == "check":
        if args[0] == "pre-push":  # git gives the hook the remote's name, then its URL
            sys.exit(check_push(sys.stdin, args[1] if len(args) > 1 else "origin"))
        sys.exit(check_commit())


if __name__ == "__main__":
    main()
