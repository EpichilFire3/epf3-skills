"""A command run through the slot wrapper on a calm machine reads its worker count from EPF3_SLOTS.

Seam: `epf3-slot [--slots N] -- <command>` (ledger, Bundle, Seams), the command reading EPF3_SLOTS
from its own environment.

Spec test-time-budget, Behaviour 4: the slot wrapper hands every command it runs a worker count in
EPF3_SLOTS, the number of slots the command runs with, and never less than 1. Ticket #140, criteria
1 and 2: N slots declared on a calm machine reads N; no declaration reads 1. The machine has 3
slots (conftest MACHINE_SLOTS), so 3 is the declaration at the machine's count.
"""

import pytest

DECLARED = [
    pytest.param("1", "1", id="one-slot"),
    pytest.param("2", "2", id="two-slots"),
    pytest.param("3", "3", id="the-machine-count"),
]


@pytest.mark.parametrize("declared, expected", DECLARED)
def test_command_on_a_calm_machine_reads_the_declared_slot_count(
    declared, expected, slot_env, read_worker_count
):
    env = slot_env("calm")

    count = read_worker_count(env, "--slots", declared)

    assert count == expected


def test_command_with_no_slot_declaration_reads_1(slot_env, read_worker_count):
    env = slot_env("calm")

    count = read_worker_count(env)

    assert count == "1"


INHERITED = [
    pytest.param("7", id="another-count"),
    pytest.param("", id="empty"),
    pytest.param("0", id="zero"),
]


@pytest.mark.parametrize("inherited", INHERITED)
def test_worker_count_already_in_the_callers_environment_is_replaced_by_the_wrappers(
    inherited, slot_env, read_worker_count
):
    env = slot_env("calm")
    env["EPF3_SLOTS"] = inherited

    count = read_worker_count(env, "--slots", "2")

    assert count == "2"


def test_command_run_with_no_slot_when_the_slot_state_is_unusable_reads_1(
    tmp_path, slot_env, read_worker_count
):
    not_a_directory = tmp_path / "state-is-a-file"
    not_a_directory.write_text("", encoding="utf-8")
    env = slot_env("calm")
    env["XDG_STATE_HOME"] = str(not_a_directory)

    count = read_worker_count(env, "--slots", "2")

    assert count == "1"
