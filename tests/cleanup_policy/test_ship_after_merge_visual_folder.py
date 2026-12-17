"""Ship's cleanup right after the merge removes the ticket's visual folder and keeps the ship ledger.

Expected values come from spec frontend-visual-suite, Behaviour 16 ("Given a merged ticket, when
ship cleans up, then the ticket's visual folder is gone and the ship ledger stays."), its data flow
step 6 ("When the merge gate is met, ship merges and removes the visual folder."), and ticket #206
criterion 9 (FVS-03).

Seam: the one bash fence of skills/ship/SKILL.md step 13, run under bash from the main checkout of
a temporary repo, after the SHIP fence of ship's "Where ship files go." paragraph (the shell
variable the step reads for the working folder). The ticket's visual folder is
`.epf3/ship/<n>.visual/` relative to the main checkout, and step 13's placeholders are `<n>`,
`<branch>` and `<target>` (ledger #206, Bundle, round 1). The state step 12 leaves is built as
tests/cleanup_policy/test_ship_after_merge_cleanup.py builds it: `.worktrees/merge-7` added
detached at origin/main, the ticket branch merged in it with --no-ff and pushed to origin main,
the ticket branch still local with its worktree at `.worktrees/wt-ship`. The live question is
answered `free` for every path by a stand-in.
"""

import os

import pytest

TICKET = "7"
OTHER_TICKET = "70"
BRANCH = "wt-ship"
TARGET = "main"
MERGE_WORKTREE = ".worktrees/merge-7"
LIVE_QUESTION = ".claude/skills/setup-skills/hooks/sweep.py"
SHIP_FOLDER = ".epf3/ship"
VISUAL_FOLDER = SHIP_FOLDER + "/" + TICKET + ".visual"
OTHER_VISUAL_FOLDER = SHIP_FOLDER + "/" + OTHER_TICKET + ".visual"
SHIP_LEDGER = SHIP_FOLDER + "/" + TICKET + ".md"

# What an audit leaves in a visual folder: a report and tiles in a subfolder. The names are inputs
# only; no test asserts them.
VISUAL_CONTENTS = ["report.md", "tiles/tile-1.png"]

PRELUDE = (
    "set -Eeuo pipefail; W=; trap 'echo \"cleanup FAILED. written before the failure:${W:- nothing}\"' ERR\n"
    'note() { W="$W $*;"; }\n'
)
FAILED = "cleanup FAILED."

STAND_IN = """import sys

if len(sys.argv) != 3 or sys.argv[1] != "live":
    sys.stderr.write("unexpected live question: %r\\n" % (sys.argv,))
    sys.exit(2)
print("free")
"""


def shown(done):
    return f"exit {done.returncode}, stdout {done.stdout!r}, stderr {done.stderr!r}"


def ledger_content(repo):
    """The ship ledger as step 12 leaves it: its own line and the merge worktree's line."""
    return (
        "content of " + SHIP_LEDGER + "\n"
        + "Worktree: merge " + str((repo.root / MERGE_WORKTREE).resolve()) + "\n"
    )


@pytest.fixture
def git_identity(monkeypatch):
    """A committer for any git command the fence runs; the temporary HOME has no git config."""
    for name in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(name, "epf3 test")
    for name in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(name, "epf3-test@example.invalid")


@pytest.fixture
def stage(repo):
    """The state step 12 leaves for ticket 7 on branch wt-ship, with its ship ledger, and the visual
    folders named in `visual_folders`, each holding a report and a tile in a subfolder."""

    def build(visual_folders=()):
        repo.worktree(BRANCH)
        merge = repo.root / MERGE_WORKTREE
        repo.git("worktree", "add", "-q", "--detach", str(merge), "origin/" + TARGET)
        repo.git("merge", "-q", "--no-ff", "-m", "Merge " + BRANCH, BRANCH, cwd=merge)
        repo.git("push", "-q", "origin", "HEAD:refs/heads/" + TARGET, cwd=merge)
        ledger = repo.root / SHIP_LEDGER
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text(ledger_content(repo), encoding="utf-8")
        for folder in visual_folders:
            for name in VISUAL_CONTENTS:
                target = repo.root / folder / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("audit output " + name + "\n", encoding="utf-8")

    return build


@pytest.fixture
def run_cleanup(repo, ship_folder_fence, ship_after_merge_fence, run_bash, git_identity):
    """Run the SHIP fence, then the step 13 fence, from the main checkout."""

    def run():
        stand_in = repo.root / LIVE_QUESTION
        stand_in.parent.mkdir(parents=True, exist_ok=True)
        stand_in.write_text(STAND_IN, encoding="utf-8")
        ship = ship_folder_fence.replace("<n>", TICKET)
        fence = ship_after_merge_fence.replace("<n>", TICKET).replace("<branch>", BRANCH).replace("<target>", TARGET)
        return run_bash(ship + "\n" + PRELUDE + fence + "\n", repo.root)

    return run


def test_ship_cleanup_removes_the_tickets_visual_folder(repo, stage, run_cleanup):
    stage(visual_folders=[VISUAL_FOLDER])

    done = run_cleanup()

    assert os.path.lexists(repo.root / VISUAL_FOLDER) is False, shown(done)


def test_ship_cleanup_keeps_the_ship_ledger_beside_the_visual_folder(repo, stage, run_cleanup):
    stage(visual_folders=[VISUAL_FOLDER])

    done = run_cleanup()

    assert (repo.root / SHIP_LEDGER).read_text(encoding="utf-8") == ledger_content(repo), shown(done)


def test_ship_cleanup_keeps_another_tickets_visual_folder(repo, stage, run_cleanup):
    stage(visual_folders=[VISUAL_FOLDER, OTHER_VISUAL_FOLDER])

    done = run_cleanup()

    kept = [(repo.root / OTHER_VISUAL_FOLDER / name).is_file() for name in VISUAL_CONTENTS]
    assert kept == [True, True], shown(done)


def test_ship_cleanup_finishes_when_the_ticket_has_no_visual_folder(repo, stage, run_cleanup):
    stage()

    done = run_cleanup()

    assert (done.returncode, FAILED in done.stdout) == (0, False), shown(done)
