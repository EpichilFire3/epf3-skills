"""The test author's stop check allows a wall-clock read inside a pinned-time fixture.

Spec rerun-radius, Behaviour 34; ticket RR-14, criterion 2: given the same read inside a pinned-time
fixture, the stop check allows it. A pinned-time fixture is a pytest fixture function, or a
beforeEach/beforeAll block (unslop-tests.md row 6). Each sample carries one clock read, inside its
fixture, and nothing else the hygiene check reports, so the stop is allowed: exit 0 and no block.
"""

import pytest

INSIDE_A_FIXTURE = [
    pytest.param("fixture_datetime_now.py.txt", id="pytest_fixture_datetime_now"),
    pytest.param("fixture_date_today.py.txt", id="pytest_fixture_date_today"),
    pytest.param("fixture_args_time_time.py.txt", id="pytest_fixture_with_arguments_time_time"),
    pytest.param("before_each_date_now.test.ts.txt", id="before_each_date_now"),
    pytest.param("before_all_new_date.test.ts.txt", id="before_all_new_date"),
]


@pytest.mark.parametrize("sample", INSIDE_A_FIXTURE)
def test_stop_check_allows_a_wall_clock_read_inside_a_pinned_time_fixture(
    stop_check, stop_verdict, sample
):
    result = stop_check(sample)

    decision, _reason = stop_verdict(result)

    assert (result.returncode, decision) == (0, "allow"), (
        f"stdout {result.stdout!r}, stderr {result.stderr!r}"
    )
