"""Each skill in the preference table states its own rule.

Expected values come from spec upstream-adoption, Behaviour 27 (the table of 17 rules and the skills
each one changes) and ticket UA-06 criterion 2. A rule is found by the table's words, or close
synonyms, inside one unit. The testers' half of rule 10 is in tests/ship_testers/, the whats-left half of
rules 15 and 17 in tests/status_board/, and the startup briefing's rules 3 and 17 in
tests/briefing_and_guards/. Rule 16 names no skill.
"""

import pytest

NEGATION = r"\b(?:no|not|never|nor|none|without|cannot)\b|n't\b"

DECIDE_ALONE = [
    r"\b(?:small|minors?)\b",
    r"\bdecid|\bdecisions?\b|\bchoices?\b|\bcalls?\b",
    r"\balone\b|\byourself\b|\bwithout asking\b|\bon your own\b|\bdo not ask\b|\bnot asked\b",
    r"\btell|\breport|\bafterwards?\b|\bsurfac",
]
NO_TICKET_FOR_SMALL_FIXES = [r"\b(?:small|minor|tiny|trivial)\b", r"\b(?:tickets?|issues?)\b", NEGATION]
BATCH_OR_PARALLEL = [
    r"\bbatch",
    r"\bparallel(?:ism)?\b|\bat once\b|\bconcurrent",
    r"\bbulk\b|\bmany\b|\bseveral\b|\bloops?\b|\bserial|\bone by one\b|\bone at a time\b",
]
NO_UNLIKELY_RISKS = [
    r"\brisks?\b",
    r"\bunlikely\b|\bspeculative\b|\bhypothetical\b|\bimprobable\b",
    NEGATION + r"|\bleave\b[^.;]*\bout\b|\bdrop\b|\bcut\b|\bdelete\b|\bremove\b",
]
CHECKING_MATCHES_SIZE = [
    r"\bcheck|\bverif|\breview|\bprocess\b",
    r"\bproportion|\bscales?\b|\bmatch\w*\b[^.;]*\bsize\b|\bsize\b[^.;]*\bmatch|\bsize of the change\b",
]
REMOVE_AFTER_MERGE = [r"\bworktrees?\b", r"\bbranch(?:es)?\b", r"\bremov|\bdelet", r"\bmerg"]
PLAIN_WITH_BACKGROUND = [r"\bplain\b", r"\bbackground\b|\bcontext\b"]
INSTALL_UNLESS_RISKY = [
    r"\binstall",
    r"\bwithout asking\b|\bunasked\b|(?:\bnot|\bnever|n't|\bno need to)\s+ask\b",
    r"\brisk",
]
REAL_MEMORY_AND_DISK = [r"\bmemory\b|\bRAM\b", r"\bdisk\b", r"\breal\b|\bfree\b|\bcheck"]
PILOT_AND_CAP = [
    r"\bpilot",
    r"\bcap(?:s|ped)?\b|\blimit|\bbudget\b|\bceiling\b",
    r"\bmoney\b|\bspend|\bspent\b|\bcosts?\b|\bpaid\b|\bbill",
]
NO_PERMANENT_BYPASS = [r"\bpermissions?\b|\bbypass", r"\bpermanent|\bfor good\b|\bglobal", NEGATION]
STOP_BY_ID = [r"\bprocess(?:es)?\b", r"\bP?IDs?\b", r"\bnames?\b|\bpkill\b|\bkillall\b", NEGATION]
SLOW_TEST_IS_A_DEFECT = [r"\bslow", r"\btests?\b", r"\bdefects?\b"]
SESSION_BY_TITLE = [r"\bsessions?\b", r"\btitles?\b", r"\bIDs?\b", NEGATION]

IMPLEMENT = ["skills/implement/SKILL.md", "skills/implement/worker.md"]
IMPLEMENT_TESTS = ["skills/implement-tests/SKILL.md", "skills/implement-tests/profiles/core.md"]

RULES = [
    pytest.param(["skills/minidiff/SKILL.md"], DECIDE_ALONE, id="1-minidiff"),
    pytest.param(["skills/brainstorm/SKILL.md"], DECIDE_ALONE, id="1-brainstorm"),
    pytest.param(["skills/manage-tickets/SKILL.md"], NO_TICKET_FOR_SMALL_FIXES, id="2-manage-tickets"),
    pytest.param(["skills/minidiff/SKILL.md"], NO_TICKET_FOR_SMALL_FIXES, id="2-minidiff"),
    pytest.param(["skills/manage-tickets/SKILL.md"], BATCH_OR_PARALLEL, id="4-manage-tickets"),
    pytest.param(IMPLEMENT, BATCH_OR_PARALLEL, id="4-implement"),
    pytest.param(["skills/ship/SKILL.md"], NO_UNLIKELY_RISKS, id="5-ship"),
    pytest.param(["skills/unslop/SKILL.md"], NO_UNLIKELY_RISKS, id="5-unslop"),
    pytest.param(["skills/brainstorm/SKILL.md"], CHECKING_MATCHES_SIZE, id="6-brainstorm"),
    pytest.param(["skills/ship/SKILL.md"], REMOVE_AFTER_MERGE, id="7-ship"),
    pytest.param(["skills/brainstorm/SKILL.md"], PLAIN_WITH_BACKGROUND, id="8-brainstorm"),
    pytest.param(["skills/setup-tools/SKILL.md"], INSTALL_UNLESS_RISKY, id="9-setup-tools"),
    pytest.param(["skills/one-shot/SKILL.md"], REAL_MEMORY_AND_DISK, id="10-one-shot"),
    pytest.param(["skills/experiment/SKILL.md"], PILOT_AND_CAP, id="11-experiment"),
    pytest.param(["skills/one-shot/SKILL.md"], PILOT_AND_CAP, id="11-one-shot"),
    pytest.param(["skills/one-shot/SKILL.md"], NO_PERMANENT_BYPASS, id="12-one-shot"),
    pytest.param(["skills/devops/SKILL.md"], STOP_BY_ID, id="13-devops"),
    pytest.param(IMPLEMENT_TESTS, SLOW_TEST_IS_A_DEFECT, id="14-implement-tests"),
    pytest.param(["skills/run-tests/SKILL.md"], SLOW_TEST_IS_A_DEFECT, id="14-run-tests"),
    pytest.param(["skills/recover/SKILL.md"], SESSION_BY_TITLE, id="15-recover"),
]


# One case per rule and skill of Behaviour 27's table, which is why there are more than 16.
@pytest.mark.parametrize("files, rule", RULES)
def test_skill_states_the_preference_rule(plain_units, matching, files, rule):
    assert matching(plain_units(*files), *rule) != [], f"no unit of {files} matches all of {rule}"
