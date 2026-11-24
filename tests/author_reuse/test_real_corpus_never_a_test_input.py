"""No test reads the real corpus, whatever the criterion, in the author's rule and the profile's rule.

Expected values come from spec rerun-radius, Addendum 3, Behaviour 50, and the ticket's three
criteria. A test never reads the real corpus or a whole real document to prove a criterion,
including a criterion stated about real data. A claim about the real data is something a recorded
run measures; the test checks the code on the smallest fixture that fails when the code is wrong.
The test author's input-size rule (item 7 of "Invariants" in agents/test-author.md) and the core
profile's matching rule (rule 29, under "Size of inputs") lose the "when the criterion itself is
about real data" exception, and say the same thing.

Every check below runs on both rules with the same patterns, so both passing is the ticket's third
criterion: the two rules say the same thing.
"""

import re

import pytest

NEVER_REAL_INPUT = (
    r"\b(never|not|no)\b",
    r"\bcorpus\b",
    r"\b(whole|entire)\b[^.;]*\bdocuments?\b",
)
# The ban is stated for any criterion and names real data in that sentence or the next.
BAN_INCLUDES_REAL_DATA_CRITERION = (
    r"\b(including|even|also|regardless|whatever|any)\b[^.;]*\bcriteri(on|a)\b[^.;]*[.;]?[^.;]*\breal[- ]data\b"
    r"|\breal[- ]data\b[^.;]*\b(including|even|also|regardless|whatever|any)\b[^.;]*\bcriteri(on|a)\b"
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


@pytest.fixture
def author_rule(author_section_units):
    return next(
        (unit for unit in author_section_units("Invariants") if re.match(r"^7\.\s", unit)), ""
    )


@pytest.fixture
def profile_rule(profile_rules):
    return next((rule for rule in profile_rules if re.match(r"^29\.\s", rule)), "")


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


def test_input_size_rule_holds_for_a_criterion_about_real_data(input_size_rule, unit_matches):
    assert unit_matches([input_size_rule], BAN_INCLUDES_REAL_DATA_CRITERION), (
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
