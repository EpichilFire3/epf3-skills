"""The ticket orchestrator's definition pins the Sonnet family.

Spec two-level-orchestration, Addendum 2, Behaviour 43: "The ticket orchestrator is pinned to
Sonnet." Ticket TLO-09 criterion 1: "Given the ticket orchestrator's definition, when its model is
read, then it names the Sonnet family, and no other family." The families are those the dispatch
guard knows: haiku, sonnet, opus, fable.
"""

import pytest

OTHER_FAMILIES = ["opus", "haiku", "fable"]


def test_ticket_orchestrator_definition_names_the_sonnet_family(orchestrator_frontmatter):
    model = str(orchestrator_frontmatter.get("model") or "")

    assert "sonnet" in model.lower(), f"model is {model!r}, not a Sonnet pin"


@pytest.mark.parametrize("other", OTHER_FAMILIES, ids=OTHER_FAMILIES)
def test_ticket_orchestrator_definition_names_no_other_family(orchestrator_frontmatter, other):
    model = str(orchestrator_frontmatter.get("model") or "")

    assert other not in model.lower(), f"model is {model!r}, which names {other}"
