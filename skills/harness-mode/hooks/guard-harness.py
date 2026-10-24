#!/usr/bin/env python3
"""PreToolUse guard for switchboard's unattended runs: what harness-mode says a
run never does on its own stays out of reach until the owner has approved it,
and the harness's own state stays out of reach always.

Returns at once unless SB_RUN_ID is set, so an ordinary session never feels it.
In a run it denies:

1. `gh pr merge`, and a merge through `gh api .../pulls/<n>/merge`, without
   the approval `merge-<pr>`. The PR has to be named by number or URL: a
   branch name, or no argument, cannot be matched to an approval without a
   network call.
2. `git push` to `development` without `push-development`. Pushes to the
   default branch and force pushes are guard-git.py's, which denies them in
   every session; this does not repeat them.
3. A production command without `production`. Detection is a short explicit
   list, not devops' tier judgement: PRODUCTION below, a tag push (`--tags`,
   `--follow-tags`, `refs/tags/`, or a refspec naming a local tag), and one
   regex per line in <sb home>/production-patterns, matched against each
   command as it reads after the wrappers are stripped. A production command
   none of them catch is left to devops' own gate and switchboard's command
   allowlist.
4. A write into <sb home>: Edit, Write and NotebookEdit there, and Bash that
   names a path there with anything but `sb` or a read-only command. The
   approvals live there, so a run that could write there could approve
   itself. The ticket worktrees under <sb home>/wt/ are exempt.
5. A read of <sb home>/secrets* (the bot token): Read, Grep and Bash.

<sb home> is ~/.switchboard, or $SB_HOME when the harness sets it.

Approvals are the interface switchboard writes to:

    <sb home>/approvals/<SB_RUN_ID>/<action>

One file per approved action, written by switchboard after the owner answers
the gate (harness-mode/gates.md) and before it starts the run that acts on
it, under that run's id. An approval never carries over to another run.
Actions: `merge-<pr number>`, `push-development`, `production`. An empty file
approves the action. A `production` file with lines in it approves only a
command that contains one of them, so each owner `yes` can cover exactly the
command it was asked about.

The Bash parsing is lexical, like guard-git's: it splits on && || ; | & and
newlines outside quotes, strips assignments and a few wrappers (env, command,
exec, nohup, nice, time, timeout, sudo), and looks inside `bash -c` and
`sh -c`. A command built at run time (eval, a script file, a variable) is not
seen. This is defence in depth behind switchboard's runner allowlist, not the
only barrier.

Installed by setup-skills. Reads the hook JSON on stdin; prints a deny
decision or nothing.
"""
import json
import os
import re
import shlex
import subprocess
import sys

HOME = os.path.expanduser("~")
SB_HOME = os.path.realpath(os.environ.get("SB_HOME") or os.path.join(HOME, ".switchboard"))
SB_SHOWN = "$SB_HOME" if os.environ.get("SB_HOME") else "~/.switchboard"
WORKTREES = os.path.join(SB_HOME, "wt")
PRODUCTION = [
    r"^gh release (create|delete|edit|upload)\b",
    r"^kubectl\b.* rollout undo\b",
    r"^kubectl\b.* drain( |$)",
    r"^(kubectl|helm)\b.* (--context|--kube-context|--namespace|-n)[= ]\S*prod",
    r"^(docker compose|docker-compose)\b.* (-f|--file)[= ]\S*prod",
]
SEPARATORS = set("|&;\n()")
WRAPPERS = {"env", "command", "exec", "nohup", "nice", "time", "timeout", "sudo"}
SHELLS = {"bash", "sh", "zsh", "dash"}
READ_ONLY = {"cat", "head", "tail", "less", "more", "ls", "stat", "file", "wc", "grep", "egrep",
             "fgrep", "rg", "find", "test", "[", "diff", "cmp", "md5sum", "sha256sum", "realpath",
             "readlink", "basename", "dirname", "du", "tree", "jq"}
