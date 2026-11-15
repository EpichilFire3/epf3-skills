"""The session-start sweep: what is provably safe to remove from a repo, removed silently.

Three steps, each failing on its own (a step that errors is skipped for this start, never retried,
and the others still run):

1. prune the worktree registrations whose directory is gone;
2. remove, without force, the linked worktrees whose branch has commits of its own, all merged into
   the integration branch, and that hold no uncommitted or untracked change;
3. delete the per-session scratch directories of this repo whose session is dead by its dispatch
   journal's process, or, with no process to ask, that nobody touched for SCRATCH_DAYS.

The integration branch is the one the repo ships to: `development` when the repo has one, else the
default branch. Called by session-brief.py; it prints nothing and never raises.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

SCRATCH_DAYS = 2
BUDGET = 7  # seconds; the brief's hook is killed at 10, and the brief must still load


def git(root, *args, timeout=5):
    """(exit code, stdout); 127 when git could not run or ran out of time."""
    try:
        r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                           timeout=timeout)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return 127, ""


def load_journal():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "recover", "hooks",
                        "journal.py")
    sys.dont_write_bytecode = True  # the skills are linked: no __pycache__ in this checkout
    spec = importlib.util.spec_from_file_location("journal", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def worktrees(root):
    """The linked worktrees as dicts (path, branch, locked); the main checkout is left out."""
    code, out = git(root, "worktree", "list", "--porcelain")
    if code != 0:
        return []
    found = []
    for block in out.split("\n\n")[1:]:
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        found.append({"path": fields.get("worktree", ""), "branch": fields.get("branch", ""),
                      "locked": "locked" in fields})
    return found


def integration_refs(root):
    """The refs that count as the integration branch: development local and remote, else the
    default branch."""
    def existing(*refs):
        return [r for r in refs if git(root, "rev-parse", "--verify", "--quiet", r)[0] == 0]

    refs = existing("refs/heads/development", "refs/remotes/origin/development")
    if refs:
        return refs
    code, head = git(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    return existing(head) if code == 0 else existing("refs/heads/main", "refs/heads/master")


def has_own_commits(root, branch, targets):
    """Whether work was ever committed on the branch. A branch cut from the integration branch with
    nothing committed is an ancestor of it too, but it is work not yet started, not merged work.
    The branch's reflog says; one that has expired is told by its tip no longer being a target's."""
    code, log = git(root, "reflog", "show", "--format=%gs", branch)
    if code == 0 and log:
        return any(line.startswith("commit") for line in log.splitlines())
    tip = git(root, "rev-parse", branch)[1]
    return all(tip != git(root, "rev-parse", t)[1] for t in targets)


def remove_merged(root, deadline):
    targets = integration_refs(root)
    for wt in worktrees(root):
        if time.time() > deadline:
            return
        if not targets or not wt["path"] or wt["locked"] or not wt["branch"].startswith("refs/heads/"):
            continue
        if not any(git(root, "merge-base", "--is-ancestor", wt["branch"], t)[0] == 0
                   for t in targets) or not has_own_commits(root, wt["branch"], targets):
            continue
        code, dirty = git(wt["path"], "status", "--porcelain", "--untracked-files=normal")
        if code != 0 or dirty:
            continue
        # A worktree the other sweep already removed fails here and is skipped.
        git(root, "worktree", "remove", wt["path"], timeout=max(1, deadline - time.time()))


def is_recent(path, cutoff):
    for here, dirs, files in os.walk(path):
        for name in [here, *(os.path.join(here, f) for f in files)]:
            try:
                if os.lstat(name).st_mtime > cutoff:
                    return True
            except OSError:
                continue
    return False


def process_state(journal, root, session):
    """"alive" or "dead" by the process the session's journal last recorded; None when there is no
    journal or it recorded no process, and the age rule alone decides."""
    if journal.safe(session) != session:
        return None
    events, _ = journal.read(os.path.join(root, journal.JOURNAL_DIR, session + ".jsonl"))
    pid, start = journal.state(events)[3]
    if not (pid and start):
        return None
    return "alive" if journal.alive(pid, start) else "dead"


def remove_scratch(root, slugs, current):
    """Claude Code's per-session scratch is <tmp>/claude-<uid>/<project slug>/<session id>."""
    journal = load_journal()
    base = os.path.join(tempfile.gettempdir(), f"claude-{os.getuid()}")
    cutoff = time.time() - SCRATCH_DAYS * 86400
    for slug in slugs:
        parent = os.path.join(base, slug)
        try:
            names = os.listdir(parent)
        except OSError:
            continue
        for name in names:
            path = os.path.join(parent, name)
            if name == current or os.path.islink(path) or not os.path.isdir(path):
                continue
            # A live process keeps its scratch however long the session sat idle.
            state = process_state(journal, root, name)
            if state == "dead" or (state is None and not is_recent(path, cutoff)):
                shutil.rmtree(path, ignore_errors=True)


def sweep(start, current=None):
    """Sweep the repo `start` is in. `current` is this session's id, whose scratch is never touched."""
    deadline = time.time() + BUDGET
    try:
        root = load_journal().repo_root(start)
        slugs = [re.sub(r"[^A-Za-z0-9]", "-", p) for p in
                 [root, *(wt["path"] for wt in worktrees(root))]]
    except Exception:
        return
    for step in (lambda: git(root, "worktree", "prune"),
                 lambda: remove_merged(root, deadline),
                 lambda: remove_scratch(root, slugs, current)):
        try:
            step()
        except Exception:
            pass
