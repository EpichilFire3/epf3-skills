"""An escalation starts from the assumption the failed fixes shared.

Expected values come from spec upstream-adoption, Behaviour 12 ("An escalation from `implement` or
`run-tests` names the assumption the failed fixes shared and tests that assumption first.") and ticket
UA-02 criterion 5.

Seams: skills/implement/escalation.md and skills/run-tests/escalation.md.
"""

import pytest

ESCALATIONS = [
    pytest.param("skills/implement/escalation.md", id="implement"),
    pytest.param("skills/run-tests/escalation.md", id="run-tests"),
]


@pytest.mark.parametrize("escalation", ESCALATIONS)
def test_escalation_names_the_assumption_the_failed_fixes_shared(file_units, matching, escalation):
    shared = r"\bshar(e|es|ed)\b|\bin common\b|\bcommon\b"

    assert matching(file_units(escalation), r"\bassumption\b", shared) != [], (
        f"{escalation} does not name the assumption the failed fixes shared"
    )


@pytest.mark.parametrize("escalation", ESCALATIONS)
def test_escalation_asks_for_the_assumption_to_be_tested_first(file_units, matching, escalation):
    tested = r"\btest(s|ed|ing)?\b|\bcheck|\bverif|\bprov(e|es|en|ing)\b"

    assert matching(file_units(escalation), r"\bassumption\b", tested, r"\bfirst\b|\bbefore\b") != [], (
        f"{escalation} does not ask for the shared assumption to be tested first"
    )
