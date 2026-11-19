"""Shared state for the epf3-tools import tests: this repo's history graph, the imported commits,
and the captured original epf3-tools facts in fixtures/epf3-tools-original.json."""

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ORIGINAL_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "epf3-tools-original.json"

# The push rule, verbatim from .pre-commit-config.yaml (pre-push and commit-msg): a non-merge
# commit passes when a line of `git interpret-trailers --parse` output matches the extended regex
# ^(Refs|Closes): ([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+$
PUSH_RULE = re.compile(r"^(Refs|Closes): ([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+$")


def _run_git(*args, stdin=None):
    completed = subprocess.run(
        ["git", *args], cwd=REPO, input=stdin, capture_output=True, text=True, check=True
    )
    return completed.stdout


@pytest.fixture(scope="session")
def git():
    return _run_git


@pytest.fixture(scope="session")
def message(git):
    def read(commit):
        return git("log", "-1", "--format=%B", commit)

    return read


@pytest.fixture(scope="session")
def trailer_lines(git, message):
    def parse(commit):
        return git("interpret-trailers", "--parse", stdin=message(commit)).splitlines()

    return parse


@pytest.fixture(scope="session")
def push_rule():
    return PUSH_RULE


@pytest.fixture(scope="session")
def original():
    return json.loads(ORIGINAL_FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def branch_graph(git):
    lines = git("rev-list", "--parents", "HEAD").splitlines()
    return {parts[0]: parts[1:] for parts in (line.split() for line in lines)}


@pytest.fixture(scope="session")
def imported_roots(git, branch_graph):
    roots = [commit for commit, parents in branch_graph.items() if parents == []]
    return [root for root in roots if git("ls-tree", "--name-only", root).splitlines() == ["tools"]]


@pytest.fixture(scope="session")
def imported_commits(git, branch_graph, imported_roots):
    skills_roots = [
        commit
        for commit, parents in branch_graph.items()
        if parents == [] and commit not in imported_roots
    ]
    descended_from_skills = set(skills_roots)
    for root in skills_roots:
        descended_from_skills.update(git("rev-list", "--ancestry-path", f"{root}..HEAD").split())
    return [commit for commit in branch_graph if commit not in descended_from_skills]
