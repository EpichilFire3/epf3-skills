"""The session-start sweep: what the cleanup policy (../cleanup-policy.md) lets a session start
remove unasked, removed, and the space it freed returned as one line when that is a lot.

Four steps, each failing on its own (a step that errors is skipped for this start, never retried,
and the others still run):

1. prune the worktree registrations whose directory is gone;
2. remove, without force, the linked worktrees that hold no uncommitted or untracked change and
   are not, and do not contain, the working directory of a live session, when their branch was
   merged into the integration branch by a merge commit, or is not merged and the worktree has
   been idle UNMERGED_IDLE_DAYS (the branch is kept, locally and on the remote);
3. remove the empty folders left under the worktree root;
4. delete the per-session scratch directories of this repo whose session is dead by its dispatch
   journal's process, or, with no process to ask, that nobody touched for SCRATCH_DAYS.

The integration branch is the one the repo ships to, by guard-git.py's main_only: main in a
main-only repo, else development (local or origin). One deadline covers every step: nothing is
started once it has passed. Called by session-brief.py; it prints nothing and never raises, and
returns one line naming what it removed when that freed REPORT_BYTES or more, else "". Sizes are
the disk a file takes (st_blocks * 512, as du reports) and MB is 10**6 bytes.

list_leftovers then reports what the sweep left: the linked worktrees still registered, dirty ones
listed apart from the clean ones and marked, when they total over LEFTOVER_GB or one is idle (no
commit and no change to a file the repo does not ignore for IDLE_DAYS), and the working folders over
BIG_FOLDER_GB, at most once a day per repo. On the same run one line names each sibling repo (a main
checkout in this repo's parent directory) that crosses either trigger. It only reads; removing what
it lists is the user's word. It shares the sweep's deadline, and stops sooner at its own.

`python3 sweep.py live <path>` prints live, free or unknown: whether a live session works in or
below `path`. `ship`'s cleanup asks it before it removes a worktree.
"""
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from typing import NamedTuple

SCRATCH_DAYS = 2
REPORT_BYTES = 100_000_000  # bytes of disk, 100 MB
LEFTOVER_GB = 2
IDLE_DAYS = 7
UNMERGED_IDLE_DAYS = 30
BIG_FOLDER_GB = 1
WORKTREE_ROOT = ".worktrees"
WORK_FOLDERS = tuple("." + name for name in (
    "brainstorm", "research", "experiment", "recon", "spec", "implement", "implement-tests",
    "run-tests", "wizard", "devops", "ship", "diagnose", "dispatch", "oneshot"))
LEFTOVER_BUDGET = 3  # seconds of the brief's deadline the leftover check may use
BUDGET = 7  # seconds; the brief's hook is killed at 10, and the brief must still load
HOOKS = os.path.dirname(os.path.abspath(__file__))
POLICY = os.path.join(os.path.dirname(HOOKS), "cleanup-policy.md")


class Freed(NamedTuple):
    label: str    # "scratch" or "worktree <branch>" for what is fully gone; "" for bytes of a tree cut short
    size: int     # bytes of disk
    exact: bool   # False when size is a lower bound


class Worktree(NamedTuple):
    path: str
    branch: str
    locked: bool


class Leftover(NamedTuple):
    wt: Worktree
    size: int            # bytes of disk, complete
    commit: int | None   # unix time of HEAD's last commit; None when unread
    idle: bool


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
    """The linked worktrees, the main checkout left out; None when git could not list them."""
    code, out = git(root, deadline, "worktree", "list", "--porcelain")
    if code != 0:
        return None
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


def find_integration_refs(root, main_only, deadline):
    """The refs that count as the integration branch: main in a main-only repo, else development,
    local or origin."""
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


def scan(path, deadline, visit):
    """Call visit(lstat) for `path` and everything under it, links not followed, until visit
    returns True or the deadline passes. True when the walk ran to its end."""
    for here, dirs, files in os.walk(path):
        if time.time() > deadline:
            return False
        for name in [here, *(os.path.join(here, f) for f in files)]:
            try:
                if visit(os.lstat(name)):
                    return False
            except OSError:
                continue
    return True


def disk_bytes(st):
    return st.st_blocks * 512


def get_size(path, deadline):
    """(bytes of disk under `path`, whether the count is complete); partial once the deadline
    passes."""
    total = 0

    def add(st):
        nonlocal total
        total += disk_bytes(st)

    complete = scan(path, deadline, add)
    return total, complete


def is_live_cwd(path, live):
    """Whether a live session works in `path` or below it."""
    here = os.path.realpath(path)
    return any(cwd == here or cwd.startswith(here + os.sep) for cwd in live)


