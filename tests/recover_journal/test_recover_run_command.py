"""The command recover names for a dead ticket orchestrator.

Seam: `run_command(session) -> str` and `rerun_hint(session) -> str` in
skills/recover/hooks/journal.py, loaded by path (ledger, Bundle), and the `status` subcommand that
prints the hint. Spec two-level-orchestration, Behaviour 41: "Recover (24) names the run's command for
a dead tree whose topmost agent is a ticket orchestrator." Ticket TLO-08 criterion 4: the command is
`/implement epic <e>` or `/one-shot <slug>`.

Values from the Bundle: the repo root is CLAUDE_PROJECT_DIR, else the cwd. `run_command` returns
`/one-shot <slug>` when the one-shot run is bound to the session as run_guard decides it:
`<root>/.epf3/oneshot/active.json` names the session and has a `slug`, AND
`<root>/.epf3/oneshot/<slug>.md` has `Status: running` (the marker alone is not a bound run); else
`/implement epic <e>` when exactly one `<root>/.epf3/implement/epic-<e>.md` has a line `Status: running`; else the literal
`/implement epic <e> or /one-shot <slug>`. `rerun_hint` returns ` -> run <command> again; it
re-dispatches this orchestrator, which resumes from the stage ledgers`.

`python3 journal.py status` (Bundle round 1) prints to stdout, from the journals under
`<root>/.epf3/dispatch/<session>.jsonl`, this session (CLAUDE_CODE_SESSION_ID) first: each unfinished
agent as `  [<status>] <role>: <type> <agent id>`, an orchestrator line followed directly by
`rerun_hint(mine)`. Each other session with unfinished work gets a header `OTHER SESSION ...` and
`  <role>: <type> <agent id>` per agent; an orchestrator line gets `rerun_hint(<that session>)` only
when that session's process is gone. An agent recorded under a process that then ends is dead.
"""

import json

import pytest

SESSION = "sess-133"
SLUG = "two-level-orchestration"
OTHER_SESSION = "sess-134"
OTHER_SLUG = "other-run"
BOTH_FORMS = "/implement epic <e> or /one-shot <slug>"
HINT_TAIL = " again; it re-dispatches this orchestrator, which resumes from the stage ledgers"

ACTIVE = ".epf3/oneshot/active.json"
ONESHOT_LEDGER = f".epf3/oneshot/{SLUG}.md"
OTHER_LEDGER = f".epf3/oneshot/{OTHER_SLUG}.md"
BOUND = json.dumps({"session": SESSION, "slug": SLUG})
ONESHOT_RUNNING = f"# One-shot {SLUG}\n\nStatus: running\n"
ONESHOT_DONE = f"# One-shot {SLUG}\n\nStatus: done\n"
BOUND_RUN = {ACTIVE: BOUND, ONESHOT_LEDGER: ONESHOT_RUNNING}
OTHER_RUN = {
    ACTIVE: json.dumps({"session": OTHER_SESSION, "slug": OTHER_SLUG}),
    OTHER_LEDGER: f"# One-shot {OTHER_SLUG}\n\nStatus: running\n",
}

EPIC_120 = ".epf3/implement/epic-120.md"
EPIC_121 = ".epf3/implement/epic-121.md"
EPIC_110 = ".epf3/implement/epic-110.md"
RUNNING = "# Epic #120\n\nStatus: running\nBase: 313b375\n"
FINISHED = "# Epic #110\n\nStatus: done\nBase: 65d4da4\n"


