"""A command that waited for slots on a strained machine reads the slots it holds when it starts.

Seam: `epf3-slot --slots N -- <command>` (ledger, Bundle, Seams), the command reading EPF3_SLOTS
from its own environment.

Spec test-time-budget, Failure 28: the machine is strained and the full run waits for slots; it runs
with the slots it holds once it starts, and EPF3_SLOTS carries that number. Behaviour 4: a command
that ran with no slot (it waited, none freed, and it ran at the lowest priority) gets 1. Ticket #140,
criteria 3 and 4.

The machine has 3 slots (conftest MACHINE_SLOTS). Another wrapper holds some of them for the whole
test, so the slots free when the command starts are 3 minus that holder's count. In the waiting case
the holder holds all 3 when the command starts and lets them go while the command waits.
"""

import pytest

PARTLY_TAKEN = [
    pytest.param(1, "3", "2", id="fewer-free-than-wanted"),
    pytest.param(1, "2", "2", id="wanted-slots-free"),
]


@pytest.mark.parametrize("held_by_another, declared, expected", PARTLY_TAKEN)
def test_command_on_a_strained_machine_reads_the_slots_it_holds_at_start(
    held_by_another, declared, expected, hold_slots, slot_env, read_worker_count
):
    hold_slots(held_by_another)
    env = slot_env("strained")

    count = read_worker_count(env, "--slots", declared)

    assert count == expected


def test_command_that_waited_on_a_strained_machine_reads_the_slots_it_holds_once_it_starts(
    hold_slots, slot_env, read_worker_count, wait_until_another_waits
):
    holder = hold_slots(3)
    env = slot_env("strained", margin_s=30)

    def free_the_slots_while_the_wrapper_waits(wrapper):
        wait_until_another_waits(wrapper)
        holder.stdin.close()

    count = read_worker_count(env, "--slots", "2", while_running=free_the_slots_while_the_wrapper_waits)

    assert count == "2"


def test_command_on_a_strained_machine_that_got_no_slot_reads_1(
    hold_slots, slot_env, read_worker_count
):
    hold_slots(3)
    env = slot_env("strained")

    count = read_worker_count(env, "--slots", "2")

    assert count == "1"
