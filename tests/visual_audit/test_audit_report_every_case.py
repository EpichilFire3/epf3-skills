"""The report is written in every case, over whatever an earlier run left in --out.

Expected values come from the script's docstring: exit 2 when it could not run ("the preview exited or
never answered, no browser, a bad argument"); "The report is written in every case, and the last line of
it is the summary"; "Earlier report.md, preview.log and .png files in it are replaced, before anything else
can fail".

Run (conftest.py): bad_preview_run. Its --preview value is a command with no `, then <url>` part. Before
the run, --out holds an earlier report.md (its text carries earlier-report-sentinel, its last line
"earlier summary: 7 measured, 0 exceptions"), an earlier preview.log (earlier-log-sentinel) and an earlier
tile, earlier-tile.png.
"""

EARLIER_SUMMARY = "earlier summary: 7 measured, 0 exceptions"


def test_bad_preview_value_exits_two(bad_preview_run):
    assert bad_preview_run.returncode == 2, bad_preview_run.describe()


def test_bad_preview_value_still_writes_the_report(bad_preview_run):
    assert (bad_preview_run.out / "report.md").is_file(), bad_preview_run.describe()


def test_report_replaces_the_earlier_report(bad_preview_run):
    assert "earlier-report-sentinel" not in bad_preview_run.report, bad_preview_run.describe()


def test_report_ends_with_its_own_summary_line(bad_preview_run):
    last = bad_preview_run.last_line()

    assert last != "", bad_preview_run.describe()
    assert last.strip() != EARLIER_SUMMARY, bad_preview_run.describe()


def test_earlier_tile_is_gone(bad_preview_run):
    assert not (bad_preview_run.out / "earlier-tile.png").exists(), sorted(p.name for p in bad_preview_run.out.iterdir())


def test_earlier_preview_log_is_replaced(bad_preview_run):
    log = bad_preview_run.out / "preview.log"
    text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""

    assert "earlier-log-sentinel" not in text, text
