#!/usr/bin/env python3
"""PreToolUse guard on Bash: git hooks are never skipped, nothing is
force-pushed, nothing is pushed to the default branch, no branch but the
long-lived ones is pushed at all, nothing is squash- or rebase-merged. The one
exception for the default branch is a repo with no integration branch
(epf3-skills): pushes to its main are allowed (still never forced).

Only main and development live on origin (manage-tickets/github.md, Branch
flow). A ticket branch stays on the machine; ship merges it into development
and pushes development. The one other branch that may be pushed is a
hotfix/<n>-<slug> branch, for its PR into main (devops/release.md, Hotfix).
Tags and deletions are not branch pushes and pass this check; deleting a
long-lived branch does not. A tag that a git tag earlier on the line creates does
not exist yet either, and counts as a tag unless a branch has its name.

Wired from .claude/settings.json (see skills/ship/hooks.md). The git hooks are
the commit gate, and every one of them is skipped by a flag or an environment
variable; this guard is what makes them binding on an agent. Settings-file
hooks fire inside subagents, so dispatched workers are covered. A human at a
terminal is not, by design: they own their own --no-verify.

Each git command is judged in the repo it runs in: a cd or pushd earlier on the
line moves it, a ( ) subshell scopes that, and git -C names it. A push after a cd
the guard cannot resolve is denied. A push into a worktree that a git worktree add
earlier on the line creates is judged in the repo that added it, since the path does
not exist yet when the guard runs; any other path that does not exist is judged as
no repo. At any path that does not exist, a just-added worktree included, the guard
cannot tell which branch is checked out, so a push that names no branch (a bare push,
or a push of HEAD) is denied there.

The command judged is the one that really runs: shell keywords, the wrapper programs
in WRAPPERS with their options, and the string of bash -c or sh -c are read through.
What xargs takes from its input is unread: a ref or a directory that comes from there
is left alone, and the visible words are still judged.

Reads the hook JSON on stdin; prints a deny decision or nothing.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import Iterator, NamedTuple, NoReturn

SEPARATORS = ("&&", "||", "|&", ";", "|", "&", "\n")
REDIRECT = re.compile(r"&>>?|<<<|<<-|<<|<>|<&|>&|>>|>\||<|>")
WORD_END = set(" \t\n;|&<>")
# Every documented way to switch a hook manager off from the environment.
BYPASS_ENV = {"SKIP", "PREK_SKIP", "HUSKY", "LEFTHOOK", "LEFTHOOK_EXCLUDE",
              "PRE_COMMIT_ALLOW_NO_CONFIG", "GIT_CONFIG_PARAMETERS"}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
COMMIT_SHORT_WITH_VALUE = set("mFCctS")
# Repos that take commits straight on the default branch. The one list: session-brief.py
# and setup.py read it through main_only().
MAIN_ONLY_REPOS = {"epf3-skills", "EpichilFire3"}
# The only branches that live on origin, and the one prefix pushed for a PR into main.
LONG_LIVED = {"main", "master", "development"}
PUSHABLE_PREFIX = "hotfix/"
PUSH_OPTS_WITH_VALUE = {"--repo", "-o", "--push-option", "--receive-pack", "--exec"}
WORKTREE_ADD_WITH_VALUE = {"-b", "-B", "--reason"}
TAG_OPTS_WITH_VALUE = {"--message", "--file", "--local-user", "--cleanup"}
TAG_NOT_CREATING = {"--list", "--delete", "--verify", "--contains", "--no-contains", "--merged",
                    "--no-merged", "--points-at", "--sort", "--column"}
CONFIG_READS = {"--get", "--get-all", "--get-regexp"}
CONFIG_WRITES = {"--add", "--replace-all", "--unset", "--unset-all", "-e", "--edit",
                 "--rename-section", "--remove-section"}
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*", re.S)
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!"}
SHELLS = {"bash", "sh"}
# Programs that run the command after their options, each with the options whose value may be the
# next word.
WRAPPERS = {
    "command": set(), "nohup": set(), "setsid": set(),
    "exec": {"-a"},
    "nice": {"-n", "--adjustment"},
    "time": {"-f", "--format", "-o", "--output"},
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "stdbuf": {"-i", "--input", "-o", "--output", "-e", "--error"},
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string", "-a", "--argv0"},
    "sudo": {"-u", "--user", "-g", "--group", "-h", "--host", "-p", "--prompt", "-C",
             "--close-from", "-D", "--chdir", "-R", "--chroot", "-T", "--command-timeout", "-r",
             "--role", "-t", "--type", "-U", "--other-user"},
    "xargs": {"-a", "--arg-file", "-d", "--delimiter", "-E", "-I", "-L", "-n", "--max-args", "-P",
              "--max-procs", "-s", "--max-chars", "--process-slot-var"},
}
# xargs options whose value is only ever in the same word: -i{}, -l1, -eEOF.
XARGS_ATTACHED = {"-i", "-l", "-e"}
# Options with which a wrapper only reports, so nothing runs.
REPORT_ONLY = {"command": {"-v", "-V"}, "sudo": {"-l", "--list", "-v", "--validate"}}
# The wrappers the shell runs itself, so a cd behind one still moves it.
SHELL_WRAPPERS = {"command", "exec", "time"}


class Feed(NamedTuple):
    """What the guard cannot read of a command that xargs feeds from its input."""
    marks: tuple[str, ...] = ()  # a word holding one of these is written from the input
    appends: bool = False        # more words follow the visible ones
    elsewhere: bool = False      # it runs in a directory named by the input

    def writes(self, word: str) -> bool:
        return any(mark in word for mark in self.marks)


def deny(reason: str) -> NoReturn:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


def _unit(s: str, i: int) -> tuple[str, int]:
    """One piece of a word at s[i]: a quoted string, a $( ) substitution, an escaped
    character or a plain one. Returns its text and the index after it."""
    c = s[i]
    if s.startswith("$(", i):
        return _subst(s, i)
    if c == "'":
        j = s.find("'", i + 1)
        j = len(s) if j < 0 else j
        return s[i + 1:j], j + 1
    if c == '"':
        out, j = [], i + 1
        while j < len(s) and s[j] != '"':
            if s.startswith("$(", j):
                text, j = _subst(s, j)
                out.append(text)
            elif s[j] == "\\" and s[j + 1:j + 2] in ('"', "\\", "$", "`", "\n"):
                out.append("" if s[j + 1] == "\n" else s[j + 1])
                j += 2
            else:
                out.append(s[j])
                j += 1
        return "".join(out), j + 1
    if c == "\\":
        nxt = s[i + 1:i + 2]
        return ("" if nxt == "\n" else nxt), i + 2
    return c, i + 1


def _word(s: str, i: int) -> tuple[str, int]:
    """The word starting at s[i] after any blanks, e.g. a redirection's target."""
    while i < len(s) and s[i] in " \t":
        i += 1
    out = []
    while i < len(s) and s[i] not in WORD_END:
        text, i = _unit(s, i)
        out.append(text)
    return "".join(out), i


