#!/usr/bin/env python3
"""List and install the epf3 tools, from the tools folder of the main checkout.

  python3 tools.py            list the tools and show the usage; changes nothing
  python3 tools.py <tool> [args...]
                              run the tool's installer with args, then write its tool stamp
                              if the tool is then installed
  python3 tools.py sync       reinstall each installed tool whose stamp is out of date (/sync-skills)
  python3 tools.py sync check report what sync would do; change nothing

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
SHARE_DIR = os.path.join(os.path.expanduser("~"), ".local", "share")
TOOL_PREFIX = "claude-"
WSL_NOTIFY_RELOAD = "wsl-notify was reinstalled: reload your VS Code windows, its helper extension loads only when a window starts."
USAGE = "usage: /setup-tools <tool>   (python3 tools.py <tool>)"


def git(repo, *args):
    try:
        res = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return res.stdout.strip() if res.returncode == 0 else ""


def main_checkout():
    """The primary working tree of the epf3-skills checkout this file is part of, which holds it at
    skills/setup-tools (in that tree or a linked worktree of it); None for anything else, such as a
    copy-mode install inside a product repo."""
    top = git(HERE, "rev-parse", "--show-toplevel")
    if not top or HERE != os.path.realpath(os.path.join(top, "skills", "setup-tools")):
        return None
    root = load_hook("setup-skills", "hooks", "paths.py").find_main_checkout(HERE)
    return root if os.path.isdir(os.path.join(root, "tools")) else None


sys.path.insert(0, os.path.join(HERE, "..", "setup-skills", "shared"))
import skill_loader  # noqa: E402  the shared folder joins the path on the line above


def load_hook(*parts):
    """A sibling skill's script as a module, loaded at run time from the checkout."""
    return skill_loader.load_hook(HERE, *parts)


def default_branches(main):
    """guard-git.py's default_branch, the one owner; main and master when it cannot be loaded."""
    try:
        return load_hook("ship", "hooks", "guard-git.py").default_branch(main)
    except Exception:
        return {"main", "master"}


def default_branch_gate(main):
    """None when the main checkout is on its default branch, else the clause saying it is not.
    The one place that decides when a tool stamp may be written."""
    branch, default = git(main, "branch", "--show-current"), default_branches(main)
    if branch in default:
        return None
    return f"the main checkout is on {branch or 'a detached HEAD'}, not {' or '.join(sorted(default))}"


def list_tools(main):
    """name -> one line on what the tool does, from the tool table in tools/README.md."""
    tools_dir = os.path.join(main, "tools")
    with open(os.path.join(tools_dir, "README.md"), encoding="utf-8") as f:
        rows = dict(re.findall(r"^\| \[([^\]]+)\]\([^)]*\) \| (.+?) \|$", f.read(), re.M))
    return {name: rows.get(name, "").split(". ")[0].rstrip(".")
            for name in sorted(os.listdir(tools_dir))
            if os.path.isfile(os.path.join(tools_dir, name, "install.py"))}


def data_dir(tool):
    return os.path.join(SHARE_DIR, TOOL_PREFIX + tool)


def config_path(tool):
    """The installed marker: the tool's config file in its data folder."""
    return os.path.join(data_dir(tool), "config.json")


def is_installed(tool):
    return os.path.isfile(config_path(tool))


def tree_hash(main, tool):
    return git(main, "rev-parse", f"HEAD:tools/{tool}")


