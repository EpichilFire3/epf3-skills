"""A second command through the slot wrapper waits for slots a first holds, and never runs without one.

Expected values come from ticket #184, criterion 2 ("Given one command holding slots through
`epf3-slot`, when a second starts through `epf3-slot` and no slot is free, then the second waits until
the first releases and does not run at nice 19 with 0 slots") and criterion 5 ("Given a holder record
whose process has exited, when another command waits for a slot, then that holder's slots are released
and the command starts"), and the Bundle's docstring: "With no slot or no memory free it waits, however
long that takes".

Seam: `epf3-slot [--slots N] -- <command>` (ledger, Bundle, Seams), run as a program by the harness in
conftest.py. The machine has 3 slots (conftest MACHINE_SLOTS); another wrapper holds all 3.

The waiting case cannot be seen without letting time pass: the wrapper is watched for a fixed window
longer than the margin (margin_s=1, a key the conftest configs already carry) that the old behaviour
waited before running with no slot. The window is a bounded wait on the process, not a sleep.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SLOT_SCRIPT = REPO / "skills" / "setup-skills" / "epf3-slot.py"

MACHINE_SLOTS = 3
MARGIN_S = 1
OBSERVE_WINDOW_S = 4

WRITE_WORKER_COUNT = (
    "import os, sys\n"
    "with open(sys.argv[1], 'w', encoding='utf-8') as out:\n"
    "    out.write(os.environ.get('EPF3_SLOTS', '<unset>'))\n"
)

LEVELS = [
    pytest.param("calm", id="calm-machine"),
    pytest.param("strained", id="strained-machine"),
]


@pytest.mark.parametrize("level", LEVELS)
def test_second_command_does_not_run_while_the_first_holds_every_slot(
    level, hold_slots, slot_env, elsewhere, tmp_path
):
    hold_slots(MACHINE_SLOTS)
    env = slot_env(level, margin_s=MARGIN_S)
    ran = tmp_path / "second-ran.txt"
    second = subprocess.Popen(
        [sys.executable, str(SLOT_SCRIPT), "--slots", "2", "--", sys.executable, "-c", WRITE_WORKER_COUNT, str(ran)],
        cwd=str(elsewhere),
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            second.communicate(timeout=OBSERVE_WINDOW_S)
    finally:
        second.kill()
        second.communicate()

    assert not ran.exists(), "the second command ran while the first held every slot"


def test_second_command_starts_with_its_slots_once_the_first_releases(
    hold_slots, slot_env, read_worker_count, wait_until_another_waits
):
    holder = hold_slots(MACHINE_SLOTS)
    env = slot_env("calm")

    def release_while_the_second_waits(wrapper):
        wait_until_another_waits(wrapper)
        holder.stdin.close()

    count = read_worker_count(env, "--slots", "2", while_running=release_while_the_second_waits)

    assert count == "2"


@pytest.mark.parametrize("level", LEVELS)
def test_command_starts_with_its_slots_once_the_holder_process_has_exited(
    level, hold_slots, slot_env, read_worker_count
):
    holder = hold_slots(MACHINE_SLOTS)
    holder.kill()
    holder.wait()
    env = slot_env(level)

    count = read_worker_count(env, "--slots", "3")

    assert count == "3"
