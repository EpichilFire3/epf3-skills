"""Ship's report carries the Visual line on every run.

Expected value comes from spec frontend-visual-suite, Behaviour 15 ("Given any ship run, when ship
reports, then the report carries `Visual  audit <k> findings, <e> exceptions | review <k> advisory |
not run: <reason>`.") and ticket #206 criterion 8. The line is quoted, so it is asserted as that
literal, its two spaces after `Visual` included. Seam: skills/ship/SKILL.md, section "Report".
"""

VISUAL_LINE = "Visual  audit <k> findings, <e> exceptions | review <k> advisory | not run: <reason>"


def test_ship_report_carries_the_visual_line(ship_report_raw):
    assert VISUAL_LINE in ship_report_raw, (
        f"ship's Report section does not carry {VISUAL_LINE!r}"
    )
