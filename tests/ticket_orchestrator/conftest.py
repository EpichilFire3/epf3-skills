"""Reading agent definitions for the ticket-orchestrator tests.

An agent definition is agents/<name>.md: YAML frontmatter between `---` lines, then a Markdown
body. The repo has no YAML library, so the frontmatter is read by a minimal reader that knows the
shapes the definitions use: `key: value`, a flow list `[a, b]`, a flow mapping `{k: v}`, and an
indented mapping or block list under a key with no value.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
AGENTS = REPO / "agents"
ORCHESTRATOR = AGENTS / "ticket-orchestrator.md"


def _scalar(raw):
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _value(raw):
    value = raw.strip()
    if value.startswith("[") and value.endswith("]"):
        return [_scalar(item) for item in value[1:-1].split(",") if item.strip()]
    if value.startswith("{") and value.endswith("}"):
        pairs = [item.split(":", 1) for item in value[1:-1].split(",") if ":" in item]
        return {_scalar(k): _scalar(v) for k, v in pairs}
    return _scalar(value)


def _split(text):
    lines = [line.rstrip() for line in text.splitlines()]
    start = lines.index("---")
    end = lines.index("---", start + 1)
    return lines[start + 1 : end], "\n".join(lines[end + 1 :])


def _parse(lines):
    data = {}
    key = None
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line[0] in " \t":
            nested = data.get(key)
            if stripped.startswith("- ") and nested in ({}, []):
                data[key] = [*nested, _scalar(stripped[2:])]
            elif isinstance(nested, dict) and ":" in stripped:
                k, v = stripped.split(":", 1)
                nested[k.strip()] = _value(v)
            continue
        k, _, v = line.partition(":")
        key = k.strip()
        data[key] = _value(v) if v.strip() else {}
    return data


def read_definition(path):
    lines, body = _split(path.read_text(encoding="utf-8"))
    return _parse(lines), body


def frontmatter_text(path):
    lines, _ = _split(path.read_text(encoding="utf-8"))
    return "\n".join(lines)


def tools_of(frontmatter):
    tools = frontmatter.get("tools", [])
    if isinstance(tools, str):
        return [item.strip() for item in tools.split(",") if item.strip()]
    return list(tools)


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
def orchestrator_frontmatter():
    frontmatter, _ = read_definition(ORCHESTRATOR)
    return frontmatter


@pytest.fixture
def orchestrator_tools(orchestrator_frontmatter):
    return tools_of(orchestrator_frontmatter)


@pytest.fixture
def orchestrator_cache_ttl(orchestrator_frontmatter):
    """`experimental.cacheTtl`, or None when the mapping or the key is absent."""
    experimental = orchestrator_frontmatter.get("experimental", {})
    if not isinstance(experimental, dict):
        return None
    return experimental.get("cacheTtl")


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
