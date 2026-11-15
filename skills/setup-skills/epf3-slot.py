#!/usr/bin/env python3
"""epf3-slot: what is loading this machine. Setup links it onto the user's PATH as `epf3-slot`.

  epf3-slot --status    the machine level, load and cores, available memory, the slot count,
                        and every live Claude session with its repo and running agents
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "hooks"))
import machine  # noqa: E402  (the path above is where it lives)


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
    parser.add_argument("--status", action="store_true", required=True)
    parser.parse_args()
    print_status()
    return 0


if __name__ == "__main__":
    sys.exit(main())
