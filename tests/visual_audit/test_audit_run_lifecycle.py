"""One audit run: the slot wrapper, the wait for the URL, the stop of the process group, the output folder.

Expected values come from spec frontend-visual-suite Behaviour 17 (the audit runs through the slot
wrapper as a heavy command, starts the preview command, polls its URL, stops the process group it
started and records it in the report, writes only to its output folder and never changes the repo),
Failure 4 (a run that errors part way still stops the group and the report records it), and the
script's docstring (exit 2 when it could not run; the output folder holds report.md, preview.log and
the png files; the report is written in every case).

Runs (conftest.py): states_run (its preview binds after 2 s), clean_run (its preview starts a sleeping
grandchild in its group), exits_run (its preview starts a grandchild, then exits with status 3 without
serving). The preview records its process group id and the EPF3_SLOTS it sees.
"""

import os
import re

import pytest


def _stop_lines(run, pgid):
    return [
        line
        for line in run.report.splitlines()
        if re.search(r"(?<!\d)" + re.escape(pgid) + r"(?!\d)", line) and re.search(r"stop", line, re.IGNORECASE)
    ]


def test_audit_runs_the_preview_command_under_the_slot_wrapper(states_run):
    assert re.fullmatch(r"[1-9]\d*", states_run.record("slots")), (
        f"the preview saw EPF3_SLOTS={states_run.record('slots')!r}\n{states_run.describe()}"
    )


def test_audit_waits_for_a_preview_that_answers_after_two_seconds(states_run):
    assert states_run.returncode == 1, states_run.describe()


def test_audit_stops_the_preview_process_group_after_a_run(clean_run):
    pgid = int(clean_run.record("pgid"))

    with pytest.raises(ProcessLookupError):
        os.killpg(pgid, 0)


def test_audit_report_records_the_stopped_process_group(clean_run):
    assert _stop_lines(clean_run, clean_run.record("pgid")) != [], clean_run.describe()


def test_audit_writes_only_report_log_and_tiles_to_its_output_folder(clean_run):
    written = sorted(path.name for path in clean_run.out.iterdir())

    assert [name for name in written if name not in ("report.md", "preview.log") and not name.endswith(".png")] == [], (
        f"--out holds {written}"
    )


def test_audit_leaves_the_product_repo_unchanged(clean_run):
    assert clean_run.repo_after == clean_run.repo_before


def test_audit_exits_two_when_the_preview_exits_before_answering(exits_run):
    assert exits_run.returncode == 2, exits_run.describe()


def test_audit_stops_the_process_group_of_a_preview_that_exited(exits_run):
    pgid = int(exits_run.record("pgid"))

    with pytest.raises(ProcessLookupError):
        os.killpg(pgid, 0)


def test_audit_report_records_the_stop_when_the_preview_exited(exits_run):
    assert _stop_lines(exits_run, exits_run.record("pgid")) != [], exits_run.describe()
