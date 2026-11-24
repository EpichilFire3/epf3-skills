"""The pytest and jest radius runs report per-test durations, the input of the new-test time.

Expected values come from spec test-time-budget, Behaviour 16, data flow "Focused run to new-test
time" step 2, and ticket TTB-05: the run of the new tests reports per-test durations, which
`suite-history.py newtime` reads as pytest `--durations=0` text or a jest JSON report (ledger, Bundle,
Signatures). That run is the radius run in both profiles (spec rerun-radius, Behaviour 25: the first
radius run's per-test durations give the new-test time, as the focused run did before; ticket #156
What to build: the profiles name radius, wide and full runs instead of focused and full; ticket RR-04
criterion 3: a radius-run row and no focused-run row). That these runs stay serial is proven by
test_focused_run_stays_serial.py.

The seam is the Commands table of each stack profile; a radius row is one whose Step cell names the
radius run.
"""

import re

RADIUS = r"\bradius\b"
PYTEST_EVERY_DURATION = r"--durations=0\b"
JEST_JSON_REPORT = r"--json\b"


def test_pytest_focused_command_reports_every_test_duration(python_command_rows, row_step):
    radius = [row for row in python_command_rows if re.search(RADIUS, row_step(row), re.IGNORECASE)]
    assert radius, "the pytest profile's Commands table has no radius-run row"

    silent = [row for row in radius if not re.search(PYTEST_EVERY_DURATION, row)]

    assert silent == [], "a radius-run pytest command does not pass `--durations=0`"


def test_jest_radius_run_command_writes_a_json_report(jest_command_rows, row_step):
    radius = [row for row in jest_command_rows if re.search(RADIUS, row_step(row), re.IGNORECASE)]
    assert radius, "the jest profile's Commands table has no radius-run row"

    silent = [row for row in radius if not re.search(JEST_JSON_REPORT, row)]

    assert silent == [], "a radius-run jest command does not pass `--json`"
