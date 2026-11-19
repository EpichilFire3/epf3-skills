#!/usr/bin/env python3
"""List and install the epf3 tools, from the tools folder of the main checkout.

  python3 tools.py            list the tools and show the usage; changes nothing
  python3 tools.py <tool>     run the tool's installer, then write its tool stamp

The one program that knows what the tools are, which are installed and what their stamp is, so
/setup-tools and /sync-skills cannot disagree. Python 3.9 or later, stdlib only.

An installed tool is one whose config file exists in ~/.local/share/claude-<tool>/. The tool
stamp, the git tree hash of tools/<tool> at the main checkout's HEAD, sits beside it.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
STAMP_NAME = "tool-stamp"
INSTALL_TIMEOUT = 600
USAGE = "usage: /setup-tools <tool>   (python3 tools.py <tool>)"


def git(repo, *args):
    res = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=60)
    return res.stdout.strip() if res.returncode == 0 else ""


def main_checkout():
    """The primary working tree of the repo this file belongs to, or None when it has no tools
    folder (a copy-mode skill install carries only skill folders)."""
    common = git(HERE, "rev-parse", "--path-format=absolute", "--git-common-dir")
    root = os.path.dirname(common) if os.path.basename(common) == ".git" else ""
    return root if root and os.path.isdir(os.path.join(root, "tools")) else None


def default_branch(main):
    ref = git(main, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if ref:
        return ref.split("/", 1)[1]
    return "main" if git(main, "rev-parse", "--verify", "refs/heads/main") else "master"


def list_tools(main):
    """name -> one line on what the tool does, from the tool table in tools/README.md."""
    tools_dir = os.path.join(main, "tools")
    with open(os.path.join(tools_dir, "README.md"), encoding="utf-8") as f:
        rows = dict(re.findall(r"^\| \[([^\]]+)\]\([^)]*\) \| (.+?) \|$", f.read(), re.M))
    return {name: rows.get(name, "").split(". ")[0].rstrip(".")
            for name in sorted(os.listdir(tools_dir))
            if os.path.isfile(os.path.join(tools_dir, name, "install.py"))}


def data_dir(tool):
    return os.path.join(os.path.expanduser("~"), ".local", "share", f"claude-{tool}")


def is_installed(tool):
    return os.path.isfile(os.path.join(data_dir(tool), "config.json"))


def tree_hash(main, tool):
    return git(main, "rev-parse", f"HEAD:tools/{tool}")


def read_stamp(tool):
    try:
        with open(os.path.join(data_dir(tool), STAMP_NAME), encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def install(main, tool):
    """Run the installer from the main checkout; the stamp is written only when it succeeds.
    A failed first install removes the config the installer may have written before failing,
    so the tool is not left looking installed. Returns whether it succeeded."""
    was_installed = is_installed(tool)
    tool_dir = os.path.join(main, "tools", tool)
    try:
        ok = subprocess.run([sys.executable, os.path.join(tool_dir, "install.py")], cwd=tool_dir,
                            timeout=INSTALL_TIMEOUT).returncode == 0
    except subprocess.TimeoutExpired:
        print(f"the {tool} installer did not finish in {INSTALL_TIMEOUT} s")
        ok = False
    config = os.path.join(data_dir(tool), "config.json")
    if ok:
        with open(os.path.join(data_dir(tool), STAMP_NAME), "w", encoding="utf-8") as f:
            f.write(tree_hash(main, tool) + "\n")
    elif not was_installed and os.path.exists(config):
        os.remove(config)
    return ok


def show(tools):
    for name, line in tools.items():
        print(f"  {name:<12} {line}")
    print(USAGE)


def run(argv):
    main = main_checkout()
    if not main:
        print("No main checkout of epf3-skills found: the installers live in its tools folder. Nothing changed.")
        return 1
    tools = list_tools(main)
    if not argv:
        show(tools)
        return 0
    tool = argv[0]
    if tool not in tools:
        print(f"Unknown tool {tool!r}. The tools that exist:")
        show(tools)
        return 2
    branch, default = git(main, "branch", "--show-current"), default_branch(main)
    if branch != default:
        print(f"The main checkout is on {branch or 'a detached HEAD'}, not {default}. "
              f"Nothing installed and no tool stamp written; a stamp from a work branch would not describe {default}.")
        return 1
    if install(main, tool):
        print(f"{tool} installed. Tool stamp {read_stamp(tool)}.")
        return 0
    print(f"The {tool} installer failed (output above). No tool stamp written.")
    return 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
