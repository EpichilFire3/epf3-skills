"""A preview command with no Screens table, or no design doc, gets one screen.

Expected values come from spec frontend-visual-suite Failure 11 (given a preview command and a design doc
with no Screens table, or no design doc, the audit renders the preview URL as one screen in its default
state and reports "no Screens table") and Behaviour 17 (renders at 375, 768 and 1440 px wide; at device
scale 1, Behaviour 22, a tile is as wide as its render).

Runs (conftest.py): roots_run (no design doc), ghost_run (a design doc with a Tokens table and no Screens
table).
"""

import pytest

RUNS = [pytest.param("roots_run", id="no-design-doc"), pytest.param("ghost_run", id="no-screens-table")]


@pytest.mark.parametrize("run_name", RUNS)
def test_audit_reports_no_screens_table(request, run_name):
    run = request.getfixturevalue(run_name)

    assert "no screens table" in run.report.lower(), run.describe()


@pytest.mark.parametrize("run_name", RUNS)
def test_audit_renders_the_preview_url_at_the_three_widths(request, run_name):
    run = request.getfixturevalue(run_name)
    widths = {width for _, width, _ in run.tiles()}

    assert sorted(widths & {375, 768, 1440}) == [375, 768, 1440], f"png widths {sorted(widths)}\n{run.describe()}"
