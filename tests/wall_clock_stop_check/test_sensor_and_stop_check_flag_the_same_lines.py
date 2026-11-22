"""The test-unslop pass's wall-clock sensor and the test author's stop check flag the same lines.

Spec rerun-radius, Behaviour 34 ("with the same patterns as the test-unslop pass's wall-clock
sensor"); ticket RR-14, criterion 3. unslop-tests.md row 6 says sensor 6 is the hygiene script and
that the stop check runs the same script; the sensor is the script's command mode, the stop check
its Stop mode.

L1 spec Addendum 1, behaviour 46: a read passes "the test author's stop check, and the test-unslop
wall-clock sensor, only when a clock freeze surrounds it in that file", and a fixture or a
beforeEach/beforeAll hook "gets no exemption of its own". Behaviour 47: a read whose freeze is
entered in an imported helper is refused by the stop check, naming the line, and "the sensor reports
it as a finding the same way".

Each mixed sample holds a fixture or hook reading the real clock, a read in a test body, a read under
a freeze, and a read in a later test the freeze does not cover: mixed.py.txt at lines 10 (pytest
fixture), 14, 19 (freeze_time decorator) and 23; mixed.test.ts.txt at lines 4 (beforeEach), 8, 14
(after useFakeTimers in the same test) and 18. Both modes flag every line but the frozen one.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
UNSLOP = REPO / "skills" / "run-tests" / "unslop-tests.md"

# (sample, clock-read lines in the sample, the lines with no freeze around them in the file)
MIXED = [
    pytest.param("mixed.py.txt", {10, 14, 19, 23}, {10, 14, 23}, id="python"),
    pytest.param("mixed.test.ts.txt", {4, 8, 14, 18}, {4, 8, 18}, id="typescript"),
    pytest.param(
        "fixture_datetime_now.py.txt", {8}, {8}, id="pytest_fixture_datetime_now"
    ),
    pytest.param("fixture_date_today.py.txt", {8}, {8}, id="pytest_fixture_date_today"),
    pytest.param(
        "fixture_args_time_time.py.txt", {8}, {8}, id="pytest_fixture_with_arguments_time_time"
    ),
    pytest.param("before_each_date_now.test.ts.txt", {4}, {4}, id="before_each_date_now"),
    pytest.param("before_all_new_date.test.ts.txt", {4}, {4}, id="before_all_new_date"),
    pytest.param("helper_freeze_datetime_now.py.txt", {8}, {8}, id="python_freeze_in_imported_helper"),
    pytest.param(
        "helper_freeze_date_now.test.ts.txt", {8}, {8}, id="typescript_freeze_in_imported_helper"
    ),
]

REAL_CLOCK_IN_A_FIXTURE_OR_HOOK = [
    pytest.param("fixture_datetime_now.py.txt", id="pytest_fixture_datetime_now"),
    pytest.param("fixture_date_today.py.txt", id="pytest_fixture_date_today"),
    pytest.param("fixture_args_time_time.py.txt", id="pytest_fixture_with_arguments_time_time"),
    pytest.param("before_each_date_now.test.ts.txt", id="before_each_date_now"),
    pytest.param("before_all_new_date.test.ts.txt", id="before_all_new_date"),
]

UNDER_A_CLOCK_FREEZE = [
    pytest.param("freeze_time_block_datetime_now.py.txt", id="freeze_time_context_manager"),
    pytest.param("time_machine_block_time_time.py.txt", id="time_machine_travel_context_manager"),
    pytest.param("freeze_time_decorator_date_today.py.txt", id="freeze_time_function_decorator"),
    pytest.param(
        "time_machine_class_decorator_datetime_now.py.txt", id="time_machine_travel_class_decorator"
    ),
    pytest.param("freezer_requested_datetime_now.py.txt", id="test_requests_freezer"),
    pytest.param("monkeypatch_time_time.py.txt", id="earlier_monkeypatch_of_the_same_clock_function"),
    pytest.param("freezing_fixture_reads_datetime_now.py.txt", id="fixture_reads_inside_its_own_freeze"),
    pytest.param(
        "freezing_fixture_requested_datetime_now.py.txt", id="test_requests_a_fixture_freezing_its_yield"
    ),
    pytest.param("freezer_fixture_requested_date_today.py.txt", id="test_requests_a_fixture_using_freezer"),
    pytest.param("fake_timers_date_now.test.ts.txt", id="earlier_use_fake_timers_in_the_test"),
    pytest.param("set_system_time_new_date.test.ts.txt", id="earlier_set_system_time_in_the_test"),
    pytest.param(
        "before_each_freeze_nested_describe.test.ts.txt", id="freezing_before_each_covers_nested_describe"
    ),
    pytest.param("before_all_freeze_new_date.test.ts.txt", id="hook_reads_after_its_own_freeze"),
]


def _sensor_cells(number):
    """The cells of the sensor table row whose # column is `number`."""
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in UNSLOP.read_text(encoding="utf-8").splitlines()
        if line.lstrip().startswith("|")
    ]
    return [cells for cells in rows if cells[0] == str(number)][0]


@pytest.mark.parametrize("sample, candidates, unfrozen", MIXED)
@pytest.mark.parametrize("mode", ["sensor", "stop_check"])
def test_sensor_and_stop_check_flag_the_same_wall_clock_lines(
    findings_text, flagged_lines, mode, sample, candidates, unfrozen
):
    text = findings_text(mode, sample)

    assert flagged_lines(text, sample, candidates) == unfrozen, text


@pytest.mark.parametrize(
    "sample",
    [
        pytest.param("mixed.py.txt", id="python"),
        pytest.param("mixed.test.ts.txt", id="typescript"),
    ],
)
def test_sensor_exits_1_on_a_file_with_a_wall_clock_read_outside_a_fixture(sensor, sample):
    result = sensor(sample)

    assert result.returncode == 1, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


@pytest.mark.parametrize("sample", REAL_CLOCK_IN_A_FIXTURE_OR_HOOK)
def test_sensor_exits_1_on_a_fixture_or_hook_that_reads_the_real_clock(sensor, sample):
    result = sensor(sample)

    assert result.returncode == 1, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


@pytest.mark.parametrize("sample", UNDER_A_CLOCK_FREEZE)
def test_sensor_exits_0_on_a_read_under_a_clock_freeze(sensor, sample):
    result = sensor(sample)

    assert result.returncode == 0, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


def test_sensor_6_is_run_by_the_hygiene_script():
    how_run = _sensor_cells(6)[2]

    assert re.search(r"(?i)\bhygiene script\b|check-test-hygiene\.py", how_run), how_run
