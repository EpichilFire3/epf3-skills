"""Open tickets naming an old spec path are listed, asked about once, and rewritten on a yes.

Expected values come from spec epf3-root, Behaviour 34 (the migration lists the open tickets whose
`Spec:` or `Supersedes:` line names an old working path, asks the user once, and on confirmation
rewrites those lines to the new path; closed tickets are not edited; the spec path in an open
ticket's `Covers` section gets the same rewrite; it asks before it moves anything; on a decline it
moves nothing, changes nothing, and says it can be run again), Data flow step 2a, the module
docstring (`--confirm`: the user said yes to the ticket edits an earlier run listed; exit status 4
waiting for the user's yes, nothing changed), Behaviour 1 (the spec folder's new path is
`.epf3/spec/`), and ticket ER-04 criterion 8.

Seam: `python3 skills/sync-skills/migrate.py <repo>` without and with `--confirm`, on a temporary repo
laid out the old way, with the fake gh holding an open and a closed ticket that name the old spec
folder. A decline is the run without `--confirm` (ledger, Rulings).
"""

import re

import pytest

SPEC_DIR = "." + "spec"
OPEN_TICKET = 7341
CLOSED_TICKET = 7342

OLD_BODY = (
    "<!-- epf3:ticket spec=widget key=WG-01 -->\n"
    "\n"
    f"Spec: {SPEC_DIR}/widget.md\n"
    f"Supersedes: {SPEC_DIR}/old-widget.md\n"
    "\n"
    "## What to build\n"
    "\n"
    "A widget.\n"
    "\n"
    "## Covers\n"
    "\n"
    f"Behaviour 1, 2. Spec `{SPEC_DIR}/widget.md`.\n"
)

NEW_BODY = (
    "<!-- epf3:ticket spec=widget key=WG-01 -->\n"
    "\n"
    "Spec: .epf3/spec/widget.md\n"
    "Supersedes: .epf3/spec/old-widget.md\n"
    "\n"
    "## What to build\n"
    "\n"
    "A widget.\n"
    "\n"
    "## Covers\n"
    "\n"
    "Behaviour 1, 2. Spec `.epf3/spec/widget.md`.\n"
)

WAITING = 4
MIGRATED = 0
RUN_AGAIN = r"\bagain\b|\bre-?run\b"


@pytest.fixture
def with_tickets(old_repo, tracker, harness):
    old_repo.write(f"{harness.OLD['recon']}/index.md", "# recon index\n")
    tracker.add(OPEN_TICKET, "Build the widget", OLD_BODY)
    tracker.add(CLOSED_TICKET, "Build the old widget", OLD_BODY, state="CLOSED")
    return old_repo


def test_migration_waits_for_a_yes_when_open_tickets_name_old_paths(with_tickets, run_migration, harness):
    done = run_migration(with_tickets)

    assert done.returncode == WAITING, harness.described(done)


def test_migration_waiting_for_a_yes_changes_nothing(with_tickets, run_migration, harness):
    before = with_tickets.state()

    done = run_migration(with_tickets)

    assert with_tickets.state() == before, harness.described(done)


def test_migration_waiting_for_a_yes_leaves_tickets_unchanged(with_tickets, run_migration, tracker, harness):
    before = tracker.issues()

    done = run_migration(with_tickets)

    assert tracker.issues() == before, harness.described(done)


def test_migration_lists_the_open_ticket_naming_an_old_path(with_tickets, run_migration, harness):
    done = run_migration(with_tickets)

    assert re.search(harness.word(str(OPEN_TICKET)), harness.output(done)), harness.described(done)


def test_declined_migration_says_to_run_again(with_tickets, run_migration, harness):
    done = run_migration(with_tickets)

    assert re.search(RUN_AGAIN, harness.output(done), re.IGNORECASE), harness.described(done)


def test_confirmed_migration_rewrites_the_open_tickets_spec_paths(with_tickets, run_migration, tracker, harness):
    done = run_migration(with_tickets, "--confirm")

    assert tracker.body(OPEN_TICKET).splitlines() == NEW_BODY.splitlines(), harness.described(done)


def test_confirmed_migration_leaves_the_closed_ticket_unchanged(with_tickets, run_migration, tracker, harness):
    done = run_migration(with_tickets, "--confirm")

    assert tracker.body(CLOSED_TICKET) == OLD_BODY, harness.described(done)


def test_confirmed_migration_exits_zero(with_tickets, run_migration, harness):
    done = run_migration(with_tickets, "--confirm")

    assert done.returncode == MIGRATED, harness.described(done)