FIND_WRITES = {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprintf", "-fls"}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
PUSH_OPTS_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
MERGE_OPTS_WITH_VALUE = {"-R", "--repo", "-b", "--body", "-F", "--body-file", "-t", "--subject",
                         "-A", "--author-email", "--match-head-commit"}


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def gate(what, action):
    path = f"{SB_SHOWN}/approvals/{os.environ.get('SB_RUN_ID')}/{action}"
    deny(f"In a switchboard run, {what} waits for the owner. Send it as a gate (`sb ask --kind "
         f"gate`, harness-mode/gates.md), park the ticket with `sb status`, and end the run. "
         f"switchboard writes {path} for the run that follows the owner's yes.")


def approved(action, command=None):
    run = os.environ.get("SB_RUN_ID", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", run) or run in (".", ".."):
        return False
    try:
        with open(os.path.join(SB_HOME, "approvals", run, action), encoding="utf-8") as f:
            lines = [norm(line) for line in f.read().splitlines() if line.strip()]
    except OSError:
        return False
    return not lines or command is None or any(line in command for line in lines)


def norm(text):
    try:
        return " ".join(shlex.split(text))
    except ValueError:
        return " ".join(text.split())


def inside(path, root):
    return path == root or path.startswith(root + os.sep)


def resolve(token, cwd):
    """The real path a token would name, or None for an empty token."""
    if not token:
        return None
    for prefix in ("${HOME}", "$HOME"):
        if token == prefix or token.startswith(prefix + "/"):
            token = HOME + token[len(prefix):]
    token = os.path.expanduser(token)
    return os.path.realpath(os.path.join(cwd, token))


def lex(command):
    lx = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lx.whitespace = " \t\r"
    lx.whitespace_split = True
    try:
        return list(lx)
    except ValueError:
        return command.split()


def segments(tokens):
    seg = []
    for tok in tokens:
        if tok and all(c in SEPARATORS for c in tok):
            if seg:
                yield seg
            seg = []
        else:
            seg.append(tok)
    if seg:
        yield seg


def git_out(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def strip_prefix(toks):
    """Drop leading assignments and wrappers; return (assignment values, the command)."""
    values = []
    while toks:
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", toks[0]):
            values.append(toks.pop(0).split("=", 1)[1])
        elif os.path.basename(toks[0]) in WRAPPERS:
            wrapper = os.path.basename(toks.pop(0))
            while toks and toks[0].startswith("-"):
                toks.pop(0)
            if wrapper == "timeout" and toks:
                toks.pop(0)
        else:
            break
    return values, toks


# ---------------------------------------------------------------- the harness's own state

def check_state(toks, values, cwd):
    hits = []
    prev = ""
    for tok in values + toks:
        for cand in {tok, tok.split("=", 1)[-1]}:
            path = resolve(cand, cwd)
            if path and inside(path, SB_HOME) and not inside(path, WORKTREES):
                hits.append((path, bool(prev) and ">" in prev and set(prev) <= set("<>&|")))
        prev = tok
    if not hits:
        return
    if any(os.path.relpath(p, SB_HOME).startswith("secrets") for p, _ in hits):
        deny(f"{SB_SHOWN}/secrets* holds the harness's tokens; a run never reads it. `sb` loads "
             "what it needs itself.")
    cmd = os.path.basename(toks[0]) if toks else ""
    if cmd == "sb":
        return
    if cmd in READ_ONLY and not any(w for _, w in hits) and not (cmd == "find" and FIND_WRITES & set(toks)):
        return
    deny(f"{SB_SHOWN} is switchboard's own state, approvals included; a run changes it only "
         "through `sb`. Only the ticket worktrees under wt/ are the run's to write.")


def check_file_tool(name, ti, cwd):
    path = ti.get("notebook_path") if name == "NotebookEdit" else ti.get("file_path")
    if name == "Grep":
        path = ti.get("path") or cwd
    real = resolve(path, cwd)
    if not real or not inside(real, SB_HOME):
        return
    rel = os.path.relpath(real, SB_HOME)
    if name in ("Read", "Grep"):
        if rel.startswith("secrets") or (name == "Grep" and real == SB_HOME):
            deny(f"{SB_SHOWN}/secrets* holds the harness's tokens; a run never reads it.")
        return
    if not inside(real, WORKTREES):
        deny(f"{SB_SHOWN} is switchboard's own state, approvals included; a run changes it only "
             "through `sb`. Only the ticket worktrees under wt/ are the run's to write.")


# ---------------------------------------------------------------- merge, push, production

def check_gh(args, text):
    if args[:2] == ["pr", "merge"]:
        target, skip = "", False
        for tok in args[2:]:
            if skip:
                skip = False
            elif tok.split("=", 1)[0] in MERGE_OPTS_WITH_VALUE and "=" not in tok:
                skip = True
            elif not tok.startswith("-"):
                target = target or tok
        m = re.fullmatch(r"#?(\d+)", target) or re.search(r"/pull/(\d+)", target)
        if not m:
            deny("In a switchboard run, `gh pr merge` names the PR by number (`gh pr merge <n> "
                 "--merge`), so the owner's approval for that PR can be checked.")
        if not approved(f"merge-{m.group(1)}"):
            gate(f"merging PR #{m.group(1)}", f"merge-{m.group(1)}")
    if args[:1] == ["api"]:
        m = re.search(r"pulls/(\d+)/merge\b", text)
        if m and not approved(f"merge-{m.group(1)}"):
            gate(f"merging PR #{m.group(1)}", f"merge-{m.group(1)}")
        if "mergePullRequest" in text:
            deny("In a switchboard run, a PR is merged with `gh pr merge <n> --merge`, after the "
                 "owner's approval, never through the GraphQL API.")


def check_push(args, cwd, text):
    positional, tags, skip = [], False, False
    for tok in args:
        if skip:
            skip = False
            continue
        if tok in ("--tags", "--follow-tags"):
            tags = True
        if tok.split("=", 1)[0] in PUSH_OPTS_WITH_VALUE and "=" not in tok:
            skip = True
        elif not tok.startswith("-"):
            positional.append(tok)
    current = git_out(cwd, "branch", "--show-current")
    srcs, dsts = [], set()
    for spec in positional[1:]:
        spec = spec.lstrip("+")
        src, colon, dst = spec.partition(":")
        srcs.append(src)
        dsts.add(dst if colon else src)
    if not positional[1:]:
        dsts = {current}
    heads = {current if d == "HEAD" else (d[len("refs/heads/"):] if d.startswith("refs/heads/") else d)
             for d in dsts}
    if "development" in heads and not approved("push-development"):
        gate("a push to development", "push-development")
    tag = tags or any(d.startswith("refs/tags/") for d in dsts) or any(
        s and not s.startswith("refs/") and git_out(cwd, "rev-parse", "--verify", "-q", f"refs/tags/{s}")
        and not git_out(cwd, "rev-parse", "--verify", "-q", f"refs/heads/{s}") for s in srcs)
    if tag and not approved("production", text):
        gate(f"pushing a tag, a production command (`{text}`)", "production")


def check_git(args, cwd, text):
    i = 0
    while i < len(args) and args[i].startswith("-"):
        opt = args[i].split("=", 1)[0]
        value = args[i + 1] if opt in GIT_OPTS_WITH_VALUE and "=" not in args[i] and i + 1 < len(args) else ""
        if opt == "-C" and value:
            cwd = os.path.join(cwd, os.path.expanduser(value))
        i += 2 if value else 1
    if i < len(args) and args[i] == "push":
        check_push(args[i + 1:], cwd, text)


def production_patterns():
    pats = list(PRODUCTION)
    try:
        with open(os.path.join(SB_HOME, "production-patterns"), encoding="utf-8") as f:
            pats += [line.strip() for line in f if line.strip() and not line.startswith("#")]
    except OSError:
        pass
    return pats


def check_segment(toks, cwd, depth=0):
    values, toks = strip_prefix(list(toks))
    check_state(toks, values, cwd)
    if not toks:
        return
    cmd = os.path.basename(toks[0])
    if cmd in SHELLS and depth < 3:
        for j, tok in enumerate(toks[1:], 1):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", tok) and j + 1 < len(toks):
                return check_command(toks[j + 1], cwd, depth + 1)
    text = " ".join([cmd] + toks[1:])
    if cmd == "gh":
        check_gh(toks[1:], text)
    if cmd == "git":
        check_git(toks[1:], cwd, text)
    for pat in production_patterns():
        try:
            hit = re.search(pat, text)
        except re.error:
            continue  # a broken line in production-patterns is skipped, never blocks the run
        if hit and not approved("production", text):
            gate(f"a production command (`{text}`)", "production")


def check_command(command, cwd, depth=0):
    for seg in segments(lex(command)):
        check_segment(seg, cwd, depth)


def main():
    if not os.environ.get("SB_RUN_ID"):
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    name = event.get("tool_name")
    ti = event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    if name == "Bash":
        check_command(ti.get("command") or "", cwd)
    elif name in ("Read", "Grep", "Edit", "Write", "NotebookEdit"):
        check_file_tool(name, ti, cwd)


if __name__ == "__main__":
    main()
