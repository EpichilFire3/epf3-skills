"""one-shot improves one number without making a second measure worse.

Expected values come from spec upstream-adoption, Behaviour 51 (a try is kept when it "improves the number,
leaves the second measure no worse and passes the tests"; "otherwise it is undone"), Behaviour 52 ("the
target reached, the time the user gave, or five tries in a row with no gain", and the result "lands through
`ship`"), Failure 63 (no second measure: the run "does not start" and "names what is missing while the user
is still present") and Failure 64 (no try helped: it "changes nothing and reports each try with its result"),
and ticket UA-06 criteria 6 to 9.

Seam: skills/one-shot/SKILL.md, mostly its section "Improving one number".
"""

import pytest

ONE_SHOT = "skills/one-shot/SKILL.md"
SECTION = "Improving one number"
PREREQS = "Stage 0: prereqs, with the user"

SECOND_MEASURE = r"\bsecond (?:measure|number|metric)\b"
NO_WORSE = r"\bworse\b"
NO_SECOND_MEASURE = r"\b(?:no|without|missing|lacks?|not)\b"
DOES_NOT_START = r"(?:\bnot|\bnever|n't|\bcannot)\b[^.;]*\bstart|\brefuse|\bstarts? only\b|\bonly starts?\b"
USER_PRESENT = r"\buser is (?:still )?(?:present|here|there|around)\b|\bwhile the user\b|\bbefore the user leaves\b"

# A stop word, then the condition within the same short passage, so a list of stops counts.
STOPS = r"\b(?:stops?|ends?|until)\b.{0,300}?"
FIVE_IN_A_ROW = r"\b(?:five|5)\b[^.;]{0,40}\b(?:in a row|consecutive|running|straight)\b"


@pytest.fixture
def number_units(plain_section):
    return plain_section(ONE_SHOT, SECTION)


def test_goal_has_a_second_measure_that_must_not_get_worse(number_units, matching):
    assert matching(number_units, SECOND_MEASURE, NO_WORSE) != [], number_units


def test_try_is_kept_on_a_gain_with_the_second_measure_no_worse_and_tests_passing(number_units, matching):
    gain = r"\bimprov|\bbetter\b|\bgain"

    assert matching(number_units, r"\bkeep|\bkept\b", gain, r"\bsecond\b", NO_WORSE, r"\btests?\b") != [], number_units


def test_any_other_try_is_undone(number_units, matching):
    undone = r"\bundo\b|\bundone\b|\brevert|\breset\b|\bdiscard|\broll(?:ed)? back\b"

    assert matching(number_units, r"\btry\b|\btries\b", undone) != [], number_units


@pytest.mark.parametrize(
    "condition",
    [
        pytest.param(r"\btarget\b", id="target"),
        pytest.param(r"\btime\b", id="time"),
        pytest.param(FIVE_IN_A_ROW, id="five_tries"),
    ],
)
def test_run_stops_at(number_units, matching, condition):
    section = [" ".join(number_units)]

    assert matching(section, STOPS + condition) != [], f"no stop at {condition}: {section}"


def test_first_stop_reached_ends_the_run(number_units, matching):
    first = r"\bfirst of\b|\bwhichever\b|\bcomes first\b|\bfirst to\b|\bthe first\b|\bany of\b|\bany one of\b"

    assert matching([" ".join(number_units)], STOPS + f"(?:{first})") != [], number_units


def test_result_lands_through_ship(number_units, matching):
    assert matching(number_units, r"(?<![\w-])/?ship\b", r"\bland|\bresult|\bkept\b|\bmerge") != [], number_units


def test_run_without_a_second_measure_does_not_start(plain_units, matching):
    units = plain_units(ONE_SHOT)

    assert matching(units, SECOND_MEASURE, NO_SECOND_MEASURE, DOES_NOT_START) != [], (
        "one-shot does not say that a run with no second measure does not start"
    )


def test_run_without_a_second_measure_names_what_is_missing(plain_units, matching):
    names = r"\bnames?\b|\bnaming\b|\bsays?\b|\btells?\b|\basks?\b"

    assert matching(plain_units(ONE_SHOT), SECOND_MEASURE, r"\bmissing\b", names) != [], (
        "one-shot does not name the missing second measure"
    )


def test_missing_second_measure_is_raised_while_the_user_is_present(plain_units, plain_section, matching):
    in_the_prereqs = matching(plain_section(ONE_SHOT, PREREQS), SECOND_MEASURE)
    said_outright = matching(plain_units(ONE_SHOT), SECOND_MEASURE, USER_PRESENT)

    assert in_the_prereqs + said_outright != [], "the second measure is not settled while the user is present"


def test_run_in_which_no_try_helped_changes_nothing(number_units, matching):
    none_helped = r"\bno try\b|\bnone\b|\bno tries\b|\bnothing helped\b|\bnever helped\b"
    nothing_changed = r"\bnothing (?:has |is )?(?:changed|changes|lands?|to ship|to land)\b|\bchanges nothing\b|\bunchanged\b"

    assert matching(number_units, none_helped, nothing_changed) != [], number_units


def test_report_lists_each_try_with_its_result(number_units, matching):
    each_try = r"\b(?:each|every) try\b|\ball (?:the )?tries\b"

    assert matching(number_units, each_try, r"\breport|\blist", r"\bresults?\b|\bvalues?\b") != [], number_units
