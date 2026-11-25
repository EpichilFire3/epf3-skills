"""The migration refuses while anything is in flight in the repo, and moves nothing.

Expected values come from spec epf3-root, Failure 37 ("The migration refuses to start while another
live session's working directory is inside this repo, while a one-shot run's ledger reads running,
while an epic run's ledger reads running, or while the dispatch journal holds an unfinished
dispatch. It names the blocking session, run or dispatch and stops, moving nothing. The session
running sync does not count as blocking. ... a run ledger or dispatch left behind by a crash blocks
it until the user clears it with `/recover drop`, which the refusal names"), the module docstring
(exit status 1 refused; running runs are looked for in the old folders and the new), the
vocabulary (an unfinished dispatch has no stop line and no handled line after its latest start
line; a live session is a Claude process found in /proc), the run ledger header grammar (line 3
`Status: <status>`; an epic run ledger is `epic-<e>.md` in the implement working folder, a one-shot
run ledger `<slug>.md` in the oneshot working folder), and ticket ER-04 criterion 6.

Seam: `python3 skills/sync-skills/migrate.py <repo>` on a temporary repo laid out the old way. An
unfinished dispatch is journalled by journal.py's own hook mode (SubagentStart, then the Agent
call's PostToolUse, no stop). A live session is a process named claude working in the repo (ledger,
Rulings). "Moves nothing": every entry of the work tree before the run is still at its path, as it
was.
"""

import re

import pytest

ONESHOT_LEDGER = "# one-shot run-alpha\n\nStatus: running\n"
EPIC_LEDGER = "# implement epic 7\n\nStatus: running\n"
SESSION = "sess-180-blocker"
AGENT = "agent-blocker-1"

OLD_ONESHOT = "." + "oneshot"
OLD_IMPLEMENT = "." + "implement"

# id -> (file to write or None for the journal, its text, the pattern naming the blocker)
BLOCKERS = {
    "oneshot_old": (f"{OLD_ONESHOT}/run-alpha.md", ONESHOT_LEDGER, r"run-alpha"),
    "oneshot_new": (".epf3/oneshot/run-alpha.md", ONESHOT_LEDGER, r"run-alpha"),
    "epic_old": (f"{OLD_IMPLEMENT}/epic-7.md", EPIC_LEDGER, r"epic-7"),
    "epic_new": (".epf3/implement/epic-7.md", EPIC_LEDGER, r"epic-7"),
    "dispatch": (None, "", rf"{AGENT}|{SESSION}"),
}
BLOCKER_IDS = sorted(BLOCKERS)

REFUSED = 1
MIGRATED = 0


def _moved_or_changed(before, after):
    """The entries of the tree `before` that are no longer at their path as they were."""
    return {rel: entry[0] for rel, entry in before.items() if after.get(rel) != entry}


def _journal_unfinished_dispatch(repo, journal_hook):
    journal_hook(repo, SESSION, "SubagentStart", agent_id=AGENT, agent_type="implementer")
    journal_hook(
        repo,
        SESSION,
        "PostToolUse",
        tool_name="Agent",
        tool_input={"prompt": "Implement the ticket.", "subagent_type": "implementer", "description": "implementer"},
        tool_response={"agentId": AGENT},
    )


@pytest.fixture(params=BLOCKER_IDS, ids=BLOCKER_IDS)
def blocked(request, old_repo, journal_hook, harness):
    """The old repo with an old folder to move and one blocker; (repo, blocker pattern, state)."""
    path, text, pattern = BLOCKERS[request.param]
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")
    if path is None:
        _journal_unfinished_dispatch(old_repo, journal_hook)
    else:
        old_repo.write(path, text)
    return old_repo, pattern, harness.tree(old_repo.root)


def test_migration_refuses_while_a_run_is_in_flight(blocked, run_migration, harness):
    repo, _, _ = blocked

    done = run_migration(repo)

    assert done.returncode == REFUSED, harness.described(done)


def test_refused_migration_moves_nothing(blocked, run_migration, harness):
    repo, _, before = blocked

    done = run_migration(repo)

    assert _moved_or_changed(before, harness.tree(repo.root)) == {}, harness.described(done)


def test_refusal_names_the_blocking_run(blocked, run_migration, harness):
    repo, pattern, _ = blocked

    done = run_migration(repo)

    assert re.search(pattern, harness.output(done)), harness.described(done)


def test_refusal_names_recover_drop(blocked, run_migration, harness):
    repo, _, _ = blocked

    done = run_migration(repo)

    assert "/recover drop" in harness.output(done), harness.described(done)


def test_epic_ledger_reading_done_does_not_block(old_repo, run_migration, harness):
    old_repo.write(".epf3/implement/epic-7.md", "# implement epic 7\n\nStatus: done\n")
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")

    done = run_migration(old_repo)

    assert done.returncode == MIGRATED, harness.described(done)


@pytest.fixture
def with_live_session(old_repo, live_session, harness):
    """The old repo with an old folder to move and another live session working in it."""
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")
    before = harness.tree(old_repo.root)
    session = live_session(old_repo.root)
    return old_repo, session, before


def test_migration_refuses_while_another_live_session_works_in_the_repo(with_live_session, run_migration, harness):
    repo, _, _ = with_live_session

    done = run_migration(repo)

    assert done.returncode == REFUSED, harness.described(done)


def test_refusal_for_a_live_session_moves_nothing(with_live_session, run_migration, harness):
    repo, _, before = with_live_session

    done = run_migration(repo)

    assert _moved_or_changed(before, harness.tree(repo.root)) == {}, harness.described(done)


def test_refusal_names_the_live_session(with_live_session, run_migration, harness):
    repo, session, _ = with_live_session

    done = run_migration(repo)

    assert re.search(harness.word(str(session.pid)), harness.output(done)), harness.described(done)


def test_migration_run_by_a_session_inside_the_repo_does_not_count_it(
    old_repo, run_migration_from_a_session, harness
):
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")

    done = run_migration_from_a_session(old_repo)

    assert done.returncode == MIGRATED, harness.described(done)
