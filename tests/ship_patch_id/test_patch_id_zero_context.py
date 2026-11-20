"""Ship's patch-id compare, computed from a diff with zero lines of context.

Expected values come from spec two-level-orchestration, Behaviour 26 and item 35, and ticket
TLO-01 criteria 1 to 3. Ship computes the reviewed patch-id, and the patch-id it compares against it
when the target moved, from a diff with zero lines of context, in both places it computes one. An
edit on the target next to a ticket hunk then compares `Identical`, because only the ticket's own
added and removed lines are hashed. A recorded patch-id taken with context reads `Different` once.

The seam is the two fenced bash lines the ship text carries (ledger, Bundle): skills/ship/SKILL.md
step 6, the line beginning `echo "Reviewed patch-id:`, and skills/ship/moved-target.md, the line
beginning `git diff` and ending in `# against Reviewed patch-id`. Each is read from the text at run
time, `<target>` is replaced by `main`, and the line runs with bash inside a scratch repository
whose `refs/remotes/origin/main` stands in for `origin/<target>`.

A sync is a no-fast-forward merge of origin/main into the ticket branch whose result file the test
writes, so a clean merge and a conflict resolution take the same path. "Identical" is two equal
patch-id lists; "Different" is two unequal ones.
"""

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

# site id -> (file, the line's start, the line's end), as the bundle names them.
SITES = {
    "skill_md_step_6": (REPO / "skills" / "ship" / "SKILL.md", 'echo "Reviewed patch-id:', ""),
    "moved_target_md": (REPO / "skills" / "ship" / "moved-target.md", "git diff", "# against Reviewed patch-id"),
}
SITE_IDS = ["skill_md_step_6", "moved_target_md"]

TARGET = "main"
TICKET = "ticket"
FILE = "notes.txt"
LINE_COUNT = 20

# What a ship ledger recorded before this ticket: the same pipeline without a context flag
# (ledger, Bundle; Ruling on the legacy value).
LEGACY_PIPELINE = "git diff origin/main...HEAD | git patch-id --stable | cut -d' ' -f1"

PATCH_ID = re.compile(r"\b[0-9a-f]{40}\b")

GIT = (
    "git",
    "-c",
    "user.name=epf3 test",
    "-c",
    "user.email=epf3-test@example.invalid",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "init.defaultBranch=main",
)


def _read_fenced_lines(path):
    """Every line inside a fenced code block of a markdown file, stripped."""
    inside = False
    lines = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            inside = not inside
            continue
        if inside:
            lines.append(stripped)
    return lines


def _build_content(edits):
    """The file: lines "line 01" to "line 20", each replaced by edits[n] when given.

    None deletes the line; a value holding a newline inserts lines in its place.
    """
    lines = []
    for number in range(1, LINE_COUNT + 1):
        value = edits.get(number, f"line {number:02d}")
        if value is not None:
            lines.append(value)
    return "\n".join(lines) + "\n"


