"""trail, wizard, wait-what, research and experiment are reached more often.

Expected values come from spec upstream-adoption, Behaviour 21 ("The implementer, ship-reviewer and
debugger start with the `trail` skill loaded.") and Behaviour 22 ("Claude may start `wizard` and
`wait-what` itself. The descriptions of `research`, `experiment`, `wizard` and `wait-what` contain
phrases the user types, such as "find me a tool" and "which is better"."), and ticket UA-02 criteria
14 and 15.

Seams: the `skills` key of three agent definitions; the frontmatter of four skills; LANES, the lane
table of the session brief, where `(you type)` marks a command only the user starts.
"""

import re

import pytest

DESCRIBED_SKILLS = ("research", "experiment", "wizard", "wait-what")
USER_ONLY = r"\bonly (when|if) (the )?(user|you) (types?|typed|runs?|invokes?)\b|\buser-invoked\b"


@pytest.mark.parametrize("agent", ["implementer", "ship-reviewer", "debugger"])
def test_agent_starts_with_the_trail_skill_loaded(frontmatter_value, agent):
    loaded = re.findall(r"[\w:-]*\w", frontmatter_value(f"agents/{agent}.md", "skills"))

    assert "trail" in loaded, f"agents/{agent}.md does not preload trail: {loaded}"


@pytest.mark.parametrize("skill", ["wizard", "wait-what"])
def test_claude_may_start_the_skill_itself(frontmatter_value, skill):
    path = f"skills/{skill}/SKILL.md"

    assert frontmatter_value(path, "disable-model-invocation").lower() != "true"
    assert re.findall(USER_ONLY, frontmatter_value(path, "description"), re.IGNORECASE) == []


@pytest.mark.parametrize("skill", ["wizard", "wait-what"])
def test_session_brief_does_not_reserve_the_skill_for_the_user(lane_lines, matching, skill):
    assert lane_lines != [], "the session brief has no lane table"

    assert matching(lane_lines, rf"(?<![\w-]){skill}(?![\w-])", r"\byou type\b") == []


@pytest.mark.parametrize(
    "phrase",
    [
        pytest.param("find me a tool", id="find-me-a-tool"),
        pytest.param("which is better", id="which-is-better"),
    ],
)
def test_descriptions_contain_the_phrases_the_user_types(frontmatter_value, phrase):
    descriptions = [frontmatter_value(f"skills/{skill}/SKILL.md", "description") for skill in DESCRIBED_SKILLS]

    assert phrase in " ".join(descriptions).lower()


@pytest.mark.parametrize(
    ("skill", "request_words"),
    [
        pytest.param("wizard", r"\bsteps?\b", id="wizard"),
        pytest.param("wait-what", r"\bplain|\bsimpl|\bexplain|\bexplanation\b", id="wait-what"),
    ],
)
def test_description_names_the_request_that_starts_the_skill(frontmatter_value, skill, request_words):
    description = frontmatter_value(f"skills/{skill}/SKILL.md", "description")

    assert re.search(request_words, description, re.IGNORECASE), f"{skill}: {description!r}"
