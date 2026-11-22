"""The test-unslop pass's wall-clock sensor and the test author's stop check flag the same lines.

Spec rerun-radius, Behaviour 34 ("with the same patterns as the test-unslop pass's wall-clock
sensor"); ticket RR-14, criterion 3. unslop-tests.md row 6 says sensor 6 is the hygiene script and
that the stop check runs the same script; the sensor is the script's command mode, the stop check
its Stop mode.

Each mixed sample holds one clock read inside a pinned-time fixture and two in test bodies:
mixed.py.txt at lines 9 (pytest fixture), 13 and 17; mixed.test.ts.txt at lines 4 (beforeEach),
8 and 12. Both modes flag the two test-body lines and not the fixture line.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
UNSLOP = REPO / "skills" / "run-tests" / "unslop-tests.md"

# (sample, clock-read lines in the sample, the lines outside a fixture)
MIXED = [
    pytest.param("mixed.py.txt", {9, 13, 17}, {13, 17}, id="python"),
    pytest.param("mixed.test.ts.txt", {4, 8, 12}, {8, 12}, id="typescript"),
]

INSIDE_A_FIXTURE = [
    pytest.param("fixture_datetime_now.py.txt", id="pytest_fixture_datetime_now"),
    pytest.param("fixture_date_today.py.txt", id="pytest_fixture_date_today"),
    pytest.param("fixture_args_time_time.py.txt", id="pytest_fixture_with_arguments_time_time"),
    pytest.param("before_each_date_now.test.ts.txt", id="before_each_date_now"),
    pytest.param("before_all_new_date.test.ts.txt", id="before_all_new_date"),
]


def _sensor_cells(number):
    """The cells of the sensor table row whose # column is `number`."""
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in UNSLOP.read_text(encoding="utf-8").splitlines()
        if line.lstrip().startswith("|")
    ]
    return [cells for cells in rows if cells[0] == str(number)][0]


@pytest.mark.parametrize("sample, candidates, outside", MIXED)
@pytest.mark.parametrize("mode", ["sensor", "stop_check"])
def test_sensor_and_stop_check_flag_the_same_wall_clock_lines(
    findings_text, flagged_lines, mode, sample, candidates, outside
):
    text = findings_text(mode, sample)

    assert flagged_lines(text, sample, candidates) == outside, text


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


@pytest.mark.parametrize("sample", INSIDE_A_FIXTURE)
def test_sensor_exits_0_on_a_read_inside_a_pinned_time_fixture(sensor, sample):
    result = sensor(sample)

    assert result.returncode == 0, f"stdout {result.stdout!r}, stderr {result.stderr!r}"


def test_sensor_6_is_run_by_the_hygiene_script():
    how_run = _sensor_cells(6)[2]

    assert re.search(r"(?i)\bhygiene script\b|check-test-hygiene\.py", how_run), how_run
