"""The smallest-input rule and the never-the-real-corpus rule, in the author's instructions and the profile.

Expected values come from spec test-time-budget, Behaviour 22 and Failure 32, ticket TTB-06
criterion 6, and spec rerun-radius, Behaviour 50. The test author uses the smallest input that fails
when the code is wrong. A test never reads the real corpus or a whole real document to prove a
criterion, whatever the criterion says; a claim about the real data is something a recorded run
measures. Both the test author's instructions and the core test profile state it; in the profile it
is a numbered rule, so a real-corpus input is found where the profile's rules are checked.
"""

SMALLEST_INPUT = (r"\bsmallest input\b", r"\bfail")
NEVER_REAL_CORPUS = (r"\b(never|not|no)\b", r"\bcorpus\b", r"\b(whole|entire)\b[^.;]*\bdocument\b")
RECORDED_RUN = (r"\brecorded run\b", r"\bclaim\b")


def test_author_instructions_carry_the_smallest_input_rule(author_units, unit_matches):
    assert unit_matches(author_units, *SMALLEST_INPUT), (
        "the test author's instructions do not state the smallest input that fails"
    )


def test_author_instructions_never_take_the_real_corpus(author_units, unit_matches):
    assert unit_matches(author_units, *NEVER_REAL_CORPUS), (
        "the test author's instructions do not rule out the real corpus and a whole real document"
    )
    assert unit_matches(author_units, *RECORDED_RUN), (
        "the test author's instructions do not send a real-data claim to a recorded run"
    )


def test_profile_states_the_smallest_input_rule_as_a_numbered_rule(profile_rules, unit_matches):
    assert unit_matches(profile_rules, *SMALLEST_INPUT), (
        "no numbered rule of the core profile states the smallest input that fails"
    )


def test_profile_states_the_never_real_corpus_rule_as_a_numbered_rule(profile_rules, unit_matches):
    assert unit_matches(profile_rules, *NEVER_REAL_CORPUS), (
        "no numbered rule of the core profile rules out the real corpus and a whole real document"
    )
    assert unit_matches(profile_rules, *RECORDED_RUN), (
        "no numbered rule of the core profile sends a real-data claim to a recorded run"
    )
