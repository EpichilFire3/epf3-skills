"""Ship's cleanup right after the merge: what it removes, what it leaves and lists, what it keeps.

Expected values come from spec epf3-root, Behaviour 20 ("Ignored files never make a worktree dirty
and never block its removal."), 21 ("removed without asking: by ship right after the merge ... No
live session's working directory may be inside it."), 26 ("At merge, ship deletes the ticket's
derived ship files (review diffs, previous and fix diffs, sensor output, the merge message) and
keeps the ticket's ledgers in every working folder."), Failure 38 ("cannot remove without force
(dirty, or locked) is left in place and listed; automatic cleanup never forces a removal."), 39
("When `git branch -d` refuses ... ship reports it, leaves the branch and finishes the rest of its
cleanup; it does not escalate to `-D` and the refusal does not abort the step."), 40, the Technical
constraint "Nothing is deleted on inference", and ticket #178 criteria 2, 5, 6 and 8.

Seam: the one bash fence of skills/ship/SKILL.md step 13, run under bash from the main checkout of
a temporary repo, with the `cleanup` prelude of manage-tickets/github.md before it (ledger, Bundle
round 1, N1). The state is what step 12 leaves: `.worktrees/merge-7` added detached at
origin/main, the ticket branch merged in it with --no-ff and pushed to origin main, the ticket
branch still local with its worktree at `.worktrees/wt-ship`. The ship files are named as N2
names them. The live question `python3 .claude/skills/setup-skills/hooks/sweep.py live "<path>"`
(N4) is answered by a stand-in at that path; its answer per path is the test's input. The listing
is the fence's last stdout line (N3).
"""

import os

import pytest

TICKET = "7"
OTHER_TICKET = "70"
BRANCH = "wt-ship"
TARGET = "main"
TICKET_WORKTREE = ".worktrees/wt-ship"
MERGE_WORKTREE = ".worktrees/merge-7"
LIVE_QUESTION = ".claude/skills/setup-skills/hooks/sweep.py"
SHIP_FOLDER = ".epf3/ship"

PRELUDE = (
    "set -Eeuo pipefail; W=; trap 'echo \"cleanup FAILED. written before the failure:${W:- nothing}\"' ERR\n"
    'note() { W="$W $*;"; }\n'
)
LEFT_HEAD = "cleanup: left in place:"
LIVE_REASON = "a live session, or the process table is unreadable"
FAILED = "cleanup FAILED."

DERIVED = ["7.diff", "7.prev.diff", "7.fix.diff", "7.sensors", "7.merge.md"]
LEDGERS = [".epf3/ship/7.md", ".epf3/diagnose/7.md", ".epf3/implement-tests/7.md"]
OTHER_TICKET_FILE = ".epf3/ship/70.diff"

# The live question's stand-in: one word per path, `free` for any other path; any other question
# is an error, so a changed call shows up as a worktree not removed.
STAND_IN = """import os
import sys

ANSWERS = ANSWERS_LITERAL

if len(sys.argv) != 3 or sys.argv[1] != "live":
    sys.stderr.write("unexpected live question: %r\\n" % (sys.argv,))
    sys.exit(2)
print(ANSWERS.get(os.path.realpath(sys.argv[2]), "free"))
"""

NOT_FREE = ["live", "unknown"]

# (change, locked) of a merged ticket worktree that cannot go without force.
NEEDS_FORCE = [
    pytest.param("tracked", False, id="tracked_change"),
    pytest.param("untracked", False, id="untracked_file"),
    pytest.param(None, True, id="locked"),
]

# (live answer for the ticket worktree, a commit on the branch after the merge)
REFUSED_BRANCH_DELETE = [
    pytest.param("live", False, id="checked_out_in_a_kept_worktree"),
    pytest.param("free", True, id="not_merged"),
]


def last_line(text):
    lines = text.splitlines()
    return lines[-1] if lines else ""


def expected_content(repo, name):
    """What `stage` writes to a file, and what the fence must leave in a kept ledger. The ticket's ship
    ledger also carries the line step 12 appends after adding the merge worktree: `Worktree: merge`
    and the absolute path of the merge worktree (bundle round 2, N1)."""
    text = "content of " + name + "\n"
    if name == SHIP_FOLDER + "/" + TICKET + ".md":
        text += "Worktree: merge " + str((repo.root / MERGE_WORKTREE).resolve()) + "\n"
    return text


def shown(done):
    return f"exit {done.returncode}, stdout {done.stdout!r}, stderr {done.stderr!r}"


@pytest.fixture
def git_identity(monkeypatch):
    """A committer for any git command the fence runs; the temporary HOME has no git config."""
    for name in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(name, "epf3 test")
    for name in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(name, "epf3-test@example.invalid")


@pytest.fixture
def stage(repo):
    """The state step 12 leaves for ticket 7 on branch wt-ship, and its files in every working folder.
    Returns the ticket worktree's path."""

    def build(change=None, locked=False, commit_after_merge=False):
        path = repo.worktree(BRANCH, change=change, locked=locked)
        merge = repo.root / MERGE_WORKTREE
        repo.git("worktree", "add", "-q", "--detach", str(merge), "origin/" + TARGET)
        repo.git("merge", "-q", "--no-ff", "-m", "Merge " + BRANCH, BRANCH, cwd=merge)
        repo.git("push", "-q", "origin", "HEAD:refs/heads/" + TARGET, cwd=merge)
        if commit_after_merge:
            (path / "later.txt").write_text("a commit main does not have\n", encoding="utf-8")
            repo.git("add", "later.txt", cwd=path)
            repo.git("commit", "-q", "-m", "after the merge", cwd=path)
        for name in [*(SHIP_FOLDER + "/" + derived for derived in DERIVED), *LEDGERS, OTHER_TICKET_FILE]:
            target = repo.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(expected_content(repo, name), encoding="utf-8")
        return path

    return build


