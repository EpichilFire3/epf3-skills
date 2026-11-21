"""The 25 slowest test files of a jest full run, by their per-file times.

Seam: `suite-history.py slowest --json FILE [--top 25]` (ledger, Bundle, Signatures): the slowest
test files of a jest `--json --outputFile` report, one `<seconds> <file>` per line.

Spec test-time-budget, Behaviour 11: for jest, the 25 slowest test files by their per-file times. A
file's time in jest's report is `endTime - startTime` in milliseconds; each file here holds one test
taking the file's whole time, so its assertion duration agrees. The spec states no order for the
list, so lines are compared as a set (ledger, Rulings). Ticket TTB-04 criterion 1.
"""

from decimal import Decimal

# file-01 to file-25, the names numbered_files gives the 25 slowest of any count from 25 up.
FILES_01_TO_25 = {
    "file-01.test.js", "file-02.test.js", "file-03.test.js", "file-04.test.js", "file-05.test.js",
    "file-06.test.js", "file-07.test.js", "file-08.test.js", "file-09.test.js", "file-10.test.js",
    "file-11.test.js", "file-12.test.js", "file-13.test.js", "file-14.test.js", "file-15.test.js",
    "file-16.test.js", "file-17.test.js", "file-18.test.js", "file-19.test.js", "file-20.test.js",
    "file-21.test.js", "file-22.test.js", "file-23.test.js", "file-24.test.js", "file-25.test.js",
}


def numbered_files(count):
    """`count` files, file-01 slowest at `count` seconds, each next one a second faster."""
    return [(f"/work/app/src/file-{index:02d}.test.js", (count - index + 1) * 1000) for index in range(1, count + 1)]


def test_slowest_lists_the_25_slowest_of_26_files(make_jest_report, run_slowest, slowest_lines):
    report = make_jest_report(numbered_files(26))

    done = run_slowest(report)

    assert {name for _, name in slowest_lines(done.stdout)} == FILES_01_TO_25


def test_slowest_lists_every_file_of_a_report_with_25(make_jest_report, run_slowest, slowest_lines):
    report = make_jest_report(numbered_files(25))

    done = run_slowest(report)

    assert {name for _, name in slowest_lines(done.stdout)} == FILES_01_TO_25


def test_slowest_with_top_2_lists_the_two_slowest_files_with_their_seconds(
    make_jest_report, run_slowest, slowest_lines
):
    report = make_jest_report(
        [
            ("/work/app/src/mid.test.js", 2000),
            ("/work/app/src/slow.test.js", 3500),
            ("/work/app/src/fast.test.js", 500),
        ]
    )

    done = run_slowest(report, "--top", "2")

    assert slowest_lines(done.stdout) == {(Decimal("3.5"), "slow.test.js"), (Decimal("2"), "mid.test.js")}
