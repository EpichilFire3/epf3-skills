"""Shared state for the epf3-tools import tests: this repo's history graph, the imported commits,
and the captured original epf3-tools facts in fixtures/epf3-tools-original.json."""

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ORIGINAL_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "epf3-tools-original.json"


def git(*args, stdin=None):
    completed = subprocess.run(
        ["git", *args], cwd=REPO, input=stdin, capture_output=True, text=True, check=True
    )
    return completed.stdout


def message(commit):
    return git("log", "-1", "--format=%B", commit)


def trailer_lines(commit):
    return git("interpret-trailers", "--parse", stdin=message(commit)).splitlines()


@pytest.fixture(scope="session")
def original():
    return json.loads(ORIGINAL_FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def branch_graph():
    lines = git("rev-list", "--parents", "HEAD").splitlines()
    return {parts[0]: parts[1:] for parts in (line.split() for line in lines)}


@pytest.fixture(scope="session")
def imported_roots(branch_graph):
    roots = [commit for commit, parents in branch_graph.items() if parents == []]
    return [root for root in roots if git("ls-tree", "--name-only", root).splitlines() == ["tools"]]


@pytest.fixture(scope="session")
def imported_commits(branch_graph, imported_roots):
    skills_roots = [
        commit
        for commit, parents in branch_graph.items()
        if parents == [] and commit not in imported_roots
    ]
    descended_from_skills = set(skills_roots)
    for root in skills_roots:
        descended_from_skills.update(git("rev-list", "--ancestry-path", f"{root}..HEAD").split())
    return [commit for commit in branch_graph if commit not in descended_from_skills]
