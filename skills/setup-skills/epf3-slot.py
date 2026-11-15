#!/usr/bin/env python3
"""epf3-slot: run heavy commands through machine-wide slots. Setup links it onto the user's PATH
as `epf3-slot`.

  epf3-slot [--slots N] -- <command>   run the command by machine level, holding up to N slots
  epf3-slot --status                   the machine level, load and cores, available memory, the
                                       slot count, the holders, and every live Claude session
                                       with its repo and running agents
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

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "hooks"))
import machine  # noqa: E402  (the path above is where it lives)

POLL_S = 0.5


def say(text):
    print(f"epf3-slot: {text}", file=sys.stderr, flush=True)


def take_slots(slots_dir, held, want, total):
    """Lock free slot files until `held` has `want` of them. The kernel drops each lock when this
    process exits, so a crash frees its slots."""
    for i in range(total):
        if len(held) >= want:
            return
        if i in held:
            continue
        f = open(os.path.join(slots_dir, f"slot-{i}"), "a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            held[i] = f
        except OSError:
            f.close()


def write_holder(slots_dir, journal, command, started, held):
    pid = os.getpid()
    path = os.path.join(slots_dir, "holders", f"{pid}.json")
    record = {"pid": pid, "pstart": journal.proc_start(pid), "repo": journal.repo_root(os.getcwd()),
              "command": " ".join(command), "slots": len(held), "started": started}
    with open(f"{path}.tmp", "w", encoding="utf-8") as f:
        json.dump(record, f)
    os.replace(f"{path}.tmp", path)  # a reader never sees half a record
    return path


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


def get_busy_line(level, reading, holders, journal):
    """The busy line, with this session left out of its sessions."""
    me, _ = journal.claude_process()
    try:
        sessions = [s for s in machine.get_sessions() if s.pid != me]
    except OSError:
        sessions = []  # fails open: a process table that cannot be read lists nothing
    return machine.format_busy_line(level, reading, sessions, holders)


def prepare(command, wanted, slots_dir, held):
    """Everything before the command starts: memory floor, holder record, slots, the level's
    lines. Returns the nice value to run at, the slot count and the holder record's path."""
    reading = wait_for_memory()
    config = machine.read_config()
    journal = machine.load_journal()
    started = time.time()
    os.makedirs(os.path.join(slots_dir, "holders"), exist_ok=True)
    total = machine.get_slots(reading.cores if reading else os.cpu_count() or 1, config)
    holders = machine.read_holders(slots_dir)  # also drops stale records before this one is written
    take_slots(slots_dir, held, wanted, total)
    path = write_holder(slots_dir, journal, command, started, held)
    level = machine.get_level(reading, config) if reading else "calm"
    nice = 10
    if level != "calm":
        say(get_busy_line(level, reading, holders, journal))
        if level == "strained" and not held:
            margin = config["margin_s"]
            say(f"no free slot, waiting up to {margin:g} s; holders: "
                f"{machine.format_holders(holders, time.time())}")
            deadline = time.monotonic() + margin
            while not held and time.monotonic() < deadline:
                time.sleep(POLL_S)
                take_slots(slots_dir, held, wanted, total)
            if not held:
                say(f"no slot freed in {margin:g} s: running at nice 19 with 0 slots")
                nice = 19
        if 0 < len(held) < wanted:
            say(f"got {len(held)} of {wanted} slots")
    write_holder(slots_dir, journal, command, started, held)
    return nice, total, path, journal, started


def keep_taking(slots_dir, held, wanted, total, record, stop):
    """While the command runs, go on acquiring slots up to `wanted` as they free."""
    while len(held) < wanted and not stop.wait(POLL_S):
        before = len(held)
        take_slots(slots_dir, held, wanted, total)
        if len(held) != before:
            record()


def run_command(command, wanted):
    slots_dir = machine.get_slots_dir()
    held = {}
    try:
        nice, total, path, journal, started = prepare(command, wanted, slots_dir, held)
        os.setpriority(os.PRIO_PROCESS, 0, max(os.getpriority(os.PRIO_PROCESS, 0), nice))
    except Exception:  # fails open: the wrapper's own error runs the command at default priority
        os.execvp(command[0], command)
    try:
        child = subprocess.Popen(command)
    except OSError as e:
        say(f"{command[0]}: {e.strerror}")
        return 127 if isinstance(e, FileNotFoundError) else 126
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda signum, _frame: child.send_signal(signum))
    stop = threading.Event()
    taker = threading.Thread(target=keep_taking, daemon=True, args=(
        slots_dir, held, wanted, total, lambda: write_holder(slots_dir, journal, command, started, held), stop))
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
    else:
        cores = os.cpu_count() or 1
        print("level     calm (load and memory could not be read)")
        print(f"cores     {cores}")
        print(f"slots     {machine.get_slots(cores, config)}")
    holders = machine.read_holders(machine.get_slots_dir())
    print(f"holders   {len(holders)} running")
    for h in holders:
        print(f"  pid {h.pid}  {os.path.basename(h.repo or '') or 'unknown repo'}  {h.command[:60]}  "
              f"{h.slots} slots  {int((time.time() - h.started) // 60)} min")
    try:
        sessions = machine.get_sessions()
    except Exception:  # fails open: a process table that cannot be read lists nothing
        print("sessions  the process table could not be read")
        return
    count, agents = machine.count_totals(sessions)
    print(f"sessions  {count} live, {agents} agents running")
    for s in sessions:
        print(f"  pid {s.pid}  {s.repo or 'unknown repo'}  {s.agents} agents")


def main():
    parser = argparse.ArgumentParser(prog="epf3-slot", description=__doc__.split("\n\n")[0])
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--slots", type=int, default=1, help="slots this command holds, up to the machine's count")
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    if args.status:
        print_status()
        return 0
    command = argv[split + 1:]
    if not command or args.slots < 1:
        parser.error("usage: epf3-slot [--slots N] -- <command>, or epf3-slot --status")
    return run_command(command, args.slots)


if __name__ == "__main__":
    sys.exit(main())
