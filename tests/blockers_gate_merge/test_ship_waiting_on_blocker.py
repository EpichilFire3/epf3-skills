"""Ship keeps its merge-order gate and reports it as the stop `waiting on #<b>`.

Expected values come from ticket #173, What to build "Ship" ("keeps its merge-order gate
(`skills/ship/SKILL.md`, the open-blocker line) and reports it as a stop `waiting on #<b>`, not a
failure") and acceptance criterion 6 ("Ship still never merges a ticket ahead of an open,
not-`done` blocker, and says `waiting on #<b>`."). Seams: skills/ship/SKILL.md, sections "Input
gate, per ticket" and "Report".
"""

WAITING_ON = r"waiting on #<b>"
OPEN_BLOCKER = r"\bopen\b[^.;]*\bblockers?\b|\bblockers?\b[^.;]*\b(?:open|not `?done)\b"


def test_ship_input_gate_stops_waiting_on_an_open_blocker(ship_gate_units, unit_matches):
    assert unit_matches(ship_gate_units, OPEN_BLOCKER, WAITING_ON), (
        "ship's input gate has no open-blocker line that stops `waiting on #<b>`"
    )


def test_ship_report_names_waiting_on_a_blocker(ship_report_units, unit_matches):
    assert unit_matches(ship_report_units, WAITING_ON), (
        "ship's Report does not name the `waiting on #<b>` stop"
    )
