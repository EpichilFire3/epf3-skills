"""Where epf3 keeps its working files: the one definition every hook and script reads.

A skill's working folder (ledgers, review packages, scratch) sits under the working root of the
main checkout, never in a worktree. Worktrees sit under the worktree root, each named after its
branch with every `/` replaced by `-`, so no nested parent folder is made. A reader names a folder
by its skill and takes the path from FOLDERS.

Hooks may not import setup-time code, so this lives with the hooks and is loaded by path, the
way they load each other. Standard library only; it prints nothing and never writes.
"""
import os
import subprocess
from typing import NamedTuple

WORKING_ROOT = ".epf3"
FOLDERS = {name: f"{WORKING_ROOT}/{name}" for name in (
    "brainstorm", "research", "experiment", "recon", "spec", "implement", "implement-tests",
    "run-tests", "wizard", "devops", "ship", "diagnose", "dispatch", "oneshot")}
WORKTREE_ROOT = ".worktrees"


def find_main_checkout(start, timeout=5):
    """The main checkout of the repo `start` is in, so an agent working in a worktree reaches the
    same working folders; `start` when git cannot say."""
    try:
        common = subprocess.run(["git", "-C", start, "rev-parse", "--path-format=absolute",
                                 "--git-common-dir"], capture_output=True, text=True,
                                timeout=timeout).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        common = ""
    if common and os.path.basename(common) == ".git":
        return os.path.dirname(common)
    return start


def get_work_dir(start, name):
    """The absolute working folder of a skill, in the main checkout of the repo `start` is in."""
    return os.path.join(find_main_checkout(start), FOLDERS[name])


class Worktree(NamedTuple):
    path: str
    branch: str   # "refs/heads/<name>"; "" for a detached head
    locked: bool


def parse_worktrees(porcelain):
    """The linked worktrees of `git worktree list --porcelain` output, the one parser of it: the
    first block, the main checkout, is left out."""
    found = []
    for block in porcelain.strip().split("\n\n")[1:]:
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        found.append(Worktree(fields.get("worktree", ""), fields.get("branch", ""), "locked" in fields))
    return found


def list_worktrees(start):
    """(path, branch) of each linked worktree of the repo `start` is in, the main checkout left
    out; the branch is "" for a detached head. None when git cannot list them."""
    try:
        out = subprocess.run(["git", "-C", start, "worktree", "list", "--porcelain"],
                             capture_output=True, text=True, timeout=5, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return [(wt.path, wt.branch) for wt in parse_worktrees(out)]


def is_work_folder(rel):
    """Whether `rel`, a path relative to the main checkout, is the working root or inside it. A
    prefix test: callers never keep a folder list of their own, so a skill added later is covered.
    The worktree root is not: what lies under it is code, not bookkeeping."""
    rel = rel.replace("\\", "/")
    return rel == WORKING_ROOT or rel.startswith(WORKING_ROOT + "/")
