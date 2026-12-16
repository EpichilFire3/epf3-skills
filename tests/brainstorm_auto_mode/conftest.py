"""Reading the instructions behind brainstorm's auto mode and one-shot's design stage that follows it.

Spec brainstorm-autopilot, Behaviour 1-28 and Failure 29-32; ticket BA-01. Every seam is Markdown
read as instructions by an agent:

- skills/brainstorm/SKILL.md: its frontmatter key `description`, and the level-2 section
  "Auto mode", read whole with its level-3 subsections; the rest of the file, outside that section,
  for the interactive text.
- skills/one-shot/SKILL.md: sections "Stage 1: design, brainstorm in auto mode", "Stage 2: spec" and
  "Stage 4: build".

The section reader and the per-paragraph unit reader are tests/oneshot_build/conftest.py's (the
reader the existing one-shot build-stage text checks use), loaded by path. A section runs from its
heading to the next heading of the same or a higher level. A unit is one blank-line paragraph (a
lead line and the list under it, when no blank line parts them) or one table row, whitespace
collapsed, backticks kept. Patterns match case-insensitively.
"""

import importlib.util
import re
from pathlib import Path

import pytest


def _load(folder, name):
    path = Path(__file__).resolve().parents[1] / folder / "conftest.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = _load("oneshot_build", "brainstorm_auto_mode_paragraph_reader")

REPO = reader.REPO
BRAINSTORM_SKILL = REPO / "skills" / "brainstorm" / "SKILL.md"
ONESHOT_SKILL = REPO / "skills" / "one-shot" / "SKILL.md"

AUTO_MODE_HEADING = "Auto mode"
DESIGN_HEADING = "Stage 1: design, brainstorm in auto mode"
SPEC_HEADING = "Stage 2: spec"
BUILD_HEADING = "Stage 4: build"
ONESHOT_STAGES = {"design": DESIGN_HEADING, "spec": SPEC_HEADING, "build": BUILD_HEADING}


def _text(path):
    return path.read_text(encoding="utf-8")


def _section_units(path, title):
    found = reader.units(reader.read_section(_text(path), title))
    assert found, f"{path.relative_to(REPO)} has no section headed {title!r}, or it is empty"
    return found


def find_matching(units, *patterns):
    """The units matching every pattern, case-insensitive."""
    return [unit for unit in units if all(re.search(p, unit, re.IGNORECASE) for p in patterns)]


@pytest.fixture
def matching():
    """The units matching every pattern, case-insensitive."""
    return find_matching


@pytest.fixture
def brainstorm_text():
    return _text(BRAINSTORM_SKILL)


@pytest.fixture
def auto_units():
    """Units of brainstorm's "Auto mode" section, its subsections included."""
    return _section_units(BRAINSTORM_SKILL, AUTO_MODE_HEADING)


@pytest.fixture
def brainstorm_section_raw():
    """The raw text of a section of brainstorm's SKILL.md, empty when the heading is absent."""

    def found(title):
        return reader.read_section(_text(BRAINSTORM_SKILL), title)

    return found


@pytest.fixture
def brainstorm_section_units():
    """Units of a section of brainstorm's SKILL.md; empty when the heading is absent."""

    def found(title):
        return reader.units(reader.read_section(_text(BRAINSTORM_SKILL), title))

    return found


@pytest.fixture
def outside_auto_units(brainstorm_text):
    """Units of brainstorm's SKILL.md with the body of the "Auto mode" section taken out."""
    body = reader.read_section(brainstorm_text, AUTO_MODE_HEADING)
    assert body.strip(), "brainstorm's SKILL.md has no Auto mode section"
    return reader.units(brainstorm_text.replace(body, ""))


def frontmatter_description(text):
    """The `description` value of the YAML frontmatter at the top of `text`, whitespace collapsed;
    empty when there is no frontmatter or no such key."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    closing = [index for index in range(1, len(lines)) if lines[index].strip() == "---"]
    block = lines[1 : closing[0]] if closing else []
    starts = [index for index, line in enumerate(block) if line.startswith("description:")]
    if not starts:
        return ""
    collected = [block[starts[0]][len("description:") :]]
    for line in block[starts[0] + 1 :]:
        if re.match(r"^[A-Za-z_][\w-]*:", line):
            break
        collected.append(line)
    return " ".join(" ".join(collected).split())


@pytest.fixture
def brainstorm_description():
    return frontmatter_description(_text(BRAINSTORM_SKILL))


@pytest.fixture
def oneshot_stage_units():
    """Units of one of one-shot's stages, by name: design, spec or build."""

    def found(name):
        return _section_units(ONESHOT_SKILL, ONESHOT_STAGES[name])

    return found


@pytest.fixture
def design_units(oneshot_stage_units):
    """Units of one-shot's "Stage 1: design, brainstorm in auto mode"."""
    return oneshot_stage_units("design")
