"""Every outside source the upstream-adoption epic used is credited.

Expected values come from spec upstream-adoption, Behaviour 53 (each project with the commit read, the three X
posts, the README's "Inspired by" section) and ticket UA-06 criterion 10.

Seams: SOURCES.md and README.md. A project and its commit stand in one unit: a table row, a list item or a
paragraph.
"""

import pytest

PROJECTS = [
    pytest.param([r"\bgstack\b", r"\be5d29cc"], id="gstack"),
    pytest.param([r"\bmattpocock/skills\b", r"\b688f28b1"], id="mattpocock-skills"),
    pytest.param([r"\bpstack\b", r"\bcursor/plugins\b", r"\baa9d1dfe"], id="pstack"),
    pytest.param([r"\bpstack\b|\bcursor/plugins\b", r"\btest", r"\b3f7f415"], id="pstack-testing-skills"),
    pytest.param([r"\bweb-agent-testers\b", r"\baf82597"], id="web-agent-testers"),
    pytest.param([r"\bmobile-agent-testers\b", r"\b5d7ccc9"], id="mobile-agent-testers"),
    pytest.param([r"\bagent-browser\b", r"\be461e8e"], id="agent-browser"),
]


@pytest.mark.parametrize("project", PROJECTS)
def test_sources_list_the_project_with_the_commit_read(plain_units, matching, project):
    assert matching(plain_units("SOURCES.md"), *project) != [], f"no entry of SOURCES.md matches all of {project}"


@pytest.mark.parametrize("author", ["gwevans6", "Hartdrawss", "vineerpasam"])
def test_sources_list_the_post_author(plain_units, matching, author):
    assert matching(plain_units("SOURCES.md"), rf"\b{author}\b") != [], f"SOURCES.md does not credit {author}"


def test_readme_has_an_inspired_by_section(plain_section):
    assert plain_section("README.md", "Inspired by") != []
