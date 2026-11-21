"""The new-test time of a focused run: the summed durations of the ticket's own test files.

Seam: `suite-history.py newtime (--durations FILE | --json FILE) --files PATH...` (ledger, Bundle,
Signatures), run in a subprocess like the other subcommands. Its help: the summed per-test durations
(pytest `--durations=0` text, or a jest or vitest JSON report) of the tests whose file is one of PATH,
the ticket's own test files. Tests of any other file the run selected never count. Prints one
`New-test time` line; a report that cannot be read prints `New-test time  unparsed`. It always exits 0.

Spec test-time-budget, Behaviour 16 and Failure 30, data flow "Focused run to new-test time" step 3,
and ticket TTB-05 criteria 1, 2 and 3. The figure is read as seconds; every input sums to a whole
number of seconds, so no precision is assumed; pytest inputs carry only `call` lines (ledger, Rulings).
"""

import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

HISTORY_SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "run-tests" / "suite-history.py"
SUBPROCESS_TIMEOUT_S = 120

NEW_TEST_TIME = "New-test time"
UNPARSED_LINE = "New-test time  unparsed"

OWN = "tests/area/test_own.py"
SECOND_OWN = "tests/area/test_more.py"
KEPT = "tests/kept/test_kept.py"

DURATIONS_HEADER = "============================= slowest durations =============================="

FIGURE = re.compile(r"(\d+(?:\.\d+)?)\s*(ms\b)?")


def durations_text(lines, summary):
    """A pytest `-q --durations=0` tail: the durations header, the given lines, the summary line."""
    return "\n".join([DURATIONS_HEADER, *lines, "", summary]) + "\n"


def new_test_seconds(stdout):
    """The figure on the `New-test time` line in seconds; the raw text when no such line holds a number."""
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith(NEW_TEST_TIME):
            match = FIGURE.search(stripped[len(NEW_TEST_TIME):])
            if match is None:
                return stripped
            value = Decimal(match.group(1))
            return value / 1000 if match.group(2) else value
    return stdout


@pytest.fixture
def run_newtime(tmp_path, git_env):
    """Write `content` as the report (None leaves the file missing); run `newtime` on it with `files`."""

    def run(flag, content, files):
        report = tmp_path / ("report.json" if flag == "--json" else "durations.txt")
        if content is not None:
            report.write_text(content, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(HISTORY_SCRIPT), "newtime", flag, str(report), "--files", *files],
            cwd=str(tmp_path),
            env=git_env,
            text=True,
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


def test_newtime_sums_the_durations_of_every_own_file(run_newtime):
    report = durations_text(
        [
            f"2.50s call     {SECOND_OWN}::test_two",
            f"1.50s call     {OWN}::test_one",
        ],
        "2 passed in 4.03s",
    )

    done = run_newtime("--durations", report, [OWN, SECOND_OWN])

    assert new_test_seconds(done.stdout) == Decimal("4")


def test_newtime_leaves_out_a_kept_test_of_another_file(run_newtime):
    report = durations_text(
        [
            f"7.00s call     {KEPT}::test_kept",
            f"2.50s call     {OWN}::test_two",
            f"1.50s call     {OWN}::test_one",
        ],
        "3 passed in 11.03s",
    )

    done = run_newtime("--durations", report, [OWN])

    assert new_test_seconds(done.stdout) == Decimal("4")


@pytest.mark.parametrize(
    "other",
    [
        pytest.param("tests/other/test_own.py", id="same-name-other-folder"),
        pytest.param("tests/area/test_own_extra.py", id="shared-stem"),
        pytest.param("xtests/area/test_own.py", id="own-path-as-suffix"),
    ],
)
def test_newtime_leaves_out_a_file_that_is_not_an_own_file(other, run_newtime):
    report = durations_text(
        [
            f"7.00s call     {other}::test_other",
            f"2.50s call     {OWN}::test_two",
            f"1.50s call     {OWN}::test_one",
        ],
        "3 passed in 11.03s",
    )

    done = run_newtime("--durations", report, [OWN])

    assert new_test_seconds(done.stdout) == Decimal("4")


def test_newtime_counts_parametrised_and_class_tests_of_an_own_file(run_newtime):
    report = durations_text(
        [
            f"7.00s call     {KEPT}::test_kept",
            f"2.50s call     {OWN}::TestOwn::test_two",
            f"1.50s call     {OWN}::test_one[case-a]",
        ],
        "3 passed in 11.03s",
    )

    done = run_newtime("--durations", report, [OWN])

    assert new_test_seconds(done.stdout) == Decimal("4")


def test_newtime_counts_only_own_files_of_a_jest_report(run_newtime, make_jest_report):
    own = "/work/app/src/own.test.js"
    second_own = "/work/app/src/more.test.js"
    kept = "/work/app/src/kept.test.js"
    report = make_jest_report([(kept, 7000), (own, 1500), (second_own, 2500)])

    done = run_newtime("--json", json.dumps(report), [own, second_own])

    assert new_test_seconds(done.stdout) == Decimal("4")


def test_newtime_of_a_run_with_no_own_test_is_zero(run_newtime):
    report = durations_text([f"7.00s call     {KEPT}::test_kept"], "1 passed in 7.02s")

    done = run_newtime("--durations", report, [OWN])

    assert new_test_seconds(done.stdout) == Decimal("0")


def test_newtime_prints_one_new_test_time_line(run_newtime):
    report = durations_text(
        [
            f"7.00s call     {KEPT}::test_kept",
            f"2.50s call     {SECOND_OWN}::test_two",
            f"1.50s call     {OWN}::test_one",
        ],
        "3 passed in 11.03s",
    )

    done = run_newtime("--durations", report, [OWN, SECOND_OWN])

    printed = [line.strip() for line in done.stdout.splitlines() if line.strip()]
    assert len(printed) == 1, f"newtime printed {printed!r}"
    assert printed[0].startswith(NEW_TEST_TIME)


UNREADABLE = [
    pytest.param("--durations", None, id="missing-durations-file"),
    pytest.param("--json", None, id="missing-json-file"),
    pytest.param("--json", '{"testResults": [{"name": "/work/app/src/own.test.js", ', id="malformed-json"),
]


@pytest.mark.parametrize(("flag", "content"), UNREADABLE)
def test_newtime_of_an_unreadable_report_prints_unparsed(flag, content, run_newtime):
    done = run_newtime(flag, content, [OWN])

    assert done.stdout.strip() == UNPARSED_LINE


@pytest.mark.parametrize(("flag", "content"), UNREADABLE)
def test_newtime_of_an_unreadable_report_exits_zero(flag, content, run_newtime):
    done = run_newtime(flag, content, [OWN])

    assert done.returncode == 0, done.stderr


def test_newtime_of_a_large_new_test_time_exits_zero(run_newtime):
    report = durations_text([f"86400.00s call     {OWN}::test_one"], "1 passed in 86400.12s")

    done = run_newtime("--durations", report, [OWN])

    assert done.returncode == 0, done.stderr
