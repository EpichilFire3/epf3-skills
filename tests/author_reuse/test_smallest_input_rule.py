"""The smallest-input rule and the real-data condition, in the author's instructions and the profile.

Expected values come from spec test-time-budget, Behaviour 22 and Failure 32, and ticket TTB-06
criterion 6. The test author uses the smallest input that fails when the code is wrong. A fixture
taken from real data is used only when the criterion itself is about real data. Both the test
author's instructions and the core test profile state it; in the profile it is a numbered rule, so a
real-data fixture for a criterion not about real data is found where the profile's rules are checked.
"""

SMALLEST_INPUT = (r"\bsmallest input\b", r"\bfail")
REAL_DATA = (r"\breal[- ]data\b", r"\bfixtures?\b", r"\bonly\b|\bunless\b")


def test_author_instructions_carry_the_smallest_input_rule(author_units, unit_matches):
    assert unit_matches(author_units, *SMALLEST_INPUT), (
        "the test author's instructions do not state the smallest input that fails"
    )


def test_author_instructions_carry_the_real_data_condition(author_units, unit_matches):
    assert unit_matches(author_units, *REAL_DATA), (
        "the test author's instructions do not limit real-data fixtures to real-data criteria"
    )


def test_profile_states_the_smallest_input_rule_as_a_numbered_rule(profile_rules, unit_matches):
    assert unit_matches(profile_rules, *SMALLEST_INPUT), (
        "no numbered rule of the core profile states the smallest input that fails"
    )


def test_profile_states_the_real_data_condition_as_a_numbered_rule(profile_rules, unit_matches):
    assert unit_matches(profile_rules, *REAL_DATA), (
        "no numbered rule of the core profile limits real-data fixtures to real-data criteria"
    )