def _skip_heredoc(s: str, i: int, delim: str, strip_tabs: bool) -> int:
    """Index just past a heredoc body that starts at s[i] and ends at a line `delim`."""
    while i < len(s):
        j = s.find("\n", i)
        j = len(s) if j < 0 else j
        line = s[i:j]
        i = j + 1
        if (line.lstrip("\t") if strip_tabs else line) == delim:
            break
    return min(i, len(s))


def _subst(s: str, i: int) -> tuple[str, int]:
    """A $( ) substitution starting at s[i], heredoc bodies inside it included, kept as one
    opaque piece of the word it is in. Its own commands are not judged."""
    start, depth, i, heredocs = i, 0, i + 1, []
    while i < len(s):
        c = s[i]
        if c == "(":
            depth += 1
            i += 1
        elif c == ")":
            depth -= 1
            i += 1
            if depth == 0:
                break
        elif c in "'\"\\" or s.startswith("$(", i):
            _, i = _unit(s, i)
        elif c == "\n":
            i += 1
            for delim, strip_tabs in heredocs:
                i = _skip_heredoc(s, i, delim, strip_tabs)
            heredocs.clear()
        elif s.startswith("<<", i) and not s.startswith("<<<", i):
            strip_tabs = s.startswith("<<-", i)
            delim, i = _word(s, i + (3 if strip_tabs else 2))
            heredocs.append((delim, strip_tabs))
        else:
            i += 1
    return s[start:i], i


