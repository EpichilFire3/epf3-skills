#!/usr/bin/env python3
"""What is running on this machine: its level (calm, busy or strained), its live Claude sessions
and the unwrapped command trees loading it.

The one live-session view, shared by guard-limits.py, `epf3-slot --status`, the session brief and
the Bash hook suite-advice.py. Fail-open lives in the callers, in read_machine and read_config, and
in build_busy_line (the one busy-line builder):  a memory read that errors gives None (the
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
    "worker_mem_gb": 2,       # memory budgeted per worker: a start takes no more slots than the
                              # available memory covers at this each
}


class Reading(NamedTuple):
    load: float       # 1-minute load average
    cores: int
    avail_mb: float


class Session(NamedTuple):
    pid: int
    repo: Optional[str]   # None when the process's working directory is unreadable
    agents: int           # this session's own running agents
    cwd: Optional[str]    # None when the process's working directory is unreadable


class Proc(NamedTuple):
    ppid: int
    ticks: int        # CPU time used so far (user + system), in clock ticks
    start: int        # start time, in clock ticks since boot
    is_claude: bool   # a live session: a Claude process that is not a helper run
    is_init: bool     # pid 1, or a /init (WSL runs one per terminal session)
    is_kernel: bool   # a kernel thread, not a command


class Tree(NamedTuple):
    pid: int          # the tree's root process
    repo: Optional[str]
    cores: float      # CPU averaged over the sample, unwrapped part only
    started: Optional[float]  # epoch seconds, None when the uptime cannot be read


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


def get_memory_slots(reading, config):
    """How many workers the available memory covers at `worker_mem_gb` each; 0 means none fits."""
    return int(reading.avail_mb / (config["worker_mem_gb"] * 1024))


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


def load_paths():
    return load_module(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paths.py"), "paths")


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


def is_live_session(journal, pid, proc_root="/proc"):
    """The one definition of a live Claude session: a Claude process that is not a helper run."""
    return journal.is_claude(pid, proc_root) and not is_helper(read_argv(pid, proc_root))


def count_running(journal, repo, proc_root="/proc"):
    """{pid: running agents} from the repo's journals: open, unpaused entries whose process is
    still alive (a waiting agent counts: its shell wakes it), keyed by the Claude process that
    runs them, so each session counts its own. The
    agents inside a workflow run have their own start and stop lines, so they count one by one;
    a run itself has no end line and is not counted."""
    directory = os.path.join(repo, load_paths().FOLDERS["dispatch"])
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
    journal, paths = load_journal(), load_paths()
    found = []
    for pid in sorted(int(p) for p in os.listdir(proc_root) if p.isdigit()):
        if not is_live_session(journal, pid, proc_root):
            continue
        try:
            cwd = os.readlink(f"{proc_root}/{pid}/cwd")
            repo = paths.find_main_checkout(cwd)
        except OSError:
            cwd = repo = None  # the session still counts, its agents cannot
        found.append((pid, repo, cwd))
    running = {repo: count_running(journal, repo, proc_root) for repo in {r for _, r, _ in found if r}}
    return [Session(pid, repo, running.get(repo, {}).get(pid, 0), cwd) for pid, repo, cwd in found]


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
SAMPLE_S = 1.0     # the length of the CPU sample, in seconds
PF_KTHREAD = 0x00200000


def read_procs(journal, proc_root="/proc", classify=True):
    """{pid: Proc} for every process under proc_root. A process that vanishes or whose stat line
    cannot be parsed is left out. With classify off only ticks and start are meaningful: the
    cmdline scan is skipped. Raises OSError when the table cannot be listed."""
    procs = {}
    for pid in (int(p) for p in os.listdir(proc_root) if p.isdigit()):
        stat = journal.read_stat(pid, proc_root)
        if stat is None:
            continue
        claude = init = kernel = False
        if classify:
            argv = read_argv(pid, proc_root)
            claude = is_live_session(journal, pid, proc_root)
            init = pid == 1 or bool(argv and argv[0] == "/init")
            kernel = bool(stat.flags & PF_KTHREAD) or not argv
        procs[pid] = Proc(stat.ppid, stat.ticks, stat.start, claude, init, kernel)
    return procs


def get_tree_cores(before, after, seconds, wrappers, hz):
    """{root pid: cores} of the unwrapped part of each command tree, from two readings `seconds`
    apart. A tree is rooted at a direct child of a live Claude process, or at the topmost ancestor
    below init (pid 1 or a /init) when there is none. A wrapper (a pid in `wrappers`) and its
    descendants are a holder: their CPU is left out. Claude processes are sessions, init and
    kernel threads are not commands: none is measured."""
    used = {}
    for pid, proc in after.items():
        if proc.is_claude or proc.is_init or proc.is_kernel:
            continue
        path = [pid]
        while True:
            ppid = after[path[-1]].ppid
            parent = after.get(ppid)
            if parent is None or parent.is_claude or parent.is_init or parent.is_kernel:
                break
            path.append(ppid)
            if len(path) > len(after):
                break  # a loop in a damaged table
        if wrappers.intersection(path):
            continue
        was = before.get(pid)
        ticks = proc.ticks - was.ticks if was and was.start == proc.start else proc.ticks
        used[path[-1]] = used.get(path[-1], 0) + max(ticks, 0)
    return {root: t / hz / seconds for root, t in used.items()}


def sample_heavy_trees(wrappers, proc_root="/proc"):
    """The unwrapped command trees averaging at least HEAVY_CORES over a SAMPLE_S CPU sample,
    busiest first. Blocks for the sample: build_busy_line, its one caller, takes it only when the
    machine is busy or strained. Raises OSError when the process table cannot be listed."""
    journal, paths = load_journal(), load_paths()
    hz = os.sysconf("SC_CLK_TCK")
    before = read_procs(journal, proc_root, classify=False)
    t0 = time.monotonic()
    time.sleep(SAMPLE_S)
    after = read_procs(journal, proc_root)
    cores = get_tree_cores(before, after, time.monotonic() - t0, set(wrappers), hz)
    try:
        with open(f"{proc_root}/uptime") as f:
            up = float(f.read().split()[0])
    except (OSError, IndexError, ValueError):
        up = None  # the tree is still named; its age reads as unknown
    now = time.time()
    trees = []
    for root, c in sorted(cores.items(), key=lambda kv: -kv[1]):
        if c < HEAVY_CORES:
            continue
        try:
            repo = paths.find_main_checkout(os.readlink(f"{proc_root}/{root}/cwd"))
        except OSError:
            repo = None
        started = now - (up - after[root].start / hz) if up is not None else None
        trees.append(Tree(root, repo, c, started))
    return trees


COMMAND_LEN = 60  # the longest command text any line shows


def repo_label(repo):
    return os.path.basename(repo or "") or "unknown repo"


def minutes_running(started, now):
    return int((now - started) // 60)


def format_age(started, now):
    return "? min" if started is None else f"{minutes_running(started, now)} min"


def format_holder(h, now):
    """`repo: command, 3 min`, the one text a holder gets in every line."""
    command = " ".join(h.command.split())  # a multi-line command stays on the one line
    return f"{repo_label(h.repo)}: {command[:COMMAND_LEN]}, {minutes_running(h.started, now)} min"


def format_holders(holders, now):
    return "; ".join(format_holder(h, now) for h in holders) or "none"


def build_busy_line(level, reading, holders):
    """The one line a busy or strained machine says, built by the brief, the Bash hook and the
    wrapper alike: the level, load over cores, available memory, the other live sessions (the
    caller's own Claude session found and left out here), the current holders and the unwrapped
    command trees loading the machine. The trees are sampled here, and only when the level is
    busy or strained: the sample blocks for SAMPLE_S. Fails open: a process table or journal that
    cannot be read lists no sessions and names no trees."""
    try:
        me, _ = load_journal().claude_process()
        sessions = [s for s in get_sessions() if s.pid != me]
    except Exception:
        sessions = []
    try:
        trees = sample_heavy_trees({h.pid for h in holders} | {os.getpid()}) if level != "calm" else []
    except Exception:
        trees = []
    now = time.time()
    live = ", ".join(f"{repo_label(s.repo)} {s.agents} agents" for s in sessions) or "none"
    unwrapped = "; ".join(f"pid {t.pid} {repo_label(t.repo)}: {t.cores:.1f} cores, "
                          f"{format_age(t.started, now)}" for t in trees) or "none"
    return (f"machine {level}: load {reading.load:.1f} on {reading.cores} cores, "
            f"{reading.avail_mb / 1024:.1f} GB available; other sessions: {live}; "
            f"holders: {format_holders(holders, now)}; unwrapped: {unwrapped}")


def read_busy_line():
    """The busy line of the system's present state, or None when the machine is calm or cannot be
    read. The one reading the session brief and the Bash hook share; it never raises on a process
    table, holder or config problem: that part is simply left out or counts as calm."""
    reading = read_machine()
    if reading is None:
        return None
    level = get_level(reading, read_config())
    if level == "calm":
        return None
    try:
        holders = read_holders(get_slots_dir())
    except Exception:
        holders = []
    return build_busy_line(level, reading, holders)