def find_live_dirs(proc_root):
    """The real working directories of the live Claude sessions; None when one cannot be read,
    which leaves liveness unknown. Raises when the process table cannot be listed. get_sessions
    makes a git call per live process, so callers start it only with time to spare."""
    machine = load_module(os.path.join(HOOKS, "machine.py"), "machine")
    sessions = machine.get_sessions(proc_root)
    if any(not s.cwd for s in sessions):
        return None
    return {os.path.realpath(s.cwd) for s in sessions}


def is_clean(path, deadline):
    """Whether the worktree has no tracked change and no untracked file that is not ignored."""
    code, dirty = git(path, deadline, "status", "--porcelain", "--untracked-files=normal")
    return code == 0 and not dirty


def remove_worktree(root, wt, label, deadline, freed):
    # Sizing gets half of what is left, so the removal always has time.
    size, exact = get_size(wt.path, time.time() + max(deadline - time.time(), 0) / 2)
    # A worktree the other sweep already removed fails here and is skipped.
    if git(root, deadline, "worktree", "remove", wt.path)[0] == 0:
        freed.append(Freed(label, size, exact))


def remove_worktrees(root, main_only, worktrees, live, deadline, freed):
    """Clean merged worktrees first, then the clean unmerged ones idle UNMERGED_IDLE_DAYS: that
    scan reads every file, so it must not starve the cheap removals. A detached worktree holds no
    branch to keep, and a locked one cannot go without force; both are left to the user."""
    guard = load_guard()
    targets = find_integration_refs(root, main_only, deadline)
    shipped = {r.rsplit("/", 1)[1] for r in targets} | find_default_branches(root, guard, deadline)
    candidates = [wt for wt in worktrees
                  if targets and wt.path and not wt.locked and wt.branch.startswith("refs/heads/")
                  and wt.branch.removeprefix("refs/heads/") not in shipped
                  and not is_live_cwd(wt.path, live)]
    merged = [wt for wt in candidates if is_merged(root, deadline, wt.branch, targets)]
    for wt in merged:
        if time.time() > deadline:
            return
        if is_clean(wt.path, deadline):
            remove_worktree(root, wt, f"worktree {wt.branch.removeprefix('refs/heads/')}", deadline, freed)
    for wt in candidates:
        if time.time() > deadline:
            return
        if (wt not in merged and is_clean(wt.path, deadline)
                and is_idle(wt.path, last_commit(wt.path, deadline), deadline, UNMERGED_IDLE_DAYS)):
            name = wt.branch.removeprefix("refs/heads/")
            remove_worktree(root, wt, f"worktree {name} (unmerged, branch kept)", deadline, freed)


def prune_empty(path, deadline):
    """Remove the empty folders under `path`, deepest first: the parent a slash-named branch's
    worktree left behind. A folder holding .git is a worktree and is never entered."""
    try:
        names = os.listdir(path)
    except OSError:
        return
    for name in names:
        child = os.path.join(path, name)
        if time.time() > deadline:
            return
        if os.path.islink(child) or not os.path.isdir(child) or os.path.lexists(os.path.join(child, ".git")):
            continue
        prune_empty(child, deadline)
        try:
            os.rmdir(child)  # refuses a folder that holds anything
        except OSError:
            pass


