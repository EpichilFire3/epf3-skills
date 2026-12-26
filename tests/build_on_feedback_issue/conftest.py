"""Reading the instructions behind "build on the feedback issue, never cut a new ticket for it".

Ticket #175 (origin discovered, no spec; the ticket body is the authority). Every seam is Markdown
read as instructions by an agent:

- skills/implement/SKILL.md, section "Input gate, per ticket".
- skills/manage-tickets/SKILL.md, sections "scope `<n>`", "file", "Discovered work" and "sweep".
- skills/minidiff/SKILL.md, section "Process", its numbered step 5.
- skills/to-tickets/SKILL.md, sections "Slicing" and "Before it publishes".
- skills/skill-feedback/SKILL.md, section "4. Find a duplicate".

The round reopened 2026-12-09 adds to-tickets' "The epic" (its fenced markdown block) and
manage-tickets' "amend `<spec>`".

The Markdown reader is the one in tests/parallel_full_run/conftest.py, loaded by path as
tests/blockers_gate_merge/conftest.py does. A section runs from its heading to the next heading of
the same or a higher level. A unit is one prose paragraph, one heading, one list item, one table
row or one fenced block, whitespace collapsed. A sentence is split after a full stop or a
semicolon.

Two seams are shell, run rather than read: the scope block, under bash with a fake gh on PATH, and
the --jq filters of the marker lookups, under jq. See the section at the end of this file.
"""

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import NamedTuple

import pytest


def _load(folder, name):
    path = Path(__file__).resolve().parents[1] / folder / "conftest.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = _load("parallel_full_run", "build_on_feedback_issue_markdown_reader")

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
any_unit_matches = reader.any_unit_matches

REPO = reader.REPO
IMPLEMENT_SKILL = REPO / "skills" / "implement" / "SKILL.md"
MANAGE_TICKETS_SKILL = REPO / "skills" / "manage-tickets" / "SKILL.md"
MINIDIFF_SKILL = REPO / "skills" / "minidiff" / "SKILL.md"
TO_TICKETS_SKILL = REPO / "skills" / "to-tickets" / "SKILL.md"
SKILL_FEEDBACK_SKILL = REPO / "skills" / "skill-feedback" / "SKILL.md"
FAKE_GH = Path(__file__).resolve().parent / "fake_gh.py"

INPUT_GATE_HEADING = "input gate, per ticket"
SCOPE_HEADING = "scope `<n>`"
PROCESS_HEADING = "process"
SLICING_HEADING = "slicing"
BEFORE_PUBLISH_HEADING = "before it publishes"
DUPLICATE_HEADING = "4. find a duplicate"
SWEEP_HEADING = "sweep"
EPIC_HEADING = "the epic"
AMEND_HEADING = "amend `<spec>`"

cells = reader.cells
_EPIC_TICKET_LINE = re.compile(r"^\s*[-*]\s+<KEY-\d+>")

# A mention of a feedback issue: its marker, or the ticket's name for it.
FEEDBACK = r"epf3:feedback|\bfeedback issues?\b"


def _text(path):
    return path.read_text(encoding="utf-8")


@pytest.fixture
def unit_matches():
    """True when one of the given units matches every pattern, case-insensitive by default."""
    return any_unit_matches


@pytest.fixture
def implement_gate_raw():
    """Raw text of implement's "Input gate, per ticket"."""
    return read_section(_text(IMPLEMENT_SKILL), INPUT_GATE_HEADING)


@pytest.fixture
def implement_gate_units(implement_gate_raw):
    return units(implement_gate_raw)


@pytest.fixture
def feedback_gate_sentences(implement_gate_units):
    """The sentences of the input gate's units that speak of a feedback issue."""
    return [
        sentence
        for unit in implement_gate_units
        if re.search(FEEDBACK, unit, re.IGNORECASE)
        for sentence in sentences(unit)
    ]


@pytest.fixture
def scope_raw():
    """Raw text of manage-tickets' "scope `<n>`" operation, its fenced bash block included."""
    return read_section(_text(MANAGE_TICKETS_SKILL), SCOPE_HEADING)


@pytest.fixture
def manage_tickets_units():
    """Units of the manage-tickets section titled `title`."""

    def units_of(title):
        return units(read_section(_text(MANAGE_TICKETS_SKILL), title))

    return units_of


@pytest.fixture
def minidiff_process_units():
    return units(read_section(_text(MINIDIFF_SKILL), PROCESS_HEADING))


@pytest.fixture
def to_tickets_sentences():
    """Sentences of to-tickets' "Slicing" and "Before it publishes" sections together."""
    text = _text(TO_TICKETS_SKILL)
    raw = read_section(text, SLICING_HEADING) + "\n\n" + read_section(text, BEFORE_PUBLISH_HEADING)
    return sentences(raw)