def segments(command: str) -> list[list[str]]:
    """The simple commands in a Bash command line, each as its list of words. Quotes are
    honoured, so a separator inside a quoted string splits nothing. Heredoc bodies and
    comments are data and are dropped. Redirections are dropped with their targets, so
    `2>&1` or `>log` never reaches the git argument checks."""
    segs: list[list[str]] = []
    words: list[str] = []
    word, in_word = "", False
    heredocs: list[tuple[str, bool]] = []
    i, n = 0, len(command)
    while i < n:
        c = command[i]
        if c in " \t":
            if in_word:
                words.append(word)
            word, in_word = "", False
            i += 1
            continue
        if c == "#" and not in_word:
            j = command.find("\n", i)
            i = n if j < 0 else j
            continue
        if command.startswith("\\\n", i):
            i += 2
            continue
        op = REDIRECT.match(command, i)
        if op:
            if in_word and not word.isdigit():
                words.append(word)
            word, in_word = "", False
            target, i = _word(command, op.end())
            if op.group() in ("<<", "<<-"):
                heredocs.append((target, op.group() == "<<-"))
            continue
        if c in "()":
            # A subshell: ( and ) come back as one-word segments so main() can scope a cd.
            if in_word:
                words.append(word)
            word, in_word = "", False
            if words:
                segs.append(words)
            words = []
            segs.append([c])
            i += 1
            continue
        sep = next((s for s in SEPARATORS if command.startswith(s, i)), None)
        if sep:
            if in_word:
                words.append(word)
            word, in_word = "", False
            if words:
                segs.append(words)
            words = []
            i += len(sep)
            if sep == "\n":
                for delim, strip_tabs in heredocs:
                    i = _skip_heredoc(command, i, delim, strip_tabs)
                heredocs.clear()
            continue
        text, i = _unit(command, i)
        word += text
        in_word = True
    if in_word:
        words.append(word)
    if words:
        segs.append(words)
    return segs


