#!/usr/bin/env python3
"""epf3-slot: run heavy commands through machine-wide slots. Setup links it onto the user's PATH
as `epf3-slot`.

  epf3-slot [--slots N] -- <command>   run the command once it holds a slot, up to N slots and no
                                       more than available memory covers at the per-worker budget,
                                       with EPF3_SLOTS set to the slots it starts with. With no slot
                                       or no memory free it waits, however long that takes
  epf3-slot --status                   the machine level, load and cores, available memory, the
                                       slot count, the per-worker memory budget, the holders, and
                                       every live Claude session with its repo and running agents
"""
import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import threading
import time
from typing import NamedTuple

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "hooks"))
try:
    import machine
except Exception:  # fails open: with no machine view the command runs directly, with no slot
    machine = None

POLL_S = 0.5
SAY_EVERY_S = 60  # how often a wait says what it waits for
NICE = 10
SLOTS_ENV = "EPF3_SLOTS"  # the worker count the command is handed


class Interrupted(BaseException):
    """A termination signal that arrived while the wrapper itself waits, before the command runs."""


class StartPlan(NamedTuple):
    total: int       # the machine's slot count
    journal: object  # the recover journal module, for the holder record
    started: float   # epoch seconds, kept across the record's rewrites


def say(text):
    print(f"epf3-slot: {text}", file=sys.stderr, flush=True)


def build_worker_env(slots):
    """The environment the command runs in: `EPF3_SLOTS` is the slots it runs with, never under 1,
    so a command that holds none runs serial."""
    return {**os.environ, SLOTS_ENV: str(max(1, slots))}


def exec_direct(command):
    """Replace this process with the command, the wrapper out of the way, holding no slot. A command
    that cannot be started gets one line and the shell's 127 or 126."""
    os.environ.update(build_worker_env(0))
    try:
        os.execvp(command[0], command)
    except OSError as e:
        say(f"{command[0]}: {e.strerror}")
        sys.exit(127 if isinstance(e, FileNotFoundError) else 126)


def take_slots(slots_dir, held, want, total):
    """Lock free slot files until `held` has `want` of them. The kernel drops each lock when this
    process exits, so a crash frees its slots. Only a lock another process holds means taken; any
    other error is raised for the caller to fail open."""
    for i in range(total):
        if len(held) >= want:
            return
        if i in held:
            continue
        f = open(os.path.join(slots_dir, f"slot-{i}"), "a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            held[i] = f
        except BlockingIOError:
            f.close()
        except BaseException:
            f.close()
            raise


def holder_path(slots_dir):
    return os.path.join(slots_dir, "holders", f"{os.getpid()}.json")


def write_holder(slots_dir, journal, command, started, held):
    pid = os.getpid()
    path = holder_path(slots_dir)
    repo = machine.load_paths().find_main_checkout(os.getcwd())
    record = machine.Holder(pid, journal.proc_start(pid), repo,
                            " ".join(" ".join(command).split()), len(held), started)
    with open(f"{path}.tmp", "w", encoding="utf-8") as f:
        json.dump(record._asdict(), f)
    os.replace(f"{path}.tmp", path)  # a reader never sees half a record


def release(slots_dir, held):
    """Drop this process's holder record and close its slot files: no slot bookkeeping is left."""
    for name in (holder_path(slots_dir), f"{holder_path(slots_dir)}.tmp") if slots_dir else ():
        try:
            os.remove(name)
        except OSError:
            pass
    for f in held.values():
        f.close()
    held.clear()


def wait_for_memory():
    """Block, with no time limit, while available memory is under the critical floor. The config
    is read again each poll, so lowering the floor lets the command start."""
    said = False
    while True:
        reading, floor = machine.read_machine(), machine.read_config()["critical_mem_mb"]
        if reading is None or reading.avail_mb >= floor:
            return reading
        if not said:
            say(f"waiting for memory: {reading.avail_mb:.0f} MB available, floor {floor:.0f} MB")
            said = True
        time.sleep(POLL_S)


def get_busy_line(level, reading, holders, held, wanted):
    """The busy line, with this session left out of its sessions. A start with fewer than the
    wanted slots, none included, says how many it got in the same line."""
    line = machine.build_busy_line(level, reading, holders)
    return f"{line}; got {len(held)} of {wanted} slots" if len(held) < wanted else line


def get_affordable(wanted, reading, config):
    """The slots to ask for: `wanted`, capped at the workers available memory covers. A memory
    that cannot be read caps nothing."""
    return wanted if reading is None else min(wanted, machine.get_memory_slots(reading, config))


def wait_for_slot(slots_dir, held, wanted, total):
    """Block, with no time limit, until the command holds a slot. Memory and config are read again
    each poll, so freed memory or a lowered budget lets it start. A run that holds no slot never
    starts beside one that does: that is how two suites on a 12 GB machine lost a worker."""
    next_say = 0.0
    while not held:
        reading, config = machine.read_machine(), machine.read_config()
        take_slots(slots_dir, held, get_affordable(wanted, reading, config), total)
        if held:
            return
        if time.monotonic() >= next_say:
            why = ("memory covers no worker" if get_affordable(wanted, reading, config) == 0
                   else "no free slot")
            others = [h for h in machine.read_holders(slots_dir) if h.pid != os.getpid()]
            say(f"waiting: {why}; holders: {machine.format_holders(others, time.time())}")
            next_say = time.monotonic() + SAY_EVERY_S
        time.sleep(POLL_S)


def plan_start(command, wanted, slots_dir, held):
    """Everything the command waits for before it starts: the memory floor, the holder record,
    the slots, the level's line. Returns the StartPlan: slot count, journal and start time."""
    reading = wait_for_memory()
    config = machine.read_config()
    journal = machine.load_journal()
    started = time.time()
    os.makedirs(os.path.join(slots_dir, "holders"), exist_ok=True)
    total = machine.get_slots(reading.cores if reading else os.cpu_count() or 1, config)
    holders = machine.read_holders(slots_dir)  # also drops stale records before this one is written
    take_slots(slots_dir, held, get_affordable(wanted, reading, config), total)
    write_holder(slots_dir, journal, command, started, held)
    level = machine.get_level(reading, config) if reading else "calm"
    if level != "calm":
        say(get_busy_line(level, reading, holders, held, wanted))
    wait_for_slot(slots_dir, held, wanted, total)
    write_holder(slots_dir, journal, command, started, held)
    return StartPlan(total, journal, started)


def keep_taking(slots_dir, held, wanted, total, record, stop):
    """While the command runs, go on acquiring slots as they free, up to `wanted`, never more
    than the machine has and never more than available memory covers."""
    while len(held) < min(wanted, total) and not stop.wait(POLL_S):
        before = len(held)
        try:
            take_slots(slots_dir, held,
                       get_affordable(wanted, machine.read_machine(), machine.read_config()), total)
            if len(held) != before:
                record()
        except OSError:
            return  # fails open: the command goes on with the slots it has


def run_command(command, wanted):
    if machine is None:
        exec_direct(command)
    state = {"child": None}

    def on_signal(signum, _frame):
        if state["child"] is not None:
            state["child"].send_signal(signum)  # the command's own exit status comes back through
        else:
            raise Interrupted(signum)

    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, on_signal)
    held = {}
    slots_dir = None
    try:
        slots_dir = machine.get_slots_dir()
        plan = plan_start(command, wanted, slots_dir, held)
        os.setpriority(os.PRIO_PROCESS, 0, max(os.getpriority(os.PRIO_PROCESS, 0), NICE))
    except Interrupted as e:
        say("interrupted while waiting: the command did not start")
        release(slots_dir, held)
        return 128 + e.args[0]
    except Exception:  # fails open: the wrapper's own error runs the command with no slot bookkeeping
        try:
            release(slots_dir, held)
        except Exception:
            pass
        exec_direct(command)
    path = holder_path(slots_dir)
    try:
        child = subprocess.Popen(command, env=build_worker_env(len(held)))
    except OSError as e:
        say(f"{command[0]}: {e.strerror}")
        release(slots_dir, held)
        return 127 if isinstance(e, FileNotFoundError) else 126
    state["child"] = child
    stop = threading.Event()
    taker = threading.Thread(target=keep_taking, daemon=True, args=(
        slots_dir, held, wanted, plan.total,
        lambda: write_holder(slots_dir, plan.journal, command, plan.started, held), stop))
    taker.start()
    try:
        code = child.wait()
    finally:
        stop.set()
        taker.join()
        try:
            os.remove(path)
        except OSError:
            pass
    return 128 - code if code < 0 else code