def is_recent(path, cutoff, deadline):
    """Whether anything under `path` changed after the cutoff; True when the deadline passes
    first, so what could not be checked is kept."""
    return not scan(path, deadline, lambda st: st.st_mtime > cutoff)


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
    left goes at the next session start. (bytes of disk freed, whether `path` is gone)."""
    freed = 0
    for here, dirs, files in os.walk(path, topdown=False):
        for name in [*files, *dirs]:
            if time.time() > deadline:
                return freed, False
            entry = os.path.join(here, name)
            try:
                blocks = disk_bytes(os.lstat(entry))
                os.unlink(entry) if os.path.islink(entry) or not os.path.isdir(entry) else os.rmdir(entry)
                freed += blocks
            except OSError:
                pass
    if time.time() > deadline:
        return freed, False
    try:
        blocks = disk_bytes(os.lstat(path))
        os.rmdir(path)
        return freed + blocks, True
    except OSError:
        return freed, not os.path.lexists(path)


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
                size, gone = delete_tree(path, deadline)
                freed.append(Freed("scratch" if gone else "", size, True))


def sweep(start, current=None, proc_root="/proc", main_only=False, deadline=None):
    """Sweep the repo `start` is in. `current` is this session's id, whose scratch is never touched;
    `proc_root` is the process table that says which worktrees live sessions work in; `main_only`
    is the caller's answer for the repo; `deadline` is the caller's, BUDGET from now when absent."""
    deadline = deadline or time.time() + BUDGET
    try:
        root = find_root(start, deadline)
        worktrees = list_worktrees(root, deadline) or []
        slugs = [re.sub(r"[^A-Za-z0-9]", "-", p) for p in [root, *(wt.path for wt in worktrees)]]
    except Exception:
        return ""
    freed = []

    def sweep_worktrees():
        # Nothing is removed without knowing who is live, and an unreadable process table raises.
        if time.time() >= deadline - 5:
            return
        live = find_live_dirs(proc_root)
        if live is not None:
            remove_worktrees(root, main_only, worktrees, live, deadline, freed)

    def sweep_scratch():
        journal = load_module(os.path.join(HOOKS, "..", "..", "recover", "hooks", "journal.py"),
                              "journal")
        remove_scratch(journal, root, slugs, current, deadline, freed)

    for step in (lambda: git(root, deadline, "worktree", "prune"),
                 sweep_worktrees,
                 lambda: prune_empty(os.path.join(root, WORKTREE_ROOT), deadline),
                 sweep_scratch):
        try:
            step()
        except Exception:
            pass
    total = sum(f.size for f in freed)
    if total < REPORT_BYTES:
        return ""
    names = [f.label for f in freed if f.label.startswith("worktree")]
    scratch = sum(1 for f in freed if f.label == "scratch")
    if scratch:
        names.append(f"{scratch} scratch dir{'s' * (scratch > 1)}")
    atleast = "at least " * (not all(f.exact for f in freed))
    return f"SWEEP: removed {', '.join(names) or 'part of a scratch dir'}; freed {atleast}{total // 10 ** 6} MB."


def format_size(size):
    return f"{size / 1e9:.1f} GB" if size >= 1e9 else f"{size / 1e6:.0f} MB"


def describe(leftover, targets, deadline):
    """One leftover's line: branch, commits ahead of the integration branch, last commit, size."""
    wt = leftover.wt
    ahead = "?"
    if targets:
        code, count = git(wt.path, deadline, "rev-list", "--count", f"{targets[0]}..HEAD")
        ahead = count if code == 0 else "?"
    age = "?" if leftover.commit is None else f"{int((time.time() - leftover.commit) // 86400)}d ago"
    name = wt.branch.removeprefix("refs/heads/") or "(detached)"
    return (f"  {name}  {ahead} ahead  last commit {age}  {format_size(leftover.size)}  {wt.path}"
            + "  locked" * wt.locked)


def list_big_folders(root, deadline):
    """(folder, bytes of disk, whether the count is complete) for each working folder of the main
    checkout over BIG_FOLDER_GB. The deadline cuts a count short, never a folder's listing."""
    found = []
    for name in WORK_FOLDERS:
        path = os.path.join(root, name)
        if os.path.isdir(path) and not os.path.islink(path):
            size, complete = get_size(path, deadline)
            if size > BIG_FOLDER_GB * 1e9:
                found.append((name, size, complete))
    return found


def read_days(state):
    try:
        with open(state, encoding="utf-8") as f:
            days = json.load(f)
    except (OSError, ValueError):
        return {}
    return days if isinstance(days, dict) else {}