# Running the fenced shell blocks (ledger, Bundle round 1).
#
# The scope block is filled as its caller fills it: `<n>` is the issue number, `<kind>` the marker's
# origin value, and the `...` template lines of its quoted heredoc (and its `- [ ] Given ..., then
# ...` line) carry the section text. It runs under bash with a fake gh first on PATH (fake_gh.py,
# beside this file) holding one open issue; the issue's body is read back from the fake's state.
#
# The marker lookups are the --jq filters of the `gh issue list` calls, run with `jq -r` over a
# hand-written issue array, as gh runs its own --jq over the list it fetched.

ISSUE_NUMBER = 42
SUBPROCESS_TIMEOUT_S = 60

_FENCE_OPEN = re.compile(r"^\s*(`{3,}|~{3,})\s*([^\s`]*)")
_AC_TEMPLATE = "- [ ] Given ..., then ..."
_LIST_CALL = re.compile(
    r"gh issue list\b(?P<options>[^'\"|;]*?)(?:--jq|-q)(?:\s+|=)"
    r"(?:'(?P<single>[^']*)'|\"(?P<double>(?:[^\"\\]|\\.)*)\")",
    re.DOTALL,
)


def fenced_blocks(raw):
    """(info string, dedented inner text) of every fenced block of `raw`, in order."""
    found = []
    fence = None
    info = ""
    inner = []
    for line in raw.splitlines():
        if fence is None:
            marker = _FENCE_OPEN.match(line)
            if marker:
                fence, info, inner = marker.group(1), marker.group(2), []
            continue
        stripped = line.strip()
        if stripped.startswith(fence) and not stripped.strip(fence[0]):
            found.append((info, textwrap.dedent("\n".join(inner))))
            fence = None
            continue
        inner.append(line)
    return found


def fill_scope_block(block, kind, what_to_build, acceptance, demo):
    """The scope block with its placeholders and template lines filled as the caller fills them."""
    script = block.replace("<n>", str(ISSUE_NUMBER)).replace("<kind>", kind)
    remaining = [what_to_build, demo]
    filled = []
    for line in script.split("\n"):
        indent = line[: len(line) - len(line.lstrip())]
        if line.strip() == "...":
            if not remaining:
                raise ValueError("the scope block has more `...` template lines than Bundle round 1 names")
            line = indent + remaining.pop(0)
        elif line.strip() == _AC_TEMPLATE:
            line = indent + acceptance
        filled.append(line)
    return "\n".join(filled) + "\n"


def list_call_filters(raw):
    """(options text, --jq filter) of every `gh issue list` call in the fenced blocks of `raw`; the
    filter is unquoted as sh unquotes it."""
    found = []
    for _, inner in fenced_blocks(raw):
        for match in _LIST_CALL.finditer(inner):
            if match.group("single") is not None:
                jq_filter = match.group("single")
            else:
                jq_filter = re.sub(r"\\([$`\"\\\n])", r"\1", match.group("double"))
            found.append((" ".join(match.group("options").split()), jq_filter))
    return found


class ScopeRun(NamedTuple):
    returncode: int
    stdout: str
    stderr: str
    body: str


@pytest.fixture
def scope_block(scope_raw):
    """The inner text of the first fenced bash block of manage-tickets' scope section."""
    blocks = [inner for info, inner in fenced_blocks(scope_raw) if info == "bash"]
    assert blocks, "the scope operation carries no fenced bash block"
    return blocks[0]


@pytest.fixture
def run_scope(tmp_path, scope_block):
    """Run the filled scope block `runs` times against a fake gh holding one open feedback issue whose
    body is `original`; `sections` is (What to build text, acceptance criterion line, Demo text).
    Returns one ScopeRun per run, its `body` the issue body after that run."""

    def run(original, sections, kind="discovered", runs=1):
        what_to_build, acceptance, demo = sections
        bin_dir = tmp_path / "bin"
        home = tmp_path / "home"
        scratch = tmp_path / "tmp"
        work = tmp_path / "work"
        for folder in (bin_dir, home, scratch, work):
            folder.mkdir(exist_ok=True)
        state = tmp_path / "issue.json"
        state.write_text(
            json.dumps(
                {
                    "number": ISSUE_NUMBER,
                    "title": "implement: a feedback issue needs no new ticket",
                    "state": "OPEN",
                    "body": original,
                    "labels": [
                        {"id": "LA_kwDOfeedback", "name": "epf3:feedback", "description": "", "color": "ededed"}
                    ],
                }
            ),
            encoding="utf-8",
        )
        gh = bin_dir / "gh"
        gh.write_text(
            "#!/bin/sh\nexec " + shlex.quote(sys.executable) + " " + shlex.quote(str(FAKE_GH)) + ' "$@"\n',
            encoding="utf-8",
        )
        gh.chmod(0o755)
        script = tmp_path / "scope.sh"
        script.write_text(fill_scope_block(scope_block, kind, what_to_build, acceptance, demo), encoding="utf-8")
        env = {
            **os.environ,
            "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
            "FAKE_GH_STATE": str(state),
            "HOME": str(home),
            "TMPDIR": str(scratch),
        }
        results = []
        for _ in range(runs):
            done = subprocess.run(
                ["bash", str(script)],
                cwd=str(work),
                env=env,
                capture_output=True,
                check=False,
                timeout=SUBPROCESS_TIMEOUT_S,
            )
            results.append(
                ScopeRun(
                    done.returncode,
                    done.stdout.decode("utf-8", "replace"),
                    done.stderr.decode("utf-8", "replace"),
                    json.loads(state.read_text(encoding="utf-8"))["body"],
                )
            )
        return results

    return run