@pytest.fixture
def run_cleanup(repo, ship_after_merge_fence, run_bash, git_identity):
    """Run the step 13 fence from the main checkout; `answers` maps a path to its live answer."""

    def run(answers=None):
        literal = {os.path.realpath(path): word for path, word in (answers or {}).items()}
        stand_in = repo.root / LIVE_QUESTION
        stand_in.parent.mkdir(parents=True, exist_ok=True)
        stand_in.write_text(STAND_IN.replace("ANSWERS_LITERAL", repr(literal)), encoding="utf-8")
        fence = ship_after_merge_fence.replace("<n>", TICKET).replace("<branch>", BRANCH).replace("<target>", TARGET)
        return run_bash(PRELUDE + fence + "\n", repo.root)

    return run


def test_ship_cleanup_removes_a_clean_merged_worktree_with_no_live_session(repo, stage, run_cleanup):
    path = stage()

    done = run_cleanup()

    assert (path.exists(), path in repo.registered()) == (False, False), shown(done)


def test_ship_cleanup_removes_a_merged_worktree_holding_only_ignored_files(repo, stage, run_cleanup):
    path = stage(change="ignored")

    done = run_cleanup()

    assert (path.exists(), path in repo.registered()) == (False, False), shown(done)


@pytest.mark.parametrize("answer", NOT_FREE, ids=NOT_FREE)
def test_ship_cleanup_leaves_a_merged_worktree_whose_live_question_is_not_free(repo, stage, run_cleanup, answer):
    path = stage()

    done = run_cleanup({path: answer})

    assert (path.exists(), path in repo.registered()) == (True, True), shown(done)


@pytest.mark.parametrize("answer", NOT_FREE, ids=NOT_FREE)
def test_ship_cleanup_lists_the_worktree_it_left_for_a_live_session(stage, run_cleanup, answer):
    path = stage()

    done = run_cleanup({path: answer})

    last = last_line(done.stdout)
    entry = " worktree " + str(path) + " (" + LIVE_REASON + ");"
    assert (last.startswith(LEFT_HEAD), entry in last) == (True, True), shown(done)


@pytest.mark.parametrize("change, locked", NEEDS_FORCE)
def test_ship_cleanup_leaves_a_worktree_that_needs_force(repo, stage, run_cleanup, change, locked):
    path = stage(change=change, locked=locked)

    done = run_cleanup()

    assert (path.exists(), path in repo.registered()) == (True, True), shown(done)


@pytest.mark.parametrize("change, locked", NEEDS_FORCE)
def test_ship_cleanup_lists_a_worktree_that_needs_force(stage, run_cleanup, change, locked):
    path = stage(change=change, locked=locked)

    done = run_cleanup()

    last = last_line(done.stdout)
    assert (last.startswith(LEFT_HEAD), " worktree " + str(path) + " (" in last) == (True, True), shown(done)


@pytest.mark.parametrize("answer, commit_after_merge", REFUSED_BRANCH_DELETE)
def test_ship_cleanup_reports_a_refused_branch_delete(stage, run_cleanup, answer, commit_after_merge):
    path = stage(commit_after_merge=commit_after_merge)

    done = run_cleanup({path: answer})

    last = last_line(done.stdout)
    assert (last.startswith(LEFT_HEAD), " branch " + BRANCH + " kept (" in last) == (True, True), shown(done)


@pytest.mark.parametrize("answer, commit_after_merge", REFUSED_BRANCH_DELETE)
def test_ship_cleanup_keeps_a_branch_git_refused_to_delete(repo, stage, run_cleanup, answer, commit_after_merge):
    path = stage(commit_after_merge=commit_after_merge)

    done = run_cleanup({path: answer})

    assert repo.has_local_branch(BRANCH) is True, shown(done)


@pytest.mark.parametrize("answer, commit_after_merge", REFUSED_BRANCH_DELETE)
def test_ship_cleanup_finishes_after_a_refused_branch_delete(repo, stage, run_cleanup, answer, commit_after_merge):
    path = stage(commit_after_merge=commit_after_merge)

    done = run_cleanup({path: answer})

    finished = (done.returncode, FAILED in done.stdout, (repo.root / SHIP_FOLDER / "7.diff").exists())
    assert finished == (0, False, False), shown(done)


@pytest.mark.parametrize("name", DERIVED, ids=DERIVED)
def test_ship_cleanup_deletes_the_tickets_derived_ship_file(repo, stage, run_cleanup, name):
    stage()

    done = run_cleanup()

    assert (repo.root / SHIP_FOLDER / name).exists() is False, shown(done)


@pytest.mark.parametrize("ledger", LEDGERS, ids=LEDGERS)
def test_ship_cleanup_keeps_the_tickets_ledger(repo, stage, run_cleanup, ledger):
    stage()

    done = run_cleanup()

    assert (repo.root / ledger).read_text(encoding="utf-8") == expected_content(repo, ledger), shown(done)


def test_ship_cleanup_keeps_another_tickets_ship_file(repo, stage, run_cleanup):
    stage()

    done = run_cleanup()

    assert (repo.root / OTHER_TICKET_FILE).read_text(encoding="utf-8") == "content of .epf3/ship/70.diff\n", shown(done)