@pytest.fixture
def project(checkout, monkeypatch):
    """The repo root, named by CLAUDE_PROJECT_DIR."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(checkout))
    return checkout


def write_files(root, files):
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (BOUND_RUN, f"/one-shot {SLUG}"),
        ({**BOUND_RUN, EPIC_120: RUNNING}, f"/one-shot {SLUG}"),
        ({**OTHER_RUN, EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: json.dumps({"session": SESSION}), EPIC_120: RUNNING}, "/implement epic 120"),
        ({**BOUND_RUN, ACTIVE: json.dumps({"slug": SLUG}), EPIC_120: RUNNING}, "/implement epic 120"),
        ({**BOUND_RUN, ACTIVE: '{"session": "sess-133", "slug": ', EPIC_120: RUNNING}, "/implement epic 120"),
        ({**BOUND_RUN, ACTIVE: json.dumps([SESSION, SLUG]), EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: BOUND, ONESHOT_LEDGER: ONESHOT_DONE, EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: BOUND, EPIC_120: RUNNING}, "/implement epic 120"),
        ({ACTIVE: BOUND, ONESHOT_LEDGER: ONESHOT_DONE}, BOTH_FORMS),
        ({EPIC_120: RUNNING}, "/implement epic 120"),
        ({EPIC_120: RUNNING, EPIC_110: FINISHED}, "/implement epic 120"),
        ({EPIC_120: RUNNING, EPIC_121: RUNNING}, BOTH_FORMS),
        ({EPIC_110: FINISHED}, BOTH_FORMS),
        ({".epf3/implement/133.md": "# implement #133\n\nStatus: running\n"}, BOTH_FORMS),
        ({}, BOTH_FORMS),
    ],
    ids=[
        "oneshot_bound_to_this_session",
        "oneshot_wins_over_a_running_epic_ledger",
        "oneshot_of_another_session",
        "active_without_slug",
        "active_without_session",
        "active_not_json",
        "active_is_a_json_list",
        "oneshot_ledger_not_running",
        "oneshot_ledger_missing",
        "stale_marker_and_no_epic_ledger",
        "one_running_epic_ledger",
        "one_running_among_finished",
        "two_running_epic_ledgers",
        "epic_ledger_not_running",
        "running_ticket_ledger_is_not_an_epic_ledger",
        "nothing_on_disk",
    ],
)
def test_run_command_reads_the_run_from_disk(project, journal, files, expected):
    write_files(project, files)

    assert journal.run_command(SESSION) == expected


def test_run_command_reads_the_cwd_without_claude_project_dir(checkout, monkeypatch, journal):
    write_files(checkout, {EPIC_120: RUNNING})
    monkeypatch.chdir(checkout)

    assert journal.run_command(SESSION) == "/implement epic 120"


def test_run_command_prefers_claude_project_dir_over_the_cwd(project, tmp_path, monkeypatch, journal):
    write_files(project, BOUND_RUN)
    elsewhere = tmp_path / "elsewhere"
    write_files(elsewhere, {EPIC_120: RUNNING})
    monkeypatch.chdir(elsewhere)

    assert journal.run_command(SESSION) == f"/one-shot {SLUG}"


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            BOUND_RUN,
            " -> run /one-shot two-level-orchestration again; it re-dispatches this orchestrator,"
            " which resumes from the stage ledgers",
        ),
        (
            {EPIC_120: RUNNING},
            " -> run /implement epic 120 again; it re-dispatches this orchestrator,"
            " which resumes from the stage ledgers",
        ),
        (
            {},
            " -> run /implement epic <e> or /one-shot <slug> again; it re-dispatches this orchestrator,"
            " which resumes from the stage ledgers",
        ),
    ],
    ids=["oneshot", "epic", "both_forms"],
)
def test_rerun_hint_names_the_command(project, journal, files, expected):
    write_files(project, files)

    assert journal.rerun_hint(SESSION) == expected


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            BOUND_RUN,
            "  [dead] orchestrator: ticket-orchestrator aorch133 -> run /one-shot two-level-orchestration"
            + HINT_TAIL,
        ),
        (
            {EPIC_120: RUNNING},
            "  [dead] orchestrator: ticket-orchestrator aorch133 -> run /implement epic 120" + HINT_TAIL,
        ),
        (
            {},
            "  [dead] orchestrator: ticket-orchestrator aorch133 -> run /implement epic <e> or /one-shot <slug>"
            + HINT_TAIL,
        ),
    ],
    ids=["oneshot", "epic", "both_forms"],
)
def test_status_names_the_run_command_on_this_sessions_dead_ticket_orchestrator(
    checkout, dispatch, doomed, status_lines, files, expected
):
    write_files(checkout, files)
    dispatch(
        "aorch133",
        "ticket-orchestrator",
        "Ticket: #133\nRun the chain.",
        doomed.pid,
        session=SESSION,
        described=False,
    )
    doomed.end()

    assert expected in status_lines(SESSION)


def test_status_adds_no_hint_to_a_dead_pipeline_line(checkout, dispatch, doomed, status_lines):
    write_files(checkout, BOUND_RUN)
    dispatch(
        "apipe133",
        "test-author",
        "Ledger: .epf3/implement-tests/133.md\nGo.",
        doomed.pid,
        session=SESSION,
        described=False,
    )
    doomed.end()

    lines = [line for line in status_lines(SESSION) if "apipe133" in line]

    assert len(lines) == 1 and lines[0].startswith("  [dead] pipeline: test-author apipe133"), lines
    assert "re-dispatches this orchestrator" not in lines[0] and "-> run " not in lines[0], lines[0]


def test_status_names_the_other_sessions_command_when_its_process_is_gone(
    checkout, dispatch, doomed, status_lines
):
    write_files(checkout, OTHER_RUN)
    dispatch(
        "aorch134",
        "ticket-orchestrator",
        "Ticket: #134\nRun the chain.",
        doomed.pid,
        session=OTHER_SESSION,
        described=False,
    )
    doomed.end()

    assert (
        "  orchestrator: ticket-orchestrator aorch134 -> run /one-shot other-run" + HINT_TAIL
        in status_lines(SESSION)
    )


def test_status_adds_no_hint_for_another_session_whose_process_is_alive(checkout, dispatch, me, status_lines):
    write_files(checkout, OTHER_RUN)
    dispatch(
        "aorch135",
        "ticket-orchestrator",
        "Ticket: #135\nRun the chain.",
        me[0],
        session=OTHER_SESSION,
        described=False,
    )

    assert [line for line in status_lines(SESSION) if "aorch135" in line] == [
        "  orchestrator: ticket-orchestrator aorch135"
    ]