class Scratch:
    """A throwaway repository: main holds the base file, origin/main points at main, ticket is out."""

    def __init__(self, root):
        self.root = root
        root.mkdir()
        self._git("init", "-q", "-b", TARGET)
        (self.root / FILE).write_text(_build_content({}), encoding="utf-8")
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "base")
        head = self._git("rev-parse", TARGET).stdout.strip()
        self._git("update-ref", f"refs/remotes/origin/{TARGET}", head)
        self._git("checkout", "-q", "-b", TICKET)

    def _git(self, *args, check=True):
        return subprocess.run(
            [*GIT, "-C", str(self.root), *args], check=check, capture_output=True, text=True
        )

    def commit_ticket(self, edits):
        """The ticket's work, committed on the ticket branch (the reviewed head)."""
        (self.root / FILE).write_text(_build_content(edits), encoding="utf-8")
        self._git("commit", "-q", "-am", "ticket work")

    def move_target(self, edits):
        """A commit on the target that leaves the file as the base with `edits`; origin/main follows."""
        self._git("checkout", "-q", TARGET)
        (self.root / FILE).write_text(_build_content(edits), encoding="utf-8")
        self._git("commit", "-q", "-am", "target moved")
        head = self._git("rev-parse", TARGET).stdout.strip()
        self._git("update-ref", f"refs/remotes/origin/{TARGET}", head)
        self._git("checkout", "-q", TICKET)

    def sync(self, result_edits):
        """Merge origin/main into the ticket branch, leaving the file as the base with `result_edits`."""
        self._git("merge", "-q", "--no-commit", "--no-ff", f"origin/{TARGET}", check=False)
        (self.root / FILE).write_text(_build_content(result_edits), encoding="utf-8")
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "sync with target")

    def run(self, line):
        """Run one shell line in the repository; the patch-ids it printed, in order."""
        result = subprocess.run(
            ["bash", "-c", line.replace("<target>", TARGET)],
            cwd=str(self.root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        return PATCH_ID.findall(result.stdout)


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(name, raising=False)
    return Scratch(tmp_path / "scratch")


TICKET_LINE_10 = {10: "ticket line 10"}

# Criterion 1: (ticket edits, target edits). The sync keeps both, so the result is their union.
# Distances count from the ticket's hunk at line 10; "within three lines" is 1 to 3, and 4 lies just
# outside a 3-line context window.
BESIDE_A_HUNK = [
    pytest.param(TICKET_LINE_10, {9: "target line 09"}, id="above_1"),
    pytest.param(TICKET_LINE_10, {8: "target line 08"}, id="above_2"),
    pytest.param(TICKET_LINE_10, {7: "target line 07"}, id="above_3"),
    pytest.param(TICKET_LINE_10, {11: "target line 11"}, id="below_1"),
    pytest.param(TICKET_LINE_10, {12: "target line 12"}, id="below_2"),
    pytest.param(TICKET_LINE_10, {13: "target line 13"}, id="below_3"),
    pytest.param(TICKET_LINE_10, {6: "target line 06"}, id="above_4"),
    pytest.param(TICKET_LINE_10, {14: "target line 14"}, id="below_4"),
    pytest.param(
        {5: "ticket line 05", 15: "ticket line 15"},
        {17: "target line 17"},
        id="two_hunks_beside_second",
    ),
    pytest.param(
        {10: "line 10\nticket added line", 12: None},
        {8: "target line 08", 14: "target line 14"},
        id="added_and_removed_lines",
    ),
]

# Criterion 2: (ticket edits, target edits, the conflict resolution's result).
TICKET_LINE_RESOLUTIONS = [
    pytest.param(
        TICKET_LINE_10,
        {10: "target line 10"},
        {10: "resolved line 10"},
        id="rewrites_ticket_line",
    ),
    pytest.param(
        {5: "ticket line 05", 10: "ticket line 10"},
        {10: "target line 10"},
        {5: "ticket line 05", 10: "target line 10"},
        id="drops_one_ticket_hunk",
    ),
    pytest.param(
        TICKET_LINE_10,
        {9: "target line 09"},
        {9: "target line 09", 10: "ticket line 10 merged"},
        id="rewrites_ticket_line_beside_target_edit",
    ),
]


@pytest.mark.parametrize("site", SITE_IDS)
def test_ship_text_has_one_patch_id_line_per_site(site):
    path, start, end = SITES[site]

    lines = [line for line in _read_fenced_lines(path) if line.startswith(start) and line.endswith(end)]

    assert len(lines) == 1


@pytest.mark.parametrize("site", SITE_IDS)
def test_patch_id_line_prints_one_patch_id(scratch, site):
    path, start, end = SITES[site]
    pipeline = [line for line in _read_fenced_lines(path) if line.startswith(start) and line.endswith(end)][0]
    scratch.commit_ticket(TICKET_LINE_10)

    patch_ids = scratch.run(pipeline)

    assert len(patch_ids) == 1


def test_both_sites_print_the_same_patch_id_for_one_head(scratch):
    reviewed_path, reviewed_start, reviewed_end = SITES["skill_md_step_6"]
    compared_path, compared_start, compared_end = SITES["moved_target_md"]
    reviewed_pipeline = [
        line
        for line in _read_fenced_lines(reviewed_path)
        if line.startswith(reviewed_start) and line.endswith(reviewed_end)
    ][0]
    compared_pipeline = [
        line
        for line in _read_fenced_lines(compared_path)
        if line.startswith(compared_start) and line.endswith(compared_end)
    ][0]
    scratch.commit_ticket(TICKET_LINE_10)
    reviewed = scratch.run(reviewed_pipeline)

    compared = scratch.run(compared_pipeline)

    assert compared == reviewed


@pytest.mark.parametrize("site", SITE_IDS)
@pytest.mark.parametrize(("ticket_edits", "target_edits"), BESIDE_A_HUNK)
def test_target_edit_beside_a_ticket_hunk_compares_identical(scratch, site, ticket_edits, target_edits):
    path, start, end = SITES[site]
    pipeline = [line for line in _read_fenced_lines(path) if line.startswith(start) and line.endswith(end)][0]
    scratch.commit_ticket(ticket_edits)
    before = scratch.run(pipeline)
    scratch.move_target(target_edits)
    scratch.sync({**ticket_edits, **target_edits})

    after = scratch.run(pipeline)

    assert after == before


@pytest.mark.parametrize(("ticket_edits", "target_edits"), BESIDE_A_HUNK)
def test_reviewed_patch_id_matches_moved_target_patch_id_after_sync_beside_a_hunk(
    scratch, ticket_edits, target_edits
):
    reviewed_path, reviewed_start, reviewed_end = SITES["skill_md_step_6"]
    compared_path, compared_start, compared_end = SITES["moved_target_md"]
    reviewed_pipeline = [
        line
        for line in _read_fenced_lines(reviewed_path)
        if line.startswith(reviewed_start) and line.endswith(reviewed_end)
    ][0]
    compared_pipeline = [
        line
        for line in _read_fenced_lines(compared_path)
        if line.startswith(compared_start) and line.endswith(compared_end)
    ][0]
    scratch.commit_ticket(ticket_edits)
    reviewed = scratch.run(reviewed_pipeline)
    scratch.move_target(target_edits)
    scratch.sync({**ticket_edits, **target_edits})

    compared = scratch.run(compared_pipeline)

    assert compared == reviewed


@pytest.mark.parametrize("site", SITE_IDS)
@pytest.mark.parametrize(("ticket_edits", "target_edits", "resolved_edits"), TICKET_LINE_RESOLUTIONS)
def test_conflict_resolution_changing_a_ticket_line_compares_different(
    scratch, site, ticket_edits, target_edits, resolved_edits
):
    path, start, end = SITES[site]
    pipeline = [line for line in _read_fenced_lines(path) if line.startswith(start) and line.endswith(end)][0]
    scratch.commit_ticket(ticket_edits)
    before = scratch.run(pipeline)
    scratch.move_target(target_edits)
    scratch.sync(resolved_edits)

    after = scratch.run(pipeline)

    assert after != before


def test_legacy_patch_id_with_context_compares_different(scratch):
    path, start, end = SITES["moved_target_md"]
    pipeline = [line for line in _read_fenced_lines(path) if line.startswith(start) and line.endswith(end)][0]
    scratch.commit_ticket(TICKET_LINE_10)
    recorded_with_context = scratch.run(LEGACY_PIPELINE)
    # Line 1 lies outside the 3-line context window of the hunk at line 10, so a diff with context
    # is unchanged by this move; only the context flag can make the compare read Different.
    scratch.move_target({1: "target line 01"})
    scratch.sync({**TICKET_LINE_10, 1: "target line 01"})

    compared = scratch.run(pipeline)

    assert compared != recorded_with_context


def test_compare_after_recording_zero_context_patch_id_reads_identical(scratch):
    reviewed_path, reviewed_start, reviewed_end = SITES["skill_md_step_6"]
    compared_path, compared_start, compared_end = SITES["moved_target_md"]
    reviewed_pipeline = [
        line
        for line in _read_fenced_lines(reviewed_path)
        if line.startswith(reviewed_start) and line.endswith(reviewed_end)
    ][0]
    compared_pipeline = [
        line
        for line in _read_fenced_lines(compared_path)
        if line.startswith(compared_start) and line.endswith(compared_end)
    ][0]
    scratch.commit_ticket(TICKET_LINE_10)
    scratch.move_target({1: "target line 01"})
    scratch.sync({**TICKET_LINE_10, 1: "target line 01"})
    recorded_after_re_review = scratch.run(reviewed_pipeline)
    scratch.move_target({1: "target line 01", 8: "target line 08"})
    scratch.sync({**TICKET_LINE_10, 1: "target line 01", 8: "target line 08"})

    compared = scratch.run(compared_pipeline)

    assert compared == recorded_after_re_review
