"""Minidiff's File the ticket step: an open issue that already covers the change is claimed.

Expected values come from ticket #175, What to build "minidiff" ("step 5 (`skills/minidiff/SKILL.md`,
File the ticket) claims an open issue that already covers the change instead of filing one.") and
acceptance criterion 4. Seam: skills/minidiff/SKILL.md, section "Process", its numbered step 5,
whose bold lead-in has the form "5. **...**". Ruling 3 in the ledger.
"""

import re

STEP_5 = re.compile(r"^5\.\s+\*\*")


def test_minidiff_file_step_claims_an_open_issue_covering_the_change(minidiff_process_units, unit_matches):
    steps = [unit for unit in minidiff_process_units if STEP_5.match(unit)]
    assert len(steps) == 1, "minidiff's Process has no single step 5"
    assert unit_matches(steps, r"\bclaim\w*", r"\bopen (?:issues?|tickets?)\b", r"\bcover\w*"), (
        "minidiff's step 5 does not claim an open issue that already covers the change"
    )
