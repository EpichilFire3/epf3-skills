"""Reading ship's instructions for the runs before a merge: reuse by tree, radius, wide and full runs.

Spec rerun-radius, Behaviour 18, 19 and 21, with 20 and 22 named by them, and 57 (epic fold-in). Every
seam is Markdown read as instructions by an agent:

- skills/ship/SKILL.md, section "Process": numbered step 5 (bold title "Verify, fresh.") with its numbered
  sub-items "A recorded green stands for its tree.", "Otherwise the radius run of the ticket's diff
  against the target, then the wide run when due." and "The full run, in a main-only repo only.", and the
  paragraphs after them up to step 6; step 8 ("Re-check, re-review, and the waves after the first.") and
  its bullet "Re-check."; steps 9 ("The breaker."), 11 ("Hand over.") and 12 ("Merge on the gate, or
  stop."). Sections "Ledger" and "Report".
- skills/ship/checks.md, subsections "Before the merge" (under "CI readiness") and "Sync with the
  target" (under "Git state").
- skills/ship/moved-target.md, the whole file.

The section and unit readers are tests/parallel_full_run/conftest.py's, loaded by path. A list item is
found by the opening words of its bold title, so a long title that wraps still matches, and runs to the
next list item at the same or a shallower indent; a numbered sub-item therefore holds the lines under it,
and the last sub-item of a step also holds the step's paragraphs after it. A unit is one prose
paragraph, one heading, one list item, one table row or one fenced block, whitespace collapsed, then
made plain: backticks and bold markers removed.
"""

