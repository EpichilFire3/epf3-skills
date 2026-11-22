"""The test author's stop check allows a wall-clock read only under a clock freeze in the same file.

Spec rerun-radius, Behaviour 34; ticket RR-14, criterion 2; L1 spec Addendum 1, behaviours 46 and 47.

Behaviour 46: "A wall-clock read in a test file passes the test author's stop check ... only when a
clock freeze surrounds it in that file", and "A pytest fixture or a beforeEach/beforeAll hook gets no
exemption of its own: a fixture that returns the real clock is refused, and one that freezes the
clock passes because of the freeze." Behaviour 47: "A wall-clock read whose freeze is entered outside
the file (through an imported helper) has no freeze in the file and is refused by the stop check,
naming the line".

Each allowed sample carries its clock reads under one freeze kind and nothing else the hygiene check
reports, so the stop is allowed: exit 0 and no block. Each refused sample names, per read, whether
a freeze covers it; the block names exactly the uncovered lines.
"""

import pytest

# (sample, line of its one clock read): a fixture or hook that reads the real clock, no freeze.
REAL_CLOCK_IN_A_FIXTURE_OR_HOOK = [
    pytest.param("fixture_datetime_now.py.txt", 8, id="pytest_fixture_datetime_now"),
    pytest.param("fixture_date_today.py.txt", 8, id="pytest_fixture_date_today"),
    pytest.param("fixture_args_time_time.py.txt", 8, id="pytest_fixture_with_arguments_time_time"),
    pytest.param("before_each_date_now.test.ts.txt", 4, id="before_each_date_now"),
    pytest.param("before_all_new_date.test.ts.txt", 4, id="before_all_new_date"),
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

# (sample, clock-read lines in the sample, the lines with no freeze around them in the file)
NO_FREEZE_IN_THE_FILE = [
    pytest.param(
        "monkeypatch_after_read_time_time.py.txt", {5}, {5}, id="read_before_a_later_monkeypatch"
    ),
    pytest.param(
        "monkeypatch_time_reads_date_today.py.txt", {6}, {6}, id="monkeypatch_names_another_clock_function"
    ),
    pytest.param(
        "fake_timers_after_read_date_now.test.ts.txt", {2}, {2}, id="read_before_a_later_use_fake_timers"
    ),
    pytest.param(
        "freezing_fixture_not_requested.py.txt", {14, 18}, {18}, id="test_not_requesting_the_freezing_fixture"
    ),
    pytest.param(
        "before_each_freeze_other_describe.test.ts.txt",
        {7, 13},
        {13},
        id="test_outside_the_freezing_before_each_describe",
    ),
    pytest.param("helper_freeze_datetime_now.py.txt", {8}, {8}, id="python_freeze_in_imported_helper"),
    pytest.param("helper_freeze_date_now.test.ts.txt", {8}, {8}, id="typescript_freeze_in_imported_helper"),
]


@pytest.mark.parametrize("sample, line", REAL_CLOCK_IN_A_FIXTURE_OR_HOOK)
def test_stop_check_refuses_a_fixture_or_hook_that_reads_the_real_clock(
    stop_check, stop_verdict, flagged_lines, sample, line
):
    result = stop_check(sample)

    decision, reason = stop_verdict(result)

    assert decision == "block", f"stdout {result.stdout!r}, stderr {result.stderr!r}"
    assert flagged_lines(reason, sample, {line}) == {line}, reason


@pytest.mark.parametrize("sample", UNDER_A_CLOCK_FREEZE)
def test_stop_check_allows_a_wall_clock_read_under_a_clock_freeze(stop_check, stop_verdict, sample):
    result = stop_check(sample)

    decision, _reason = stop_verdict(result)

    assert (result.returncode, decision) == (0, "allow"), (
        f"stdout {result.stdout!r}, stderr {result.stderr!r}"
    )


@pytest.mark.parametrize("sample, candidates, unfrozen", NO_FREEZE_IN_THE_FILE)
def test_stop_check_refuses_a_read_with_no_clock_freeze_around_it_in_the_file(
    stop_check, stop_verdict, flagged_lines, sample, candidates, unfrozen
):
    result = stop_check(sample)

    decision, reason = stop_verdict(result)

    assert decision == "block", f"stdout {result.stdout!r}, stderr {result.stderr!r}"
    assert flagged_lines(reason, sample, candidates) == unfrozen, reason
