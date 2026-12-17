"""Ship's report carries the Visual line on every run.

Expected value comes from spec frontend-visual-suite, Behaviour 15 ("Given any ship run, when ship
reports, then the report carries `Visual  audit <k> findings, <e> exceptions | review <k> advisory |
not run: <reason>`.") and ticket #206 criterion 8. The line is quoted, so everything after the label
is asserted as that literal. The Report block pads every label to one column, so the gap after
`Visual` is at least the quoted two spaces, not a fixed width. Seam: skills/ship/SKILL.md, section
"Report".
"""

import re

VISUAL_LINE_REST = "audit <k> findings, <e> exceptions | review <k> advisory | not run: <reason>"
VISUAL_LINE = re.compile(r"(?<![\w-])Visual {2,}" + re.escape(VISUAL_LINE_REST))


def test_ship_report_carries_the_visual_line(ship_report_raw):
    assert VISUAL_LINE.search(ship_report_raw), (
        f"ship's Report section does not carry 'Visual  {VISUAL_LINE_REST}'"
    )