def git_out(cwd: str, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", cwd, *args], capture_output=True,
                              text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def default_branch(cwd: str) -> set[str]:
    ref = git_out(cwd, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return {ref.split("/", 1)[1]} if "/" in ref else {"main", "master"}


def resolve(cwd: str | None, path: str) -> str | None:
    """Where `cd <path>` or `git -C <path>` lands from cwd, or None when the guard cannot
    know: a variable, a substitution, `cd -`, or a relative path from an unknown place."""
    if path == "-" or "$" in path or "`" in path:
        return None
    path = os.path.expanduser(path)
    if os.path.isabs(path):
        return os.path.normpath(path)
    return os.path.normpath(os.path.join(cwd, path)) if cwd else None


def move(cwd: str | None, path: str, feed: Feed) -> tuple[str | None, Feed]:
    """Where a cd, git -C or env -C to `path` lands. A directory xargs names is unread until an
    absolute path follows it."""
    if feed.writes(path):
        return cwd, feed._replace(elsewhere=True)
    if os.path.isabs(os.path.expanduser(path)):
        feed = feed._replace(elsewhere=False)
    return resolve(cwd, path), feed


def main_only(cwd: str) -> bool:
    origin = git_out(cwd, "remote", "get-url", "origin").removesuffix(".git")
    return re.split(r"[/:]", origin)[-1] in MAIN_ONLY_REPOS


def config_read(args: list[str]) -> bool:
    """git config only reading a key: --get and its kin, the `get` subcommand, or a bare key
    with no value. Anything else that names core.hooksPath may write it."""
    opts = [a.split("=", 1)[0] for a in args if a.startswith("-")]
    words = [a for a in args if not a.startswith("-")]
    if any(o in CONFIG_WRITES for o in opts):
        return False
    if words[:1] == ["get"] or any(o in CONFIG_READS for o in opts):
        return True
    return len(words) == 1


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


def parse_worktree_path(args: list[str]) -> str | None:
    """The <path> of `git worktree add [options] <path> [<commit-ish>]`."""
    skip = False
    for i, tok in enumerate(args):
        if skip:
            skip = False
            continue
        if tok == "--":
            return args[i + 1] if i + 1 < len(args) else None
        if tok in WORKTREE_ADD_WITH_VALUE or re.fullmatch(r"-[A-Za-z]*[bB]", tok):
            skip = True
            continue
        if not tok.startswith("-"):
            return tok
    return None


def parse_tag_name(args: list[str]) -> str | None:
    """The <name> of a `git tag` that creates one, else None: listing, deleting and verifying
    create nothing."""
    skip = False
    for tok in args:
        if skip:
            skip = False
            continue
        if tok in TAG_NOT_CREATING or re.fullmatch(r"-[A-Za-z]*[ldvn][0-9]*", tok):
            return None
        if tok in TAG_OPTS_WITH_VALUE or re.fullmatch(r"-[A-Za-z]*[mFu]", tok):
            skip = True
            continue
        if not tok.startswith("-"):
            return tok
    return None


def check_push(args: list[str], cwd: str, new_worktrees: dict[str, str],
               new_tags: set[tuple[str, str]], feed: Feed) -> None:
    # A worktree added earlier on this line does not exist yet: ask its repo about the remote
    # and the branches. Neither can say which branch the new worktree has checked out.
    repo = cwd
    current: str | None = None
    if os.path.isdir(cwd):
        current = git_out(cwd, "branch", "--show-current")
    else:
        repo = new_worktrees.get(cwd, cwd)
    positional = []
    deleting = False
    skip = False
    for tok in args:
        if skip:
            skip = False
            continue
        if tok == "--no-verify":
            deny("git push --no-verify skips the pre-push hook. Fix what it reported.")
        if tok in ("-f", "--force", "--mirror", "--all", "--branches") or tok.startswith("--force"):
            deny(f"git push {tok}: never force, never push every branch. A diverged branch "
                 "is merged, not overwritten; see ship's checks.md.")
        if re.fullmatch(r"-[A-Za-z]+", tok) and "f" in tok:
            deny("git push -f: never force. A diverged branch is merged, not overwritten.")
        if tok == "--delete" or (re.fullmatch(r"-[A-Za-z]+", tok) and "d" in tok):
            deleting = True
        if tok in PUSH_OPTS_WITH_VALUE:
            skip = True
            continue
        if not tok.startswith("-"):
            positional.append(tok)
    refspecs = positional[1:]
    if any(r.startswith("+") for r in refspecs):
        deny("A '+' refspec is a force push. Never force.")
    if not refspecs and (feed.appends or feed.elsewhere):
        return
    for spec in refspecs or ["HEAD"]:
        src, colon, dst = spec.partition(":")
        if not colon:
            dst = src
        if feed.writes(dst) or (dst == "HEAD" and feed.elsewhere):
            continue
        if dst == "HEAD":
            if current is None:
                deny(f"{cwd} does not exist yet, so the guard cannot tell which branch this "
                     "push sends. Name it: git -C <path> push origin HEAD:refs/heads/<branch>")
            dst = current
        deleting_this = deleting or (colon and src == "")
        # A bare `git push origin <tag>` pushes the tag. With a colon, git matches an
        # unqualified destination against origin's refs first, so `<tag>:main` moves the main
        # branch: only an explicit refs/tags/ destination counts as a tag there. A name that is
        # both a local tag and a local branch counts as the branch.
        if dst.startswith("refs/tags/") or (
                not colon and src != "HEAD"
                and ((cwd, src) in new_tags
                     or git_out(repo, "rev-parse", "--verify", "--quiet", f"refs/tags/{src}"))
                and not git_out(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{src}")):
            continue
        branch = dst.removeprefix("refs/heads/")
        if not branch:
            continue
        if deleting_this:
            if branch in LONG_LIVED:
                deny(f"Deleting {branch} from origin: it is a long-lived branch "
                     "(manage-tickets/github.md, Branch flow).")
            continue
        if branch in default_branch(repo) and not main_only(repo):
            deny(f"Push to {branch}, the default branch. Everything reaches it through a "
                 "promotion PR merged with --merge (manage-tickets/github.md, Branch flow).")
        if branch not in LONG_LIVED and not branch.startswith(PUSHABLE_PREFIX):
            deny(f"Push of {branch}: ticket branches stay on this machine, and only main and "
                 "development live on origin. ship merges the branch into the target "
                 "(development, or main in a main-only repo) and pushes that "
                 "(manage-tickets/github.md, Branch flow).")


def check_gh(args: list[str]) -> None:
    if args[:2] == ["pr", "merge"]:
        for tok in args[2:]:
            if tok in ("--squash", "-s", "--rebase", "-r"):
                deny("Squash and rebase merges rewrite the commits the issue timelines point "
                     "at. Merge with --merge (manage-tickets/github.md).")


def check_segment(words: list[str], cwd: str | None, new_worktrees: dict[str, str],
                  new_tags: set[tuple[str, str]], feed: Feed) -> None:
    toks = list(words)
    while toks and ASSIGNMENT.fullmatch(toks[0]):
        name = toks.pop(0).split("=", 1)[0]
        if name in BYPASS_ENV:
            deny(f"{name}= switches git hooks off. Fix what the hook reported instead.")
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
            cwd, feed = move(cwd, value, feed)
        i += 2 if value else 1
    if i >= len(toks):
        return
    sub, rest = toks[i], toks[i + 1:]
    if "--no-verify" in rest and sub in ("merge", "rebase", "cherry-pick", "revert", "am"):
        deny(f"git {sub} --no-verify skips the commit-msg hook. Fix what it reported.")
    if sub == "config" and any(t.lower() == "core.hookspath" for t in rest) and not config_read(rest):
        deny("Changing core.hooksPath disables the installed hooks. Hooks are setup's to change.")
    if sub == "commit":
        check_commit(rest)
    if sub == "worktree" and rest[:1] == ["add"] and cwd is not None:
        path = parse_worktree_path(rest[1:])
        target = resolve(cwd, path) if path else None
        if target:
            new_worktrees[target] = cwd
    if sub == "tag" and cwd is not None:
        name = parse_tag_name(rest)
        if name:
            new_tags.add((cwd, name))
    if sub == "push":
        if cwd is None:
            deny("This push follows a cd the guard cannot resolve (a variable, `cd -`, popd), so "
                 "it cannot tell which repo it pushes. Name the repo: git -C <path> push ...")
        check_push(rest, cwd, new_worktrees, new_tags, feed)


def split_options(toks: list[str], takes_value: set[str], attached_only: set[str],
                  splits: set[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """A wrapper's leading options as (name, value), and the words after them. The value of an
    option in `splits` (env -S) is itself split into words that are read in its place."""
    options, i = [], 0
    while i < len(toks) and toks[i].startswith("-"):
        tok = toks[i]
        i += 1
        if tok in ("--", "-"):  # a lone - is env's -i and ends its options
            break
        before = len(options)
        if tok.startswith("--"):
            name, attached, value = tok.partition("=")
            if not attached and name in takes_value and i < len(toks):
                value = toks[i]
                i += 1
            options.append((name, value))
        else:
            for j in range(1, len(tok)):
                name, value = "-" + tok[j], ""
                if name in takes_value or name in attached_only:
                    value = tok[j + 1:]
                    if not value and name in takes_value and i < len(toks):
                        value = toks[i]
                        i += 1
                    options.append((name, value))
                    break
                options.append((name, value))
        if len(options) > before and options[-1][0] in splits:
            toks, i = [w for seg in segments(options[-1][1]) for w in seg] + toks[i:], 0
    return options, toks[i:]


def unwrap(words: list[str], cwd: str | None, feed: Feed
           ) -> tuple[list[str], list[str], str | None, bool, Feed]:
    """Past the keywords, assignments and wrappers of a simple command: the assignments, the
    command that really runs, the directory it runs in, whether it runs in another process and
    what of it is unread."""
    env: list[str] = []
    external = False
    while words:
        if ASSIGNMENT.fullmatch(words[0]):
            env.append(words[0])
            words = words[1:]
            continue
        if words[0] in KEYWORDS:
            words = words[1:]
            continue
        name = os.path.basename(words[0])
        if name not in WRAPPERS:
            break
        options, words = split_options(
            words[1:], WRAPPERS[name], XARGS_ATTACHED if name == "xargs" else set(),
            {"-S", "--split-string"} if name == "env" else set())
        external = external or name not in SHELL_WRAPPERS
        for option, value in options:
            if option in REPORT_ONLY.get(name, ()):
                return env, [], cwd, external, feed
            if (name, option) in {("env", "-C"), ("env", "--chdir"),
                                  ("sudo", "-D"), ("sudo", "--chdir")}:
                cwd, feed = move(cwd, value, feed)
        if name == "timeout":
            words = words[1:]  # the duration
        if name == "xargs":
            replaced = [value or "{}" for option, value in options
                        if option in ("-I", "-i", "--replace")]
            feed = (feed._replace(marks=feed.marks + (replaced[-1],)) if replaced
                    else feed._replace(appends=True))
    return env, words, cwd, external, feed


def shell_string(args: list[str]) -> str | None:
    """The command string of `bash -c` or `sh -c`, from the words after the shell's name."""
    runs, i = False, 0
    while i < len(args) and args[i].startswith(("-", "+")):
        tok = args[i]
        i += 1
        if tok == "--":
            break
        if tok.startswith("--"):
            i += tok in ("--rcfile", "--init-file")
            continue
        runs = runs or (tok.startswith("-") and "c" in tok)
        i += tok.count("o") + tok.count("O")  # each takes the next word
    return args[i] if runs and i < len(args) else None


def walk(command: str, cwd: str | None, feed: Feed = Feed()
         ) -> Iterator[tuple[list[str], str | None, Feed]]:
    """Each command the line really runs, with the directory it runs in: a cd or pushd moves it for
    the rest of the line, and a ( ) subshell or a nested shell gives it back. An unresolvable target
    is None. A command's assignments come first, as words of their own."""
    subshells: list[tuple[str | None, Feed]] = []
    for words in segments(command):
        if words == ["("]:
            subshells.append((cwd, feed))
            continue
        if words == [")"]:
            cwd, feed = subshells.pop() if subshells else (cwd, feed)
            continue
        env, words, where, external, fed = unwrap(
            [w for w in words if w not in ("{", "}")], cwd, feed)
        if env:
            yield env, cwd, fed
        if not words:
            continue
        if words[0] in ("cd", "pushd", "popd"):
            if not external:
                args = [w for w in words[1:] if w not in ("-L", "-P", "-e", "-@", "--")]
                if words[0] == "popd":
                    cwd = None
                else:
                    cwd, feed = move(cwd, args[0] if args else "~", fed)
            continue
        script = shell_string(words[1:]) if os.path.basename(words[0]) in SHELLS else None
        if script is None:
            yield words, where, fed
            continue
        if fed.marks or fed.appends:
            # What xargs feeds a shell reaches its script as $1, $@ and the like.
            fed = fed._replace(marks=fed.marks + ("$",), appends=False)
        yield from walk(script, where, fed)


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if event.get("tool_name") != "Bash":
        return
    command = (event.get("tool_input") or {}).get("command", "")
    # Worktrees that a git worktree add earlier on the line creates: path -> the repo it ran in.
    new_worktrees: dict[str, str] = {}
    # Tags that a git tag earlier on the line creates: (the directory it ran in, name).
    new_tags: set[tuple[str, str]] = set()
    for words, cwd, feed in walk(command, event.get("cwd") or os.getcwd()):
        check_segment(words, cwd, new_worktrees, new_tags, feed)


if __name__ == "__main__":
    main()
