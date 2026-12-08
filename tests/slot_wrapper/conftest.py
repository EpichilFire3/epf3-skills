"""Harness for the slot wrapper skills/setup-skills/epf3-slot.py, run as a program in temporary state.

Seam: the command-line contract `epf3-slot [--slots N] -- <command>` (ledger, Bundle, Seams), run as
`python3 <checkout>/skills/setup-skills/epf3-slot.py` in a subprocess because the script's hyphen
gives it no importable name. The command after `--` writes the EPF3_SLOTS it sees into a file, and
the test reads that file, so nothing the wrapper itself prints can mix into the value.

The machine level comes from machine.json under XDG_CONFIG_HOME (keys in machine.DEFAULTS; a known
key that is not a positive number makes the file ignored whole, so every key here is positive). The
slot lock files and holder records live under XDG_STATE_HOME/epf3/slots. Both point into tmp_path, so
no test touches the real machine's slots, which another repo may hold.

Slots on a strained machine are taken by another epf3-slot process (ledger, Bundle, Externals): a
wrapper on a calm config that shares the state directory, whose command prints a line once it runs
and then blocks on its stdin until the test's teardown closes it.
"""

import concurrent.futures
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SLOT_SCRIPT = REPO / "skills" / "setup-skills" / "epf3-slot.py"

# The slot count every machine.json here declares (DEFAULTS key `slots`).
MACHINE_SLOTS = 3

# A per-worker memory budget (DEFAULTS key `worker_mem_gb`) that any real machine's memory covers many
# times over, so the machine's own free memory never lowers the slots a command is granted below the
# MACHINE_SLOTS the harness fixes. A test that needs the 2 GB default passes worker_mem_gb=None to
# slot_env, which leaves the key out of machine.json.
EVERY_WORKER_FITS_GB = 0.001

# Every DEFAULTS key, each a positive number. Calm: no load or memory reading reaches a threshold.
# Strained: any load and any real memory reading is past both thresholds, while the critical floor
# stays low enough that the wrapper never waits on memory.
LEVEL_CONFIGS = {
    "calm": {
        "busy_load": 1000000,
        "strained_load": 1000000,
        "busy_mem_mb": 1,
        "strained_mem_mb": 1,
        "critical_mem_mb": 1,
        "slots": MACHINE_SLOTS,
        "worker_mem_gb": EVERY_WORKER_FITS_GB,
    },
    "strained": {
        "busy_load": 0.001,
        "strained_load": 0.001,
        "busy_mem_mb": 1000000000,
        "strained_mem_mb": 1000000000,
        "critical_mem_mb": 1,
        "slots": MACHINE_SLOTS,
        "worker_mem_gb": EVERY_WORKER_FITS_GB,
    },
}

READ_WORKER_COUNT = (
    "import os, sys\n"
    "with open(sys.argv[1], 'w', encoding='utf-8') as out:\n"
    "    out.write(os.environ.get('EPF3_SLOTS', '<unset>'))\n"
)

HOLD_UNTIL_STDIN_CLOSES = (
    "import os, sys\n"
    "print('HOLDING', os.environ.get('EPF3_SLOTS', '<unset>'), flush=True)\n"
    "sys.stdin.read()\n"
)

SUBPROCESS_TIMEOUT_S = 120


@pytest.fixture
def home(tmp_path):
    path = tmp_path / "home"
    path.mkdir()
    return path


@pytest.fixture
def state_home(tmp_path):
    """XDG_STATE_HOME shared by every wrapper in one test, so they see each other's slots."""
    path = tmp_path / "state"
    path.mkdir()
    return path


@pytest.fixture
def elsewhere(tmp_path):
    """A folder outside every repository, the working directory every wrapper runs from."""
    path = tmp_path / "elsewhere"
    path.mkdir()
    return path


@pytest.fixture
def slot_env(tmp_path, home, state_home):
    """The environment for a wrapper on a `calm` or `strained` machine, with no EPF3_SLOTS of its own."""

    def build(level, **overrides):
        config_home = tmp_path / f"config-{level}"
        machine_json = config_home / "epf3" / "machine.json"
        machine_json.parent.mkdir(parents=True, exist_ok=True)
        config = {**LEVEL_CONFIGS[level], **overrides}
        config = {key: value for key, value in config.items() if value is not None}
        machine_json.write_text(json.dumps(config), encoding="utf-8")
        env = dict(os.environ)
        env.pop("EPF3_SLOTS", None)
        env["HOME"] = str(home)
        env["XDG_CONFIG_HOME"] = str(config_home)
        env["XDG_STATE_HOME"] = str(state_home)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env

    return build


