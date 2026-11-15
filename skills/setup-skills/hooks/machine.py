#!/usr/bin/env python3
"""What is running on this machine: its level (calm, busy or strained), its live Claude sessions
and the unwrapped command trees loading it.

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


class Proc(NamedTuple):
    ppid: int
    ticks: int        # CPU time used so far (user + system), in clock ticks
    start: int        # start time, in clock ticks since boot
    is_claude: bool


class Tree(NamedTuple):
    pid: int          # the tree's root process
    repo: Optional[str]
    cores: float      # CPU averaged over the sample, unwrapped part only
    started: float    # epoch seconds


class Holder(NamedTuple):
    pid: int          # the wrapper process
    pstart: str       # its start time, so a reused pid is not mistaken for it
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
    """The slot lock files and holder records live beside the usage guard's state, in the epf3
    state directory guard-limits.py's get_state_dir owns, the one copy."""
    guard = load_module(os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-limits.py"),
                        "guard_limits")
    return os.path.join(guard.get_state_dir(), "slots")


def parse_holder(rec):
    """A Holder from a decoded record, or None when any field is missing or of the wrong type."""
    if not isinstance(rec, dict):
        return None
    try:
        pid, pstart, repo, command = rec["pid"], rec["pstart"], rec["repo"], rec["command"]
        slots, started = rec["slots"], rec["started"]
    except KeyError:
        return None
    if (isinstance(pid, bool) or not isinstance(pid, int) or not isinstance(pstart, str)
            or not (repo is None or isinstance(repo, str)) or not isinstance(command, str)
            or isinstance(slots, bool) or not isinstance(slots, int)
            or isinstance(started, bool) or not isinstance(started, (int, float))):
        return None
    return Holder(pid, pstart, repo, command, slots, float(started))


def read_holders(slots_dir, proc_root="/proc"):
    """The live holders under slots_dir, oldest first. A malformed record, or one whose process id
    and start time no longer match a live process, is stale: ignored and deleted, so the next taker
    overwrites it."""
    journal = load_journal()
    directory = os.path.join(slots_dir, "holders")
    try:
        names = [n for n in os.listdir(directory) if n.endswith(".json")]
    except OSError:
        return []
    found = []
    for name in names:
        path = os.path.join(directory, name)
        holder = None
        try:
            with open(path, encoding="utf-8") as f:
                holder = parse_holder(json.load(f))
        except (OSError, ValueError):
            pass  # unreadable or half-written: the same as stale
        if holder and journal.alive(holder.pid, holder.pstart, proc_root):
            found.append(holder)
            continue
        try:
            os.remove(path)
        except OSError:
            pass
    return sorted(found, key=lambda h: h.started)


HEAVY_CORES = 2.0  # an unwrapped tree averaging at least this over the sample is named
KTHREADD = 2       # the kernel's own threads: not a command tree


def read_procs(journal, proc_root="/proc"):
    """{pid: Proc} for every process under proc_root. A process that vanishes or whose stat line
    cannot be parsed is left out. Raises OSError when the table cannot be listed."""
    procs = {}
    for pid in (int(p) for p in os.listdir(proc_root) if p.isdigit()):
        try:
            with open(f"{proc_root}/{pid}/stat") as f:
                rest = f.read().rsplit(")", 1)[1].split()
            procs[pid] = Proc(int(rest[1]), int(rest[11]) + int(rest[12]), int(rest[19]),
                              journal.is_claude(pid, proc_root))
        except (OSError, IndexError, ValueError):
            continue
    return procs


def get_tree_cores(before, after, seconds, wrappers, hz):
    """{root pid: cores} of the unwrapped part of each command tree, from two readings `seconds`
    apart. A tree is rooted at a direct child of a live Claude process, or at the topmost ancestor
    below init when there is none. A wrapper (a pid in `wrappers`) and its descendants are a
    holder: their CPU is left out. Claude processes are sessions and kernel threads are not
    commands: neither is measured."""
    used = {}
    for pid, proc in after.items():
        if proc.is_claude or pid == 1:
            continue
        path = [pid]
        while True:
            ppid = after[path[-1]].ppid
            parent = after.get(ppid)
            if ppid <= 1 or parent is None or parent.is_claude:
                break
            path.append(ppid)
            if len(path) > len(after):
                break  # a loop in a damaged table
        if path[-1] == KTHREADD or wrappers.intersection(path):
            continue
        was = before.get(pid)
        ticks = proc.ticks - was.ticks if was and was.start == proc.start else proc.ticks
        used[path[-1]] = used.get(path[-1], 0) + max(ticks, 0)
    return {root: t / hz / seconds for root, t in used.items()}


def sample_heavy_trees(wrappers, proc_root="/proc", window_s=1.0):
    """The unwrapped command trees averaging at least HEAVY_CORES over a window_s CPU sample,
    busiest first. The sample blocks for the window, so callers take it only when the machine is
    busy or strained. Raises OSError when the process table cannot be listed."""
    journal = load_journal()
    hz = os.sysconf("SC_CLK_TCK")
    before = read_procs(journal, proc_root)
    t0 = time.monotonic()
    time.sleep(window_s)
    after = read_procs(journal, proc_root)
    cores = get_tree_cores(before, after, time.monotonic() - t0, set(wrappers), hz)
    try:
        with open(f"{proc_root}/uptime") as f:
            up = float(f.read().split()[0])
    except (OSError, IndexError, ValueError):
        up = None  # the tree is still named; its age reads as 0 min
    now = time.time()
    trees = []
    for root, c in sorted(cores.items(), key=lambda kv: -kv[1]):
        if c < HEAVY_CORES:
            continue
        try:
            repo = journal.repo_root(os.readlink(f"{proc_root}/{root}/cwd"))
        except OSError:
            repo = None
        started = now - (up - after[root].start / hz) if up is not None else now
        trees.append(Tree(root, repo, c, started))
    return trees


COMMAND_LEN = 60  # the longest command text any line shows


def repo_label(repo):
    return os.path.basename(repo or "") or "unknown repo"


def minutes_running(started, now):
    return int((now - started) // 60)


def format_holder(h, now):
    """`repo: command, 3 min`, the one text a holder gets in every line."""
    return f"{repo_label(h.repo)}: {h.command[:COMMAND_LEN]}, {minutes_running(h.started, now)} min"


def format_holders(holders, now):
    return "; ".join(format_holder(h, now) for h in holders) or "none"


def format_busy_line(level, reading, sessions, holders, now, trees=()):
    """The one line a busy or strained machine says: the level, load over cores, available memory,
    the other live sessions, the current holders and any heavy unwrapped trees. The caller leaves
    itself out of the first two lists."""
    live = ", ".join(f"{repo_label(s.repo)} {s.agents} agents" for s in sessions) or "none"
    line = (f"machine {level}: load {reading.load:.1f} on {reading.cores} cores, "
            f"{reading.avail_mb / 1024:.1f} GB available; other sessions: {live}; "
            f"holders: {format_holders(holders, now)}")
    if not trees:
        return line
    unwrapped = "; ".join(f"pid {t.pid} {repo_label(t.repo)}: {t.cores:.1f} cores, "
                          f"{minutes_running(t.started, now)} min" for t in trees)
    return f"{line}; unwrapped: {unwrapped}"
