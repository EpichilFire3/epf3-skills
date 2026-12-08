"""A command through the slot wrapper holds a memory budget per worker as well as cores.

Expected values come from ticket #184, criterion 3 ("Given a per-worker budget of G GB and M GB
available, when a command asks for N slots, then it starts with at most the slots M covers at G each,
and waits while that is zero") and criterion 4 ("Given no per-worker budget configured, then the 2 GB
default applies, and `epf3-slot --status` prints the budget in force"), and the Bundle: DEFAULTS
`worker_mem_gb: 2`, "Memory and config are read again each poll, so freed memory or a lowered budget
lets it start", and `--status` prints "the per-worker memory budget".

Seam: `epf3-slot [--slots N] -- <command>` and `epf3-slot --status` (ledger, Bundle, Seams), run as
programs by the harness in conftest.py. The memory the wrapper reads is the machine's own
MemAvailable (ledger, Bundle, Externals), so the budget is arranged from that same reading: a budget
of M/1.5 GB covers one worker, M/2.5 covers two, M/5 covers five, each far enough from a whole number
that memory drifting a little between the reading here and the wrapper's changes nothing. The expected
slot counts are literals.

The status line is found by the words "budget", "per worker" or "worker_mem" and read as GB, the unit
the config key and the ticket use.
"""

import json
import os
import re
import subprocess
import sys
import time
import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SLOT_SCRIPT = REPO / "skills" / "setup-skills" / "epf3-slot.py"
MACHINE_PATH = REPO / "skills" / "setup-skills" / "hooks" / "machine.py"

SUBPROCESS_TIMEOUT_S = 120

# A budget no real machine's memory covers once: zero workers fit.
NO_WORKER_FITS_GB = 1000000
# A budget any real machine's memory covers many times over.
EVERY_WORKER_FITS_GB = 0.001

# The stub records the per-worker budget the config holds at the moment it starts, so the order
# "budget lowered, then the command started" is read from a file, not from a clock.
RECORD_START = (
    "import json, sys\n"
    "with open(sys.argv[2], encoding='utf-8') as config:\n"
    "    budget = json.load(config)['worker_mem_gb']\n"
    "with open(sys.argv[1], 'w', encoding='utf-8') as out:\n"
    "    out.write(repr(budget))\n"
)

BUDGET_LINE = re.compile(r"budget|per[- ]worker|worker_mem", re.IGNORECASE)


def available_gb():
    """The machine's MemAvailable in GB, the reading the wrapper's budget is arranged against."""
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / (1024 * 1024)
    raise RuntimeError("no MemAvailable line in /proc/meminfo")


def standalone_number(number):
    """A pattern for `number` as its own figure in a line: 2 and 2.0 match, 12 and 2.5 do not."""
    return re.compile(r"(?<![\d.])" + re.escape(str(number)) + r"(\.0+)?(?![\d.])")


@pytest.fixture
def machine():
    spec = importlib.util.spec_from_file_location("memory_budget_machine", MACHINE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def budget_lines(slot_env, elsewhere):
    """Run `epf3-slot --status` on a calm machine with `overrides` and return its budget lines.

    With no worker_mem_gb override the config holds no per-worker budget at all (None leaves the key
    out), so the default the wrapper applies is the one `--status` prints.
    """

    def run(**overrides):
        overrides = {"worker_mem_gb": None, **overrides}
        done = subprocess.run(
            [sys.executable, str(SLOT_SCRIPT), "--status"],
            cwd=str(elsewhere),
            env=slot_env("calm", **overrides),
            text=True,
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT_S,
        )
        return [line for line in done.stdout.splitlines() if BUDGET_LINE.search(line)]

    return run


COVERED = [
    pytest.param(1.5, "3", "1", id="memory-covers-one-worker"),
    pytest.param(2.5, "3", "2", id="memory-covers-two-workers"),
    pytest.param(5, "3", "3", id="memory-covers-more-than-asked"),
]


@pytest.mark.parametrize("workers_covered, asked, expected", COVERED)
def test_command_starts_with_no_more_slots_than_available_memory_covers(
    workers_covered, asked, expected, slot_env, read_worker_count
):
    budget_gb = available_gb() / workers_covered
    env = slot_env("calm", worker_mem_gb=budget_gb)

    count = read_worker_count(env, "--slots", asked)

    assert count == expected


def test_command_waits_while_no_worker_fits_in_memory_and_starts_when_the_budget_is_lowered(
    tmp_path, slot_env, elsewhere, state_home, machine
):
    env = slot_env("calm", worker_mem_gb=NO_WORKER_FITS_GB)
    config_path = Path(env["XDG_CONFIG_HOME"]) / "epf3" / "machine.json"
    slots_dir = state_home / "epf3" / "slots"
    started = tmp_path / "budget-at-start.txt"
    wrapper = subprocess.Popen(
        [
            sys.executable, str(SLOT_SCRIPT), "--slots", "1", "--",
            sys.executable, "-c", RECORD_START, str(started), str(config_path),
        ],
        cwd=str(elsewhere),
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        deadline = time.monotonic() + SUBPROCESS_TIMEOUT_S
        while len(machine.read_holders(slots_dir)) < 1:
            if wrapper.poll() is not None:
                raise RuntimeError(f"the wrapper ended before it waited: exit {wrapper.returncode}")
            if time.monotonic() > deadline:
                raise RuntimeError("the wrapper never recorded itself as a holder")
        started_before_lowering = started.exists()
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["worker_mem_gb"] = EVERY_WORKER_FITS_GB
        replacement = config_path.with_name("machine.json.new")
        replacement.write_text(json.dumps(config), encoding="utf-8")
        os.replace(replacement, config_path)
        wrapper.communicate(timeout=SUBPROCESS_TIMEOUT_S)
    finally:
        wrapper.kill()
        wrapper.communicate()

    assert not started_before_lowering
    assert float(started.read_text(encoding="utf-8")) == EVERY_WORKER_FITS_GB


def test_status_prints_the_default_budget_of_2_gb_when_none_is_configured(budget_lines):
    lines = budget_lines()

    assert standalone_number(2).search(" ".join(lines)), f"no status line gives a 2 GB budget: {lines}"


def test_status_prints_the_configured_budget(budget_lines):
    lines = budget_lines(worker_mem_gb=7)

    assert standalone_number(7).search(" ".join(lines)), f"no status line gives a 7 GB budget: {lines}"
