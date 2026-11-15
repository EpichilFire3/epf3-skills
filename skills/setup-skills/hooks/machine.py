#!/usr/bin/env python3
"""What is running on this machine: its level (calm, busy or strained) and its live Claude sessions.

The one live-session view, shared by guard-limits.py and `epf3-slot --status`. Every read fails
open: a process-table or memory read that errors counts as calm, and a malformed machine.json
is ignored.

Installed by setup-skills.
"""
import importlib.util
import json
import os
import sys
from typing import NamedTuple, Optional

DEFAULTS = {
    "busy_load": 1.0,         # x cores: load above this is busy
    "strained_load": 1.5,     # x cores: load above this is strained
    "busy_mem_mb": 2048,      # available memory under this is busy
    "strained_mem_mb": 1024,  # available memory under this is strained
    "critical_mem_mb": 800,   # below strained: heavy commands wait for memory
    "slots": 0,               # 0 means cores / 3, at least 1
    "margin_s": 60,           # how long a strained wait for a slot lasts
}


class Reading(NamedTuple):
    load: float       # 1-minute load average
    cores: int
    avail_mb: float


class Session(NamedTuple):
    pid: int
    repo: Optional[str]   # None when the process's working directory is unreadable
    agents: int           # this session's own running agents


def get_config_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "epf3", "machine.json")


def read_config(path=None):
    """DEFAULTS with the numbers machine.json overrides; the defaults alone when it is missing
    or is not a JSON object."""
    try:
        with open(path or get_config_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return dict(DEFAULTS)
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    return {k: data[k] if isinstance(data.get(k), (int, float)) and not isinstance(data[k], bool)
            else v for k, v in DEFAULTS.items()}


def get_slots(cores, config):
    return int(config["slots"]) or max(cores // 3, 1)


def get_level(reading, config):
    """calm, busy or strained: a pure function of the reading and the config."""
    if (reading.load > config["strained_load"] * reading.cores
            or reading.avail_mb < config["strained_mem_mb"]):
        return "strained"
    if reading.load > config["busy_load"] * reading.cores or reading.avail_mb < config["busy_mem_mb"]:
        return "busy"
    return "calm"


def read_machine(meminfo="/proc/meminfo"):
    """The system's Reading, or None when a read fails."""
    try:
        with open(meminfo, encoding="utf-8") as f:
            kb = next(int(line.split()[1]) for line in f if line.startswith("MemAvailable:"))
        return Reading(os.getloadavg()[0], os.cpu_count() or 1, kb / 1024)
    except (OSError, StopIteration, ValueError, IndexError):
        return None


def load_journal():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "recover",
                        "hooks", "journal.py")
    sys.dont_write_bytecode = True  # the skills are linked, so no __pycache__ is written
    spec = importlib.util.spec_from_file_location("journal", path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_argv(pid, proc_root):
    try:
        with open(f"{proc_root}/{pid}/cmdline", "rb") as f:
            return [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return []


def is_helper(argv):
    """Runs that do no model work: an MCP server mode, and `claude -p /usage`, the usage
    guard's refresh."""
    return "/usage" in argv or any(a == "mcp" or a.endswith("-mcp") for a in argv[1:])


def count_running(journal, repo):
    """{pid: running agents} from the repo's journals: open, unpaused entries whose process is
    still alive, keyed by the Claude process that runs them, so each session counts its own. The
    agents inside a workflow run have their own start and stop lines, so they count one by one;
    a run itself has no end line and is not counted."""
    directory = os.path.join(repo, journal.JOURNAL_DIR)
    names = os.listdir(directory) if os.path.isdir(directory) else []
    counts = {}
    for name in (n for n in names if n.endswith(".jsonl")):
        agents = journal.state(journal.read(os.path.join(directory, name))[0])[0]
        for a in agents.values():
            if a.get("open") and not a.get("paused") and journal.alive(a.get("pid"), a.get("pstart")):
                counts[a["pid"]] = counts.get(a["pid"], 0) + 1
    return counts


def get_sessions(proc_root="/proc"):
    """Every live Claude process under proc_root, headless `claude -p` runs included and helper
    runs excluded, with its repo and the agents of its own still running in that repo's dispatch journals. Nothing
    registers a session: a crashed one is gone with its process. A session in a repo without a
    journal has 0 agents. Raises OSError when the process table cannot be listed."""
    journal = load_journal()
    found = []
    for pid in sorted(int(p) for p in os.listdir(proc_root) if p.isdigit()):
        if not journal.is_claude(pid, proc_root) or is_helper(read_argv(pid, proc_root)):
            continue
        try:
            repo = journal.repo_root(os.readlink(f"{proc_root}/{pid}/cwd"))
        except OSError:
            repo = None  # the session still counts, its agents cannot
        found.append((pid, repo))
    running = {repo: count_running(journal, repo) for repo in {r for _, r in found if r}}
    return [Session(pid, repo, running.get(repo, {}).get(pid, 0)) for pid, repo in found]


def count_totals(sessions):
    """(sessions, agents), the one count the usage guard and `epf3-slot --status` share."""
    return len(sessions), sum(s.agents for s in sessions)
