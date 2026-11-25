"""diagnose's worktree comes from the integration branch, and the onboarding text says so.

Spec epf3-root, Behaviour 18: diagnose creates its worktree from the integration branch of the
repo, not from a fixed branch name; this already holds and stays true, and the onboarding text that
still says "worktree on development" is corrected. Ticket ER-01, criterion 11.

Every seam is Markdown read as text (bundle): README.md, whose onboarding sequence diagram is a
fenced block read line by line; skills/setup-skills/SKILL.md section "Onboard"; and
skills/diagnose/SKILL.md section "Process", step 2, where diagnose makes its worktree.
"""

import re

import pytest

ON_DEVELOPMENT = r"\bworktree\s+(on|from|off)\s+[`'\"]?development\b"
INTEGRATION_BRANCH = r"\bintegration\s+branch\b"

ONBOARDING = {
    "readme": lambda doc_lines, section_units: doc_lines("README.md"),
    "onboard": lambda doc_lines, section_units: section_units("skills/setup-skills/SKILL.md", "Onboard"),
}


@pytest.mark.parametrize("place", sorted(ONBOARDING), ids=sorted(ONBOARDING))
def test_onboarding_text_says_no_worktree_on_development(doc_lines, section_units, place):
    text = " ".join(ONBOARDING[place](doc_lines, section_units))

    assert re.findall(ON_DEVELOPMENT, text, re.IGNORECASE) == []


def test_onboarding_text_says_the_worktree_comes_from_the_integration_branch(doc_lines, section_units, matching):
    lines = ONBOARDING["readme"](doc_lines, section_units) + ONBOARDING["onboard"](doc_lines, section_units)

    assert matching(lines, r"\bworktree\b", INTEGRATION_BRANCH) != []


def test_diagnose_makes_its_worktree_from_the_integration_branch(numbered_step_units, matching):
    units = numbered_step_units("skills/diagnose/SKILL.md", "process", 2)

    assert matching(units, r"\bworktree\b", INTEGRATION_BRANCH) != []