import importlib.util
import re
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("ship_reuse_by_tree_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

unit_matches = reader.unit_matches

REPO = reader.REPO
SHIP_SKILL = reader.SHIP_SKILL
SHIP_CHECKS = REPO / "skills" / "ship" / "checks.md"
MOVED_TARGET = REPO / "skills" / "ship" / "moved-target.md"

VERIFY = "Verify, fresh"
RECORDED_GREEN = "A recorded green stands for its tree"
OTHERWISE = "Otherwise the radius run"
FULL_RUN_ITEM = "The full run, in a main-only repo"
WAVES = "Re-check, re-review"
RECHECK = "Re-check."
BREAKER = "The breaker"
HAND_OVER = "Hand over"
MERGE = "Merge on the gate"
BEFORE_THE_MERGE = "Before the merge"
SYNC = "Sync with the target"

NUMBERED = r"\d+\."
BULLET = r"[-*+]"

_LIST_MARK = re.compile(r"^(\s*)(\d+\.|[-*+])\s")


def item_raw(raw, prefix, marker=NUMBERED):
    """The raw lines of the list item whose bold title opens with `prefix`, up to the next list item at
    the same or a shallower indent; "" when no item has that title."""
    lines = raw.splitlines()
    fenced = reader._fence_flags(lines)
    opener = re.compile(r"^(\s*)" + marker + r"\s+\*\*\s*" + re.escape(prefix), re.IGNORECASE)
    start = None
    indent = 0
    for index, line in enumerate(lines):
        match = opener.match(line)
        if match and not fenced[index]:
            start = index
            indent = len(match.group(1))
            break
    if start is None:
        return ""
    collected = [lines[start]]
    for index in range(start + 1, len(lines)):
        mark = _LIST_MARK.match(lines[index])
        if mark and not fenced[index] and len(mark.group(1)) <= indent:
            break
        collected.append(lines[index])
    return "\n".join(collected)


def plain(unit):
    """`unit` with backticks and bold markers removed and whitespace collapsed."""
    return " ".join(unit.replace("`", "").replace("**", "").split())


def plain_units(raw):
    return [plain(unit) for unit in reader.units(raw)]


def plain_sentences(found_units):
    return [sentence for unit in found_units for sentence in reader.sentences(unit)]


@pytest.fixture
def ship_text():
    return SHIP_SKILL.read_text(encoding="utf-8")


@pytest.fixture
def ship_process_raw(ship_text):
    return reader.read_section(ship_text, "process")


@pytest.fixture
def verify_raw(ship_process_raw):
    """The raw lines of Process step 5 "Verify, fresh.", up to step 6."""
    return item_raw(ship_process_raw, VERIFY)


@pytest.fixture
def verify_units(verify_raw):
    """The plain units of step 5, its sub-items and the paragraphs after them."""
    return plain_units(verify_raw)


@pytest.fixture
def recorded_green_units(verify_raw):
    """The plain units of step 5's sub-item "A recorded green stands for its tree."."""
    return plain_units(item_raw(verify_raw, RECORDED_GREEN))


@pytest.fixture
def otherwise_units(verify_raw):
    """The plain units of step 5's sub-item "Otherwise the radius run of the ticket's diff ..."."""
    return plain_units(item_raw(verify_raw, OTHERWISE))


@pytest.fixture
def full_run_item_units(verify_raw):
    """The plain units of step 5's sub-item "The full run, in a main-only repo only." and what follows it
    in step 5."""
    return plain_units(item_raw(verify_raw, FULL_RUN_ITEM))


@pytest.fixture
def waves_raw(ship_process_raw):
    """The raw lines of Process step 8 "Re-check, re-review, and the waves after the first."."""
    return item_raw(ship_process_raw, WAVES)


@pytest.fixture
def waves_units(waves_raw):
    return plain_units(waves_raw)


@pytest.fixture
def recheck_units(waves_raw):
    """The plain units of step 8's bullet "Re-check."."""
    return plain_units(item_raw(waves_raw, RECHECK, marker=BULLET))


@pytest.fixture
def checks_text():
    return SHIP_CHECKS.read_text(encoding="utf-8")


@pytest.fixture
def before_the_merge_units(checks_text):
    """The plain units of checks.md's subsection "Before the merge"."""
    return plain_units(reader.read_section(checks_text, BEFORE_THE_MERGE))


@pytest.fixture
def merge_step_units(ship_process_raw):
    """The plain units of Process steps 11 "Hand over." and 12 "Merge on the gate, or stop."."""
    return plain_units(item_raw(ship_process_raw, HAND_OVER)) + plain_units(item_raw(ship_process_raw, MERGE))


@pytest.fixture
def merge_path_units(ship_process_raw, verify_units, merge_step_units, before_the_merge_units):
    """The plain units of everything ship reads before its merge: step 5, step 9 "The breaker.", steps 11
    and 12, and checks.md's "Before the merge"."""
    breaker = plain_units(item_raw(ship_process_raw, BREAKER))
    return verify_units + breaker + merge_step_units + before_the_merge_units


@pytest.fixture
def sync_units(checks_text):
    """The plain units of checks.md's "Sync with the target" and of the whole of moved-target.md."""
    sync = plain_units(reader.read_section(checks_text, SYNC))
    moved = plain_units(MOVED_TARGET.read_text(encoding="utf-8"))
    return sync + moved


@pytest.fixture
def run_choice_sentences(
    verify_units, full_run_item_units, waves_units, merge_step_units, before_the_merge_units, sync_units
):
    """The sentences of every place ship chooses which suite to run, one list per unit: step 5 without
    its main-only sub-item "The full run, in a main-only repo only." (and the paragraphs after it), step
    8, steps 11 and 12, checks.md's "Before the merge" and the sync. Kept per unit so a unit naming the
    main-only repo can be set aside whole."""
    verify = [unit for unit in verify_units if unit not in full_run_item_units]
    found = verify + waves_units + merge_step_units + before_the_merge_units + sync_units
    return [(unit, reader.sentences(unit)) for unit in found]


@pytest.fixture
def ship_units(ship_text):
    """The plain units of the whole of ship's SKILL.md."""
    return plain_units(ship_text)


@pytest.fixture
def ship_ledger_units(ship_text):
    """The plain units of ship's Ledger section."""
    return plain_units(reader.read_section(ship_text, "ledger"))


@pytest.fixture
def ship_process_units(ship_process_raw):
    return plain_units(ship_process_raw)


@pytest.fixture
def sync_sentences(sync_units):
    return plain_sentences(sync_units)


@pytest.fixture
def report_block_lines(ship_text):
    """The lines inside the fenced blocks of ship's Report section, fence markers left out."""
    lines = reader.read_section(ship_text, "report").splitlines()
    return [
        line
        for line, fenced in zip(lines, reader._fence_flags(lines))
        if fenced and not line.lstrip().startswith(("```", "~~~"))
    ]