def print_status():
    config = machine.read_config()
    reading = machine.read_machine()
    if reading:
        print(f"level     {machine.get_level(reading, config)}")
        print(f"load      {reading.load:.1f} on {reading.cores} cores")
        print(f"memory    {reading.avail_mb / 1024:.1f} GB available")
        print(f"slots     {machine.get_slots(reading.cores, config)}")
        print(f"budget    {config['worker_mem_gb']:g} GB per worker, memory covers "
              f"{machine.get_memory_slots(reading, config)}")
    else:
        cores = os.cpu_count() or 1
        print("level     calm (load and memory could not be read)")
        print(f"cores     {cores}")
        print(f"slots     {machine.get_slots(cores, config)}")
        print(f"budget    {config['worker_mem_gb']:g} GB per worker")
    holders = machine.read_holders(machine.get_slots_dir())
    print(f"holders   {len(holders)} running")
    for h in holders:
        print(f"  pid {h.pid}  {machine.repo_label(h.repo)}  {h.command[:machine.COMMAND_LEN]}  "
              f"{h.slots} slots  {machine.minutes_running(h.started, time.time())} min")
    try:
        sessions = machine.get_sessions()
    except Exception:  # fails open: a process table that cannot be read lists nothing
        print("sessions  the process table could not be read")
        return
    count, agents = machine.count_totals(sessions)
    print(f"sessions  {count} live, {agents} agents running")
    for s in sessions:
        print(f"  pid {s.pid}  {machine.repo_label(s.repo)}  {s.agents} agents")


def main():
    parser = argparse.ArgumentParser(prog="epf3-slot", description=__doc__.split("\n\n")[0])
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--slots", type=int, default=1, help="slots this command holds, up to the machine's count")
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    if args.status:
        if machine is None:
            say("the machine view could not be loaded")
            return 1
        print_status()
        return 0
    command = argv[split + 1:]
    if not command or args.slots < 1:
        parser.error("usage: epf3-slot [--slots N] -- <command>, or epf3-slot --status")
    return run_command(command, args.slots)


if __name__ == "__main__":
    sys.exit(main())
