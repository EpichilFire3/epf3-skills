"""Reading agent definitions for the ticket-orchestrator tests.

An agent definition is agents/<name>.md: YAML frontmatter between `---` lines, then a Markdown
body. The repo has no YAML library, so the frontmatter is read by regex for the four values the
tests need: `name`, `model`, the flow list `tools`, and `cacheTtl` under the `experimental` mapping.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
AGENTS = REPO / "agents"
ORCHESTRATOR = AGENTS / "ticket-orchestrator.md"
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _split(text):
    lines = [line.rstrip() for line in text.splitlines()]
    start = lines.index("---")
    end = lines.index("---", start + 1)
    return lines[start + 1 : end], "\n".join(lines[end + 1 :])


def _top_level(lines, key):
    """The text after `key:` on an unindented line, or None."""
    for line in lines:
        match = re.fullmatch(rf"{key}:[ \t]*(.*)", line)
        if match:
            return match.group(1).strip()
    return None


def _nested(lines, parent, key):
    """The text after `key:` on a line indented under the unindented `parent:` line, or None."""
    inside = False
    for line in lines:
        if line and line[0] not in " \t":
            inside = line.startswith(f"{parent}:")
            continue
        match = re.fullmatch(rf"[ \t]+{key}:[ \t]*(.*)", line)
        if inside and match:
            return match.group(1).strip()
    return None


def read_definition(path):
    """The keys the tests need: name, model, tools (a flow list) and experimental.cacheTtl."""
    lines, body = _split(path.read_text(encoding="utf-8"))
    tools = _top_level(lines, "tools") or ""
    frontmatter = {
        "name": _top_level(lines, "name"),
        "model": _top_level(lines, "model"),
        "tools": [item.strip() for item in tools.strip("[]").split(",") if item.strip()],
        "cacheTtl": _nested(lines, "experimental", "cacheTtl"),
    }
    return frontmatter, body


def frontmatter_text(path):
    lines, _ = _split(path.read_text(encoding="utf-8"))
    return "\n".join(lines)


def section(body, title):
    """The text under the heading `title`, up to the next heading of the same or a higher level."""
    lines = body.splitlines()
    heading = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
    start = None
    level = 0
    for index, line in enumerate(lines):
        match = heading.match(line)
        if match and match.group(2).strip().lower() == title.lower():
            start = index + 1
            level = len(match.group(1))
            break
    if start is None:
        return ""
    collected = []
    for line in lines[start:]:
        match = heading.match(line)
        if match and len(match.group(1)) <= level:
            break
        collected.append(line)
    return "\n".join(collected)


def collapse(text):
    """Whitespace collapsed to single spaces, so a phrase matches wherever the wording wraps."""
    return " ".join(text.split())


def headings(body):
    heading = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
    return [m.group(1).strip().lower() for m in map(heading.match, body.splitlines()) if m]


@pytest.fixture
def has_sentence_with():
    """True when one sentence of the given collapsed text matches every pattern.

    A sentence ends at a `.`, `!` or `?` followed by whitespace.
    """

    def matches(text, *patterns):
        return any(
            all(re.search(pattern, sentence) for pattern in patterns)
            for sentence in SENTENCE_END.split(text)
        )

    return matches


@pytest.fixture
def orchestrator_frontmatter():
    frontmatter, _ = read_definition(ORCHESTRATOR)
    return frontmatter


@pytest.fixture
def orchestrator_tools(orchestrator_frontmatter):
    return orchestrator_frontmatter["tools"]


@pytest.fixture
def orchestrator_cache_ttl(orchestrator_frontmatter):
    """`experimental.cacheTtl`, or None when the mapping or the key is absent."""
    return orchestrator_frontmatter["cacheTtl"]


@pytest.fixture
def orchestrator_body():
    _, body = read_definition(ORCHESTRATOR)
    return body


@pytest.fixture
def orchestrator_text(orchestrator_body):
    return collapse(orchestrator_body)


@pytest.fixture
def orchestrator_headings(orchestrator_body):
    return headings(orchestrator_body)


@pytest.fixture
def orchestrator_section(orchestrator_body):
    def text_under(title):
        return collapse(section(orchestrator_body, title))

    return text_under


@pytest.fixture
def role_frontmatter_text():
    def text_of(role):
        return frontmatter_text(AGENTS / f"{role}.md")

    return text_of