@pytest.fixture
def duplicate_search_filter():
    """The --jq filter of skill-feedback's duplicate search, the `gh issue list` call reading
    number,title,body in "4. Find a duplicate"; `<piece>` is left for the test to fill."""
    raw = read_section(_text(SKILL_FEEDBACK_SKILL), DUPLICATE_HEADING)
    found = [jq_filter for options, jq_filter in list_call_filters(raw) if "number,title,body" in options]
    assert found, "skill-feedback's Find a duplicate has no gh issue list call reading number,title,body with --jq"
    return found[0]


@pytest.fixture
def sweep_filter():
    """The --jq filter of manage-tickets' sweep, the `gh issue list` call reading createdAt,body."""
    raw = read_section(_text(MANAGE_TICKETS_SKILL), SWEEP_HEADING)
    found = [jq_filter for options, jq_filter in list_call_filters(raw) if "createdAt,body" in options]
    assert found, "manage-tickets' sweep has no gh issue list call reading createdAt,body with --jq"
    return found[0]


@pytest.fixture
def slicing_units():
    """Units of to-tickets' "Slicing" section (reopened round 2026-12-09)."""
    return units(read_section(_text(TO_TICKETS_SKILL), SLICING_HEADING))


@pytest.fixture
def slicing_sentences(slicing_units):
    """Sentences of each unit of to-tickets' "Slicing"."""
    return [sentence for unit in slicing_units for sentence in sentences(unit)]


@pytest.fixture
def epic_ticket_lines():
    """The "- <KEY-nn> ..." ticket lines of the markdown block in to-tickets' "The epic", in order."""
    raw = read_section(_text(TO_TICKETS_SKILL), EPIC_HEADING)
    blocks = [inner for info, inner in fenced_blocks(raw) if info == "markdown"]
    assert blocks, "to-tickets' The epic carries no fenced markdown block"
    return [line.strip() for line in blocks[0].splitlines() if _EPIC_TICKET_LINE.match(line)]


@pytest.fixture
def publish_rows():
    """Ground cell (bold removed, lower case) to Passes-when cell, of to-tickets' "Before it publishes"
    table."""
    raw = read_section(_text(TO_TICKETS_SKILL), BEFORE_PUBLISH_HEADING)
    rows = {}
    for unit in units(raw):
        if unit.startswith("|"):
            found = cells(unit)
            if len(found) >= 2:
                rows[found[0].replace("*", "").strip().lower()] = found[1]
    return rows


@pytest.fixture
def amend_sentences(manage_tickets_units):
    """Sentences of the prose units of manage-tickets' "amend `<spec>`", fenced blocks left out."""
    return [
        sentence
        for unit in manage_tickets_units(AMEND_HEADING)
        if not unit.startswith(("```", "~~~"))
        for sentence in sentences(unit)
    ]


@pytest.fixture
def amend_link_helper():
    """The `link` shell function of the bash block in manage-tickets' "amend `<spec>`"."""
    raw = read_section(_text(MANAGE_TICKETS_SKILL), AMEND_HEADING)
    found = [
        match.group(0)
        for info, inner in fenced_blocks(raw)
        if info == "bash"
        for match in re.finditer(r"^link\(\) \{.*?\}$", inner, re.DOTALL | re.MULTILINE)
    ]
    assert found, "amend's bash block defines no link() helper"
    return found[0]


@pytest.fixture
def run_jq():
    """Run `jq_filter` with `jq -r` over the JSON of `issues`, as gh's --jq runs over a list."""

    def run(jq_filter, issues):
        return subprocess.run(
            ["jq", "-r", jq_filter],
            input=json.dumps(issues),
            capture_output=True,
            encoding="utf-8",
            check=False,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run
