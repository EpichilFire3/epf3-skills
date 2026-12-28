#!/usr/bin/env python3
"""ship's merge and its push, for a ticket whose merge gate holds (SKILL.md, step 12).

    python3 merge.py <n> <branch> <target>

Adds a detached worktree at origin/<target>, so no checkout is disturbed, records it in the ticket's
ship ledger, merges the branch with --no-ff and the message of <n>.merge.md, and pushes the target.
It judges no gate. A push from here is not seen by guard-git.py, which reads only the command that
runs this script, so the script holds to its rules itself: main or development only, the default
branch only in a main-only repo, never forced, never past a hook.

Exit 0: merged and pushed, the merge SHA printed. 3: the push was refused because the target moved
(moved-target.md). 1: anything else, with git's output; nothing was pushed.
"""
import importlib.util
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load_module(path, name):
    """A sibling script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(cwd, *args):
    """The command's output; a failure ends the run with it."""
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=600)
    if r.returncode:
        sys.exit(f"git {args[0]} failed: {(r.stdout + r.stderr).strip()}")
    return r.stdout.strip()


def main(argv):
    if len(argv) != 3 or not argv[0].isdigit():
        sys.exit("usage: merge.py <n> <branch> <target>")
    number, branch, target = argv
    paths = load_module(os.path.join(HERE, "..", "setup-skills", "hooks", "paths.py"), "paths")
    guard = load_module(os.path.join(HERE, "hooks", "guard-git.py"), "guard_git")
    root = paths.find_main_checkout(os.getcwd())
    if target not in guard.LONG_LIVED or (target in guard.default_branch(root)
                                          and not guard.main_only(root)):
        sys.exit(f"refused: {target} is not a branch ship merges into here")
    ship = os.path.join(root, paths.FOLDERS["ship"])
    message = os.path.join(ship, number + ".merge.md")
    tree = os.path.join(root, ".worktrees", "merge-" + number)

    git(root, "fetch", "origin")
    base = git(root, "rev-parse", f"origin/{target}")
    git(root, "worktree", "add", "--detach", tree, base)
    with open(os.path.join(ship, number + ".md"), "a", encoding="utf-8") as ledger:
        ledger.write(f"Worktree: merge {tree}\n")  # ship's cleanup finds it by this line
    git(tree, "merge", "--no-ff", branch, "-F", message)
    push = subprocess.run(["git", "-C", tree, "push", "origin", f"HEAD:refs/heads/{target}"],
                          capture_output=True, text=True, timeout=600)
    if push.returncode:
        print((push.stdout + push.stderr).strip(), file=sys.stderr)
        git(root, "fetch", "origin")
        return 3 if git(root, "rev-parse", f"origin/{target}") != base else 1
    print(git(tree, "rev-parse", "HEAD"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
