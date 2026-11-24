"""No test reads the real corpus, whatever the criterion, in the author's rule and the profile's rule.

Expected values come from spec rerun-radius, Addendum 3, Behaviour 50, and the ticket's three
criteria. A test never reads the real corpus or a whole real document to prove a criterion,
including a criterion stated about real data. A claim about the real data is something a recorded
run measures; the test checks the code on the smallest fixture that fails when the code is wrong.
The test author's input-size rule (item 7 of "Invariants" in agents/test-author.md) and the core
profile's matching rule (rule 29, under "Size of inputs") lose the "when the criterion itself is
about real data" exception, and say the same thing.

Each rule is read from its number line to the next numbered item or heading of its section,
whitespace collapsed and emphasis dropped, then matched one sentence at a time.
"""

import re
from pathlib import Path

import pytest

CORE_PROFILE_PATH = (
    Path(__file__).resolve().parents[2] / "skills" / "implement-tests" / "profiles" / "core.md"
)

NEVER_REAL_INPUT = (
    r"\b(never|not|no)\b",
    r"\bcorpus\b",
    r"\b(whole|entire)\b[^.;]*\bdocuments?\b",
)
INCLUDES_REAL_DATA_CRITERION = (
    r"\bcriteri(on|a)\b",
    r"\breal[- ]data\b",
    r"\b(including|even|also|regardless|whatever)\b",
)
CLAIM_TO_RECORDED_RUN = (r"\bclaims?\b", r"\brecorded runs?\b")
SMALLEST_FAILING_FIXTURE = (
    r"\bsmallest\b[^.;]*\b(fixture|input)s?\b",
    r"\bfails? when the code is wrong\b",
)
REAL_DATA_EXCEPTION = (
    r"\bonly when\b[^.;]*\breal[- ]data\b"
    r"|\bunless\b[^.;]*\breal[- ]data\b"
    r"|\bexcept (when|where|if)\b[^.;]*\breal[- ]data\b"
)

_NUMBERED = re.compile(r"^\d+\.\s")
_HEADING = re.compile(r"^#{1,6}\s")


def numbered_rule(raw, heading, number):
    """The collapsed text of item `number` of the section under `heading`, or "" when absent."""
    lines = raw.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if line.strip().lower() == heading.lower()), None
    )
    if start is None:
        return ""
    opening = re.compile(rf"^{number}\.\s")
    collected = []
    for line in lines[start + 1 :]:
        if _HEADING.match(line):
            break
        if collected and _NUMBERED.match(line):
            break
        if collected or opening.match(line):
            collected.append(line)
    text = " ".join(" ".join(collected).split())
    return text.replace("*", "").replace("`", "")


@pytest.fixture
def author_rule(author_body):
    return numbered_rule(author_body, "## Invariants", 7)


@pytest.fixture
def profile_rule():
    return numbered_rule(CORE_PROFILE_PATH.read_text(encoding="utf-8"), "## Size of inputs", 29)


@pytest.fixture(
    params=["author_rule", "profile_rule"],
    ids=["test-author-rule-7", "core-profile-rule-29"],
)
def input_size_rule(request):
    return request.getfixturevalue(request.param)


def test_input_size_rule_never_takes_the_real_corpus_or_a_whole_real_document(
    input_size_rule, sentence_matches
):
    assert sentence_matches(input_size_rule, *NEVER_REAL_INPUT), (
        "the rule does not forbid the real corpus and a whole real document as a test input"
    )


def test_input_size_rule_has_no_real_data_exception(input_size_rule, sentence_matches):
    assert not sentence_matches(input_size_rule, REAL_DATA_EXCEPTION), (
        "the rule still allows real data when the criterion is about real data"
    )


def test_input_size_rule_holds_for_a_criterion_about_real_data(input_size_rule, sentence_matches):
    assert sentence_matches(input_size_rule, *INCLUDES_REAL_DATA_CRITERION), (
        "the rule does not say the ban includes a criterion stated about real data"
    )


def test_input_size_rule_sends_a_real_data_claim_to_the_recorded_run(
    input_size_rule, sentence_matches
):
    assert sentence_matches(input_size_rule, *CLAIM_TO_RECORDED_RUN), (
        "the rule does not send a claim about the real data to a recorded run"
    )


def test_input_size_rule_checks_the_code_on_the_smallest_fixture_that_fails(
    input_size_rule, sentence_matches
):
    assert sentence_matches(input_size_rule, *SMALLEST_FAILING_FIXTURE), (
        "the rule does not check the code on the smallest fixture that fails when the code is wrong"
    )


@pytest.mark.parametrize(
    ("patterns", "expected"),
    [
        pytest.param(NEVER_REAL_INPUT, (True, True), id="never-corpus-or-whole-document"),
        pytest.param(INCLUDES_REAL_DATA_CRITERION, (True, True), id="covers-real-data-criterion"),
        pytest.param(CLAIM_TO_RECORDED_RUN, (True, True), id="claim-to-recorded-run"),
        pytest.param(SMALLEST_FAILING_FIXTURE, (True, True), id="smallest-failing-fixture"),
        pytest.param((REAL_DATA_EXCEPTION,), (False, False), id="real-data-exception"),
    ],
)
def test_both_input_size_rules_say_the_same_thing(
    patterns, expected, author_rule, profile_rule, sentence_matches
):
    found = (sentence_matches(author_rule, *patterns), sentence_matches(profile_rule, *patterns))

    assert found == expected, (
        "the test author's rule 7 and the core profile's rule 29 disagree (author, profile)"
    )
