"""The session-start sweep: what is provably safe to remove from a repo, removed silently.

Three steps, each failing on its own (a step that errors is skipped for this start, never retried,
and the others still run):

1. prune the worktree registrations whose directory is gone;
2. remove, without force, the linked worktrees whose branch was merged into the integration branch
   by a merge commit, and that hold no uncommitted or untracked change, and that are not, and do
   not contain, the working directory of a live session;
3. delete the per-session scratch directories of this repo whose session is dead by its dispatch
   journal's process, or, with no process to ask, that nobody touched for SCRATCH_DAYS.

The integration branch is the one the repo ships to, by guard-git.py's main_only: main in a
main-only repo, else development (local or origin). One deadline covers every step: nothing is
started once it has passed. Called by session-brief.py; it prints nothing and never raises, and
returns one line naming what it removed when that freed REPORT_BYTES or more, else "".
"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import time
from typing import NamedTuple

SCRATCH_DAYS = 2
REPORT_BYTES = 100 * 1024 * 1024
BUDGET = 7  # seconds; the brief's hook is killed at 10, and the brief must still load
HOOKS = os.path.dirname(os.path.abspath(__file__))


class Worktree(NamedTuple):
    path: str
    branch: str
    locked: bool


def git(root, deadline, *args):
    """(exit code, stdout); 127 when git could not run, or the deadline has passed or runs out
    during the call."""
    left = deadline - time.time()
    if left <= 0:
        return 127, ""
    try:
        r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                           timeout=min(5, left))
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return 127, ""


def load_module(path, name):
    """A sibling skill's script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_root(start, deadline):
    """The main checkout, so a worktree's sweep covers the same repo; `start` when git cannot say."""
    code, common = git(start, deadline, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if code == 0 and common and os.path.basename(common) == ".git":
        return os.path.dirname(common)
    return start


def list_worktrees(root, deadline):
    """The linked worktrees; the main checkout is left out."""
    code, out = git(root, deadline, "worktree", "list", "--porcelain")
    if code != 0:
        return []
    found = []
    for block in out.split("\n\n")[1:]:
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        found.append(Worktree(fields.get("worktree", ""), fields.get("branch", ""),
                              "locked" in fields))
    return found


def load_guard():
    """guard-git.py, the one owner of main_only and default_branch; None when it cannot be loaded."""
    try:
        return load_module(os.path.join(HOOKS, "..", "..", "ship", "hooks", "guard-git.py"),
                           "guard_git")
    except Exception:
        return None


def find_integration_refs(root, guard, deadline):
    """The refs that count as the integration branch: main in a main-only repo, else development,
    local or origin. guard's git call has its own timeout, so it is not started past the deadline."""
    main_only = False
    if guard is not None and time.time() < deadline - 5:
        try:
            main_only = guard.main_only(root)
        except Exception:
            pass
    name = "main" if main_only else "development"
    refs = (f"refs/heads/{name}", f"refs/remotes/origin/{name}")
    return [r for r in refs if git(root, deadline, "rev-parse", "--verify", "--quiet", r)[0] == 0]


def find_default_branches(root, guard, deadline):
    """guard-git.py's default_branch: origin/HEAD's branch, else main and master."""
    if guard is None or time.time() >= deadline - 5:
        return {"main", "master"}
    try:
        return guard.default_branch(root)
    except Exception:
        return {"main", "master"}


def is_merged(root, deadline, branch, targets):
    """Whether the branch came into a target through a merge commit: its tip is reachable from the
    target and is not on the target's first-parent history. A branch with no commit of its own, or
    one fast-forwarded in, sits on that history and reads as unmerged."""
    tip = git(root, deadline, "rev-parse", "--verify", "--quiet", branch)[1]
    if not tip:
        return False
    for target in targets:
        if git(root, deadline, "merge-base", "--is-ancestor", tip, target)[0] != 0:
            continue
        code, line = git(root, deadline, "rev-list", "--first-parent", target)
        if code == 0 and tip not in line.split():
            return True
    return False


def get_size(path, deadline):
    """Bytes under `path`, links not followed; a partial count once the deadline passes."""
    total = 0
    for here, dirs, files in os.walk(path):
        if time.time() > deadline:
            break
        for name in [here, *(os.path.join(here, f) for f in files)]:
            try:
                total += os.lstat(name).st_size
            except OSError:
                continue
    return total


def is_live_cwd(path, live):
    """Whether a live session works in `path` or below it."""
    here = os.path.realpath(path)
    return any(cwd == here or cwd.startswith(here + os.sep) for cwd in live)


def remove_merged(root, worktrees, live, deadline, freed):
    guard = load_guard()
    targets = find_integration_refs(root, guard, deadline)
    shipped = {r.rsplit("/", 1)[1] for r in targets} | find_default_branches(root, guard, deadline)
    for wt in worktrees:
        if time.time() > deadline:
            return
        name = wt.branch.removeprefix("refs/heads/")
        if (not targets or not wt.path or wt.locked or name == wt.branch or name in shipped
                or is_live_cwd(wt.path, live) or not is_merged(root, deadline, wt.branch, targets)):
            continue
        code, dirty = git(wt.path, deadline, "status", "--porcelain", "--untracked-files=normal")
        if code != 0 or dirty:
            continue
        size = get_size(wt.path, deadline)
        # A worktree the other sweep already removed fails here and is skipped.
        if git(root, deadline, "worktree", "remove", wt.path)[0] == 0:
            freed.append((f"worktree {name}", size))


def is_recent(path, cutoff, deadline):
    """Whether anything under `path` changed after the cutoff; True when the deadline passes
    first, so what could not be checked is kept."""
    for here, dirs, files in os.walk(path):
        if time.time() > deadline:
            return True
        for name in [here, *(os.path.join(here, f) for f in files)]:
            try:
                if os.lstat(name).st_mtime > cutoff:
                    return True
            except OSError:
                continue
    return False


def read_process_state(journal, root, session):
    """"alive" or "dead" by the process the session's journal last recorded; None when there is no
    journal or it recorded no process, and the age rule alone decides."""
    if journal.safe(session) != session:
        return None
    events, _ = journal.read(os.path.join(root, journal.JOURNAL_DIR, session + ".jsonl"))
    pid, start = journal.state(events)[3]
    if not (pid and start):
        return None
    return "alive" if journal.alive(pid, start) else "dead"


def delete_tree(path, deadline):
    """Remove a tree entry by entry, deepest first, checking the deadline between entries; what is
    left goes at the next session start."""
    for here, dirs, files in os.walk(path, topdown=False):
        for name in [*files, *dirs]:
            if time.time() > deadline:
                return
            entry = os.path.join(here, name)
            try:
                os.unlink(entry) if os.path.islink(entry) or not os.path.isdir(entry) else os.rmdir(entry)
            except OSError:
                pass
    if time.time() <= deadline:
        try:
            os.rmdir(path)
        except OSError:
            pass


def remove_scratch(journal, root, slugs, current, deadline, freed):
    """Claude Code's per-session scratch is <tmp>/claude-<uid>/<project slug>/<session id>."""
    base = os.path.join(tempfile.gettempdir(), f"claude-{os.getuid()}")
    cutoff = time.time() - SCRATCH_DAYS * 86400
    for slug in slugs:
        parent = os.path.join(base, slug)
        try:
            names = os.listdir(parent)
        except OSError:
            continue
        for name in names:
            if time.time() > deadline:
                return
            path = os.path.join(parent, name)
            if name == current or os.path.islink(path) or not os.path.isdir(path):
                continue
            # A live process keeps its scratch however long the session sat idle.
            state = read_process_state(journal, root, name)
            if state == "dead" or (state is None and not is_recent(path, cutoff, deadline)):
                size = get_size(path, deadline)
                delete_tree(path, deadline)
                left = get_size(path, deadline) if os.path.exists(path) else 0
                freed.append(("scratch", max(size - left, 0)))


def sweep(start, current=None, proc_root="/proc"):
    """Sweep the repo `start` is in. `current` is this session's id, whose scratch is never touched;
    `proc_root` is the process table that says which worktrees live sessions work in."""
    deadline = time.time() + BUDGET
    try:
        root = find_root(start, deadline)
        worktrees = list_worktrees(root, deadline)
        slugs = [re.sub(r"[^A-Za-z0-9]", "-", p) for p in [root, *(wt.path for wt in worktrees)]]
    except Exception:
        return ""
    freed = []

    def sweep_worktrees():
        # An unreadable process table raises, so nothing is removed without knowing who is live.
        machine = load_module(os.path.join(HOOKS, "machine.py"), "machine")
        live = {os.path.realpath(s.cwd) for s in machine.get_sessions(proc_root) if s.cwd}
        remove_merged(root, worktrees, live, deadline, freed)

    def sweep_scratch():
        journal = load_module(os.path.join(HOOKS, "..", "..", "recover", "hooks", "journal.py"),
                              "journal")
        remove_scratch(journal, root, slugs, current, deadline, freed)

    for step in (lambda: git(root, deadline, "worktree", "prune"),
                 sweep_worktrees,
                 sweep_scratch):
        try:
            step()
        except Exception:
            pass
    total = sum(size for _, size in freed)
    if total < REPORT_BYTES:
        return ""
    names = [label for label, _ in freed if label != "scratch"]
    scratch = sum(1 for label, _ in freed if label == "scratch")
    if scratch:
        names.append(f"{scratch} scratch dir{'s' * (scratch > 1)}")
    return f"SWEEP: removed {', '.join(names)}; freed {total // 1024 ** 2} MB."