@pytest.fixture
def read_worker_count(tmp_path, elsewhere):
    """Run a command through the wrapper with `wrapper_args`; return the EPF3_SLOTS the command saw.

    A command that never ran gives a description of the wrapper's exit instead, so a failing
    assertion shows why.
    """

    def run(env, *wrapper_args, while_running=None):
        """`while_running(wrapper_process)`, when given, is called once the wrapper has started."""
        out = tmp_path / "worker-count.txt"
        command = [sys.executable, "-c", READ_WORKER_COUNT, str(out)]
        proc = subprocess.Popen(
            [sys.executable, str(SLOT_SCRIPT), *wrapper_args, "--", *command],
            cwd=str(elsewhere),
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            if while_running is not None:
                while_running(proc)
            _, stderr = proc.communicate(timeout=SUBPROCESS_TIMEOUT_S)
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
        if not out.exists():
            return f"<command did not run: exit {proc.returncode}: {stderr.strip()}>"
        return out.read_text(encoding="utf-8")

    return run


@pytest.fixture
def wait_until_another_waits(state_home):
    """Return once a second wrapper has recorded itself beside the holder, so it is waiting on slots.

    The holder records are read through machine.read_holders (ledger, Bundle, Signatures); the slot
    state is XDG_STATE_HOME/epf3/slots (machine.get_slots_dir). A waiting wrapper writes its holder
    record before it takes slots (plan_start). Raises when the wrapper ends first or never appears.
    """
    machine_path = REPO / "skills" / "setup-skills" / "hooks" / "machine.py"
    spec = importlib.util.spec_from_file_location("slot_wrapper_machine", machine_path)
    machine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(machine)
    slots_dir = state_home / "epf3" / "slots"

    def wait(wrapper):
        deadline = time.monotonic() + SUBPROCESS_TIMEOUT_S
        while len(machine.read_holders(slots_dir)) < 2:
            if wrapper.poll() is not None:
                raise RuntimeError(f"the waiting wrapper ended first: exit {wrapper.returncode}")
            if time.monotonic() > deadline:
                raise RuntimeError("the waiting wrapper never recorded itself as a holder")

    return wait


def _holding_count(stream):
    for line in stream:
        if line.startswith("HOLDING "):
            return line.split()[1]
    return "<holder ended before its command ran>"


@pytest.fixture
def hold_slots(tmp_path, slot_env, elsewhere):
    """Start another wrapper, on a calm machine, holding `count` slots until the test ends.

    Returns once the holder's command runs. Raises when it started with a count other than the
    one the arrangement needs.
    """
    holders = []

    def start(count):
        stderr_path = tmp_path / f"holder-{len(holders)}.stderr"
        stderr_file = stderr_path.open("w", encoding="utf-8")
        proc = subprocess.Popen(
            [
                sys.executable,
                str(SLOT_SCRIPT),
                "--slots",
                str(count),
                "--",
                sys.executable,
                "-c",
                HOLD_UNTIL_STDIN_CLOSES,
            ],
            cwd=str(elsewhere),
            env=slot_env("calm"),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr_file,
            text=True,
        )
        holders.append((proc, stderr_file))
        reader = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        started_with = reader.submit(_holding_count, proc.stdout)
        reader.shutdown(wait=False)
        try:
            held = started_with.result(timeout=SUBPROCESS_TIMEOUT_S)
        except concurrent.futures.TimeoutError:
            held = "<holder command did not start>"
        if held != str(count):
            stderr_file.flush()
            raise RuntimeError(
                f"slot holder started with {held}, the arrangement needs {count}: "
                f"{stderr_path.read_text(encoding='utf-8')}"
            )
        return proc

    yield start

    for proc, stderr_file in holders:
        proc.stdin.close()
        try:
            proc.wait(timeout=SUBPROCESS_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        stderr_file.close()
