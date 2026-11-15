#!/usr/bin/env python3
"""What is running on this machine: its level (calm, busy or strained) and its live Claude sessions.

The one live-session view, shared by guard-limits.py and `epf3-slot --status`. Fail-open lives
in the callers and in read_machine and read_config: a memory read that errors gives None (the
caller treats it as calm), and a malformed machine.json is ignored whole. get_sessions raises
OSError when the process table cannot be listed; its callers decide what that means.

Installed by setup-skills.
"""
import importlib.util
import json
import os
import sys
import time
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


class Holder(NamedTuple):
    pid: int          # the wrapper process
    repo: Optional[str]
    command: str
    slots: int        # slots held right now, 0 for a command that runs without one
    started: float    # epoch seconds


def get_machine_config_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "epf3", "machine.json")


def read_config(path=None):
    """DEFAULTS with the numbers machine.json overrides. The file is ignored whole, and the
    defaults alone apply, when it is missing, unreadable, not a JSON object, or has a known key
    that is not a positive number. Unknown keys are ignored."""
    try:
        with open(path or get_machine_config_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return dict(DEFAULTS)
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    for k in DEFAULTS.keys() & data.keys():
        v = data[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
            return dict(DEFAULTS)
    return {k: data.get(k, v) for k, v in DEFAULTS.items()}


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


def load_module(path, name):
    """A sibling skill's script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_journal():
    return load_module(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                    "recover", "hooks", "journal.py"), "journal")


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


def count_running(journal, repo, proc_root="/proc"):
    """{pid: running agents} from the repo's journals: open, unpaused entries whose process is
    still alive, keyed by the Claude process that runs them, so each session counts its own. The
    agents inside a workflow run have their own start and stop lines, so they count one by one;
    a run itself has no end line and is not counted."""
    directory = os.path.join(repo, journal.JOURNAL_DIR)
    try:
        names = os.listdir(directory) if os.path.isdir(directory) else []
    except OSError:
        return {}  # this repo's journals cannot be read: 0 agents, the other repos still count
    counts = {}
    for name in (n for n in names if n.endswith(".jsonl")):
        agents = journal.state(journal.read(os.path.join(directory, name))[0])[0]
        for a in agents.values():
            if a.get("open") and not a.get("paused") and journal.alive(a.get("pid"), a.get("pstart"), proc_root):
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
    running = {repo: count_running(journal, repo, proc_root) for repo in {r for _, r in found if r}}
    return [Session(pid, repo, running.get(repo, {}).get(pid, 0)) for pid, repo in found]


def count_totals(sessions):
    """(sessions, agents), the one count the usage guard and `epf3-slot --status` share."""
    return len(sessions), sum(s.agents for s in sessions)


def get_slots_dir():
    """The slot lock files and holder records live in the user's epf3 state directory, beside the
    usage guard's state."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "epf3", "slots")


def read_holders(slots_dir, proc_root="/proc"):
    """The live holders under slots_dir, oldest first. A record whose process id and start time no
    longer match a live process is ignored and deleted, so the next taker overwrites it."""
    journal = load_journal()
    directory = os.path.join(slots_dir, "holders")
    try:
        names = [n for n in os.listdir(directory) if n.endswith(".json")]
    except OSError:
        return []
    found = []
    for name in names:
        path = os.path.join(directory, name)
        try:
            with open(path, encoding="utf-8") as f:
                rec = json.load(f)
            if journal.alive(rec["pid"], rec["pstart"], proc_root):
                found.append(Holder(rec["pid"], rec["repo"], rec["command"], rec["slots"], rec["started"]))
                continue
        except (OSError, ValueError, KeyError, TypeError):
            pass  # unreadable or half-written: the same as stale
        try:
            os.remove(path)
        except OSError:
            pass
    return sorted(found, key=lambda h: h.started)


def format_holders(holders, now):
    """`repo: command, 3 min`, one per holder."""
    return "; ".join(f"{os.path.basename(h.repo or '') or 'unknown repo'}: {h.command[:40]}, "
                     f"{int((now - h.started) // 60)} min" for h in holders) or "none"


def format_busy_line(level, reading, sessions, holders, now=None):
    """The one line a busy or strained machine says: the level, load over cores, available memory,
    the other live sessions and the current holders. The caller leaves itself out of both lists."""
    live = ", ".join(f"{os.path.basename(s.repo or '') or 'unknown repo'} {s.agents} agents"
                     for s in sessions) or "none"
    return (f"machine {level}: load {reading.load:.1f} on {reading.cores} cores, "
            f"{reading.avail_mb / 1024:.1f} GB available; other sessions: {live}; "
            f"holders: {format_holders(holders, now or time.time())}")
