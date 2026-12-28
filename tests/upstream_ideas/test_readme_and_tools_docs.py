"""The README says which built-in commands stay, and the tools' instructions say they have tests.

Expected values come from spec upstream-adoption, Behaviour 54 ("The README says `/init` and
`/security-review` stay available under the full setup. The tools' own instructions say the tools have
tests.") and ticket UA-02 criterion 17.

Seams: README.md; tools/CLAUDE.md and tools/ARCHITECTURE.md.
"""

import pytest

NO_TESTS = (
    r"\b(no|without|without any)\s+((automated|unit)\s+)?(tests?|test suite)\b"
    r"|(\bnot|n't)\s+have\s+(any\s+)?tests?\b"
)


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(r"(?<![\w/])/init\b", id="init"),
        pytest.param(r"(?<![\w/])/security-review\b", id="security-review"),
    ],
)
def test_readme_says_the_command_stays_available(file_units, matching, command):
    stays = r"\bstays?\b|\bavailable\b|\bkeeps?\b|\bkept\b|\bstill\b"

    assert matching(file_units("README.md"), command, stays) != [], f"README.md does not say {command} stays available"


def test_tools_instructions_say_the_tools_have_tests(file_units, sentences_of, matching):
    sentences = sentences_of(file_units("tools/CLAUDE.md", "tools/ARCHITECTURE.md"))
    denying = matching(sentences, NO_TESTS)

    assert [sentence for sentence in matching(sentences, r"\btests\b") if sentence not in denying] != [], (
        "neither tools/CLAUDE.md nor tools/ARCHITECTURE.md says the tools have tests"
    )


@pytest.mark.parametrize("name", ["CLAUDE.md", "ARCHITECTURE.md"])
def test_tools_instructions_never_say_there_are_no_tests(file_units, sentences_of, matching, name):
    assert matching(sentences_of(file_units(f"tools/{name}")), NO_TESTS) == []