def write_days(state, days):
    """Atomically, and only for repos that still exist."""
    days = {repo: day for repo, day in days.items() if os.path.isdir(repo)}
    os.makedirs(os.path.dirname(state), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(state), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(days, f)
    os.replace(tmp, state)


def last_commit(path, deadline):
    """Unix time of HEAD's last commit in the worktree, None when git could not say."""
    code, stamp = git(path, deadline, "log", "-1", "--format=%ct")
    return int(stamp) if code == 0 and stamp.isdigit() else None


def is_idle(path, commit, deadline, days=IDLE_DAYS):
    """Whether the worktree's branch has had no commit since `commit` and no tracked or untracked
    file has changed for `days`; ignored files do not count. False when the deadline passes
    first, so what could not be checked is not called idle."""
    cutoff = time.time() - days * 86400
    if commit is None or commit > cutoff:
        return False
    code, names = git(path, deadline, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if code != 0:
        return False
    for name in filter(None, names.split("\0")):
        if time.time() > deadline:
            return False
        try:
            if os.lstat(os.path.join(path, name)).st_mtime > cutoff:
                return False
        except OSError:
            continue  # a tracked file deleted in the tree has no mtime to count
    return True


def list_candidates(root, live, deadline):
    """The repo's linked worktrees a leftover check looks at: on disk, no live session in them. A
    locked one is among them: it cannot be removed without force, which is the user's to decide.
    None when git could not list the worktrees."""
    found = list_worktrees(root, deadline)
    if found is None:
        return None
    return [wt for wt in found if os.path.isdir(wt.path) and not is_live_cwd(wt.path, live)]


def size_leftovers(candidates, deadline):
    """(sized, unsized): each candidate sized and idle-checked in order until the deadline; every
    one it did not reach or finish is unsized."""
    sized, unsized = [], []
    for wt in candidates:
        size, complete = get_size(wt.path, deadline)
        if complete:
            commit = last_commit(wt.path, deadline)
            sized.append(Leftover(wt, size, commit, is_idle(wt.path, commit, deadline)))
        else:
            unsized.append(wt)
    return sized, unsized


def total_size(sized):
    return sum(item.size for item in sized)


def is_over_trigger(sized):
    return total_size(sized) > LEFTOVER_GB * 1e9 or any(item.idle for item in sized)


def find_siblings(root):
    """The main checkouts directly beside `root`: a directory with a .git directory, which a linked
    worktree (a .git file) is not."""
    parent = os.path.dirname(root)
    try:
        names = sorted(os.listdir(parent))
    except OSError:
        return []
    paths = [os.path.join(parent, n) for n in names]
    return [p for p in paths if p != root and os.path.isdir(os.path.join(p, ".git"))]


def list_leftovers(start, main_only=False, deadline=None, proc_root="/proc"):
    """The leftover listing and the other-repos line for the brief, "" when there is nothing to say.
    Never raises. Checked once a day per repo; the day counts as checked when the deadline ends the
    check early, but not when the process table or the worktree list could not be read. `deadline`
    is the brief's, shared with the sweep; the check stops at it or after LEFTOVER_BUDGET, the
    sooner. Every repo's worktrees are listed first, then sized, so a worktree the deadline cut off,
    a sibling's included, is named. A sibling that is not a repo or whose worktree list fails is
    left out without a word."""
    deadline = min(deadline or float("inf"), time.time() + LEFTOVER_BUDGET)
    try:
        root = find_root(start, deadline)
        guard_limits = load_module(os.path.join(HOOKS, "guard-limits.py"), "guard_limits")
        state = os.path.join(guard_limits.get_state_dir(), "leftovers.json")
        today = datetime.date.today().isoformat()
        days = read_days(state)
        if days.get(root) == today or time.time() >= deadline - 1:
            return ""
        live = find_live_dirs(proc_root)
        mine = list_candidates(root, live, deadline) if live is not None else None
        if mine is None:
            return ""
        days[root] = today
        write_days(state, days)
        listed = {sibling: list_candidates(sibling, live, deadline) for sibling in find_siblings(root)}
        sized, unsized = size_leftovers(mine, deadline)
        lines = []
        if is_over_trigger(sized):
            targets = find_integration_refs(root, main_only, deadline)
            dirty = [item for item in sized if not is_clean(item.wt.path, deadline)]
            clean = [item for item in sized if item not in dirty]
            lines = [f"LEFTOVER WORKTREES ({len(sized)}, {format_size(total_size(sized))}). Tell the "
                     f"user. The sweep removed what the cleanup policy ({POLICY}) lets it, so these "
                     "stay. Remove a clean one only on the user's word, with `git worktree remove "
                     "<path>` and no --force. A dirty or locked one only after two confirmations: "
                     "say what would be lost (`git -C <path> status --short`), try without --force "
                     "and, if git refuses, force only after the user confirms a second time."]
            for title, items, mark in (("Dirty, uncommitted work, never removed on its own:", dirty, "  dirty"),
                                       ("Clean:", clean, "")):
                if items:
                    lines += [title, *(describe(item, targets, deadline) + mark for item in items)]
        big = list_big_folders(root, deadline)
        if big:
            lines.append(f"WORKING FOLDERS OVER {BIG_FOLDER_GB} GB (nothing is deleted for size): " + ", ".join(
                f"{name} {'' if complete else 'at least '}{format_size(size)}"
                for name, size, complete in big))
        others = []
        for sibling, candidates in listed.items():
            if candidates is None:
                continue
            found, missed = size_leftovers(candidates, deadline)
            unsized += missed
            if is_over_trigger(found):
                bound = "at least " if missed else ""
                others.append(f"{os.path.basename(sibling)} ({bound}{len(found)}, "
                              f"{bound}{format_size(total_size(found))})")
        if others:
            lines.append("OTHER REPOS' LEFTOVER WORKTREES (count, size): " + ", ".join(others))
        if unsized:
            lines.append("Not sized in time: " + ", ".join(wt.path for wt in unsized))
        return "\n".join(lines)
    except Exception:
        return ""


def main(argv):
    """`live <path>`: live, free or unknown (the process table could not be read)."""
    if len(argv) != 3 or argv[1] != "live":
        print("usage: sweep.py live <path>", file=sys.stderr)
        return 2
    try:
        live = find_live_dirs("/proc")
    except OSError:
        live = None
    print("unknown" if live is None else "live" if is_live_cwd(argv[2], live) else "free")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
