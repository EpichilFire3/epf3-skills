"""The test author's stop check refuses a wall-clock read outside a pinned-time fixture.

Spec rerun-radius, Behaviour 34; ticket RR-14, criterion 1: given a test body calling a wall-clock
read, when the author tries to finish, the stop check refuses and names the file and line. The
patterns are the five wall-clock reads sensor 6 lists (unslop-tests.md row 6), one sample per
pattern; the samples in fixtures/ spell them out. A pinned-time fixture is a pytest fixture
function or a beforeEach/beforeAll block, so a plain helper function, module level and an afterEach
block are outside one.
"""

import pytest

# (sample in fixtures/, the line of its clock read)
OUTSIDE_A_FIXTURE = [
    pytest.param("body_datetime_now.py.txt", 5, id="datetime_now_in_test_body"),
    pytest.param("body_date_today.py.txt", 5, id="date_today_in_test_body"),
    pytest.param("body_time_time.py.txt", 5, id="time_time_in_test_body"),
    pytest.param("body_date_now.test.ts.txt", 3, id="date_now_in_test_body"),
    pytest.param("body_new_date.test.ts.txt", 3, id="new_date_in_test_body"),
    pytest.param("helper_time_time.py.txt", 5, id="read_in_plain_helper_function"),
    pytest.param("module_level_datetime_now.py.txt", 3, id="read_at_module_level"),
    pytest.param("after_each_date_now.test.ts.txt", 4, id="read_in_after_each_block"),
]


@pytest.mark.parametrize("sample, line", OUTSIDE_A_FIXTURE)
def test_stop_check_blocks_a_wall_clock_read_outside_a_pinned_time_fixture(
    stop_check, stop_verdict, sample, line
):
    result = stop_check(sample)

    decision, _reason = stop_verdict(result)

    assert decision == "block", (
        f"exit {result.returncode}, stdout {result.stdout!r}, stderr {result.stderr!r}"
    )


@pytest.mark.parametrize("sample, line", OUTSIDE_A_FIXTURE)
def test_stop_check_reason_names_the_file_and_line_of_the_read(
    stop_check, stop_verdict, flagged_lines, sample, line
):
    result = stop_check(sample)

    _decision, reason = stop_verdict(result)

    assert flagged_lines(reason, sample, {line}) == {line}, (
        f"exit {result.returncode}, stdout {result.stdout!r}, stderr {result.stderr!r}"
    )