def read_stamp(tool):
    try:
        with open(os.path.join(data_dir(tool), STAMP_NAME), encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def install(main, tool, args=()):
    """Run the installer from the main checkout. Returns None when it failed, else the tool stamp
    written: "" when the run installed nothing (a --dry-run, or an option such as --decline).
    A failed first install removes the config the installer may have written before failing,
    so the tool is not left looking installed."""
    was_installed = is_installed(tool)
    tool_dir = os.path.join(main, "tools", tool)
    sys.stdout.flush()
    try:
        ok = subprocess.run([sys.executable, os.path.join(tool_dir, "install.py"), *args], cwd=tool_dir,
                            timeout=INSTALL_TIMEOUT).returncode == 0
    except subprocess.TimeoutExpired:
        print(f"the {tool} installer did not finish in {INSTALL_TIMEOUT} s")
        ok = False
    config = config_path(tool)
    stamp = ""
    if ok and "--dry-run" not in args:
        tree = tree_hash(main, tool)
        if not tree:
            print(f"tools/{tool} has no tree hash at HEAD (is the folder committed?).")
            ok = False
        elif not os.path.isdir(data_dir(tool)):
            print(f"the {tool} installer made no data folder at {data_dir(tool)}.")
            ok = False
        elif is_installed(tool):
            stamp = tree
            with open(os.path.join(data_dir(tool), STAMP_NAME), "w", encoding="utf-8") as f:
                f.write(stamp + "\n")
    if not ok and not was_installed and os.path.exists(config):
        os.remove(config)
    return stamp if ok else None


def record_path():
    """The per-machine record of tools, under guard-limits.py's get_state_dir, the one owner."""
    state = load_hook("setup-skills", "hooks", "guard-limits.py").get_state_dir()
    return os.path.join(state, "known-tools")


def read_record():
    try:
        with open(record_path(), encoding="utf-8") as f:
            return set(f.read().split())
    except FileNotFoundError:
        return set()


def write_record(names):
    os.makedirs(os.path.dirname(record_path()), exist_ok=True)
    with open(record_path(), "w", encoding="utf-8") as f:
        f.write("".join(f"{name}\n" for name in sorted(names)))


def stamped_tools():
    """Tools with a tool stamp on disk, so an installed tool whose folder left the repo is still seen."""
    try:
        found = [d[len(TOOL_PREFIX):] for d in os.listdir(SHARE_DIR) if d.startswith(TOOL_PREFIX)]
    except FileNotFoundError:
        return set()
    return {t for t in found if read_stamp(t) is not None}


def sync(main, tools, check):
    """The tool step of /sync-skills: reinstall each installed tool whose stamp differs from the
    tree hash at HEAD, name tools new to this machine, never install an uninstalled one."""
    gate = default_branch_gate(main)
    can_install = gate is None
    if not can_install:
        print(f"Tool reinstalls skipped: {gate}. No tool stamp written.")
    record = read_record()
    candidates = {t for t in set(tools) | record | stamped_tools() if is_installed(t)}
    failed, reinstalled = [], []
    for tool in sorted(candidates):
        tree = tree_hash(main, tool)
        if not tree:
            print(f"{tool}: its folder is gone at HEAD, so it is left untouched. Its hooks point at missing scripts.")
        elif tree == read_stamp(tool) or not can_install:
            continue
        elif check:
            print(f"{tool}: would be reinstalled")
        elif (stamp := install(main, tool)) is None:
            failed.append(tool)
            print(f"{tool}: the installer failed (output above). Tool stamp unchanged; the next sync tries again.")
        elif stamp:
            reinstalled.append(tool)
            print(f"{tool}: reinstalled")
    if "wsl-notify" in reinstalled:
        print(WSL_NOTIFY_RELOAD)
    if not check:
        new = {t for t in tools if not is_installed(t)} - record
        for tool in sorted(new):
            print(f"New tool, not installed: {tool}. {tools[tool]}. Install it with /setup-tools {tool}.")
        known = record | {t for t in tools if is_installed(t)} | new
        if known != record:
            write_record(known)
    return 1 if failed else 0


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
    if argv[0] == "sync":
        return sync(main, tools, argv[1:] == ["check"])
    tool = argv[0]
    if tool not in tools:
        print(f"Unknown tool {tool!r}. The tools that exist:")
        show(tools)
        return 2
    gate = default_branch_gate(main)
    if gate:
        print(f"{gate[0].upper()}{gate[1:]}. Nothing installed and no tool stamp written; "
              "a stamp from a work branch would not describe the default branch.")
        return 1
    stamp = install(main, tool, argv[1:])
    if stamp is None:
        print(f"The {tool} installer failed (output above). No tool stamp written.")
        return 1
    if stamp:
        print(f"{tool} installed. Tool stamp {stamp}.")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
