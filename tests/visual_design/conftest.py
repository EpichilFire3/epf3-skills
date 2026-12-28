"""Reading the instructions behind the visual profile, its defaults, the implementer's visual audit
and the visual design upstream of it.

Spec frontend-visual-suite, Behaviour 1 to 8 and Failure 1 and 9; ticket FVS-02. Every seam is
Markdown read as instructions by an agent:

- skills/implement/worker.md: section "Process", the numbered steps with the bold titles
  "Load the profiles." and "Verify."; sections "Ledger" and "Report".
- agents/implementer.md: sections "Read first", "Statuses" and "Report".
- skills/implement/profiles/frontend-visual.md, the visual profile. Its rules are the numbered or
  bulleted items at the left margin under its "##" sections.
- skills/implement/profiles/frontend-visual-defaults.md, the default token values.
- skills/implement/profiles/frontend.md: section "Components and the design system" holds the token
  rule; its other sections hold the other rules.
- skills/brainstorm/SKILL.md: sections "Coverage sweep", "Visual options", "Auto mode", "The ledger"
  and "Handoff".
- skills/to-spec/SKILL.md: sections "Process" and "The spec", the template.
- skills/to-tickets/SKILL.md: section "Slicing".

The section, unit and sentence readers are tests/parallel_full_run/conftest.py's and the numbered-step
reader is tests/author_reuse/conftest.py's, each loaded by path. A section runs from its heading to
the next heading of the same or a higher level. A unit is one prose paragraph, one heading, one list
item, one table row or one fenced block, made plain: backticks and bold markers removed, whitespace
collapsed. Patterns match case-insensitively.
"""

import importlib.util
import re
from pathlib import Path

import pytest


def _load(folder, name):
    """The conftest of tests/<folder>, loaded by path under the module name `name`."""
    path = Path(__file__).resolve().parents[1] / folder / "conftest.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = _load("parallel_full_run", "visual_design_markdown_reader")
_steps = _load("author_reuse", "visual_design_step_reader")

unit_matches = reader.unit_matches

REPO = reader.REPO
PROFILES = REPO / "skills" / "implement" / "profiles"
WORKER = REPO / "skills" / "implement" / "worker.md"
IMPLEMENTER = REPO / "agents" / "implementer.md"
VISUAL_PROFILE = PROFILES / "frontend-visual.md"
VISUAL_DEFAULTS = PROFILES / "frontend-visual-defaults.md"
FRONTEND_PROFILE = PROFILES / "frontend.md"
BRAINSTORM = REPO / "skills" / "brainstorm" / "SKILL.md"
TO_SPEC = REPO / "skills" / "to-spec" / "SKILL.md"
TO_TICKETS = REPO / "skills" / "to-tickets" / "SKILL.md"

TOKEN_RULE_SECTION = "Components and the design system"

# A sentence that negates, skips or leaves out what it names.
NEGATION = r"\b(not|never|no|none|nor|without|skips?|skipped|omit\w*|absent|leaves? out|left out)\b|n't\b"

_TOP_ITEM = re.compile(r"^(\d+\.|[-*])\s+")
_LEVEL_TWO = re.compile(r"^##\s")
_VISUAL_DESIGN_HEADING = re.compile(r"^\s*##\s+Visual design\s*$", re.IGNORECASE)
_TOP_HEADING = re.compile(r"^\s*#{1,2}\s")


def _text(path):
    return path.read_text(encoding="utf-8")


def plain(text):
    """`text` with backticks and bold markers removed and whitespace collapsed."""
    return " ".join(text.replace("`", "").replace("**", "").split())


def plain_units(raw):
    return [plain(unit) for unit in reader.units(raw)]


def sentences_of(found):
    return [sentence for unit in found for sentence in reader.sentences(unit)]


def _after_first_level_two(text):
    """The text from the first level-2 heading outside a fence to the end."""
    lines = text.splitlines()
    fenced = reader._fence_flags(lines)
    starts = [index for index, line in enumerate(lines) if _LEVEL_TWO.match(line) and not fenced[index]]
    return "\n".join(lines[starts[0] :]) if starts else ""


def top_level_items(raw):
    """The numbered or bulleted items that start at the left margin of `raw`, each with its indented
    or wrapped continuation lines, made plain. An item ends at the next such item, at a heading, or at
    a line at the left margin after a blank line. Fenced lines are left out."""
    lines = raw.splitlines()
    fenced = reader._fence_flags(lines)
    items = []
    current = []
    after_blank = False
    for line, is_fenced in zip(lines, fenced):
        if is_fenced:
            continue
        if not line.strip():
            after_blank = True
            continue
        starts_item = bool(_TOP_ITEM.match(line))
        ends_item = bool(reader._HEADING.match(line)) or (after_blank and not line[0].isspace())
        if current and (starts_item or ends_item):
            items.append(plain(" ".join(current)))
            current = []
        if starts_item:
            current = [line]
        elif current:
            current.append(line)
        after_blank = False
    if current:
        items.append(plain(" ".join(current)))
    return items


def names_in_order(text, patterns):
    """True when every pattern matches `text` and their first matches come in the order given."""
    found = [re.search(pattern, text, re.IGNORECASE) for pattern in patterns]
    starts = [match.start() for match in found if match]
    return len(starts) == len(patterns) and starts == sorted(starts)


def visual_design_block(text):
    """The lines under a `## Visual design` heading line (fenced or not) up to the next level-1 or
    level-2 heading line, fence markers left out; "" when there is no such heading."""
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if _VISUAL_DESIGN_HEADING.match(line)]
    if not starts:
        return ""
    rest = lines[starts[0] + 1 :]
    ends = [index for index, line in enumerate(rest) if _TOP_HEADING.match(line)]
    body = rest[: ends[0]] if ends else rest
    return "\n".join(line for line in body if not reader._FENCE.match(line))


@pytest.fixture
def matching():
    """The units matching every pattern, case-insensitive."""

    def found(units, *patterns):
        return [unit for unit in units if all(re.search(p, unit, re.IGNORECASE) for p in patterns)]

    return found


@pytest.fixture
def unexcused():
    """The sentences of the given units matching every pattern and not negating it."""

    def found(units, *patterns):
        return [
            sentence
            for sentence in sentences_of(units)
            if all(re.search(p, sentence, re.IGNORECASE) for p in patterns)
            and not re.search(NEGATION, sentence, re.IGNORECASE)
        ]

    return found


@pytest.fixture
def sentences_in():
    """The sentences of every given unit."""
    return sentences_of


@pytest.fixture
def negation():
    """The pattern of a sentence that negates, skips or leaves out what it names."""
    return NEGATION


@pytest.fixture
def in_order():
    return names_in_order


@pytest.fixture
def worker_process_raw():
    return reader.read_section(_text(WORKER), "process")


@pytest.fixture
def load_step_text(worker_process_raw):
    """The plain text of the worker's step "Load the profiles."."""
    return plain(_steps.step_raw(worker_process_raw, "Load the profiles"))


@pytest.fixture
def load_step_sentences(load_step_text):
    return reader.sentences(load_step_text)


@pytest.fixture
def verify_step_units(worker_process_raw):
    """The plain units of the worker's step "Verify."."""
    return plain_units(_steps.step_raw(worker_process_raw, "Verify"))


@pytest.fixture
def worker_ledger_units():
    return plain_units(reader.read_section(_text(WORKER), "ledger"))


@pytest.fixture
def implementer_section_units():
    """The plain units of one section of the implementer's system prompt."""

    def found(title):
        return plain_units(reader.read_section(_text(IMPLEMENTER), title))

    return found


@pytest.fixture
def implementer_section_sentences(implementer_section_units):
    """The sentences of one section of the implementer's system prompt."""

    def found(title):
        return sentences_of(implementer_section_units(title))

    return found


@pytest.fixture
def audit_units(verify_step_units, implementer_section_units):
    """The plain units of the worker's Verify step and Report section and the implementer's Statuses
    and Report sections, where the audit is run and reported."""
    worker_report = plain_units(reader.read_section(_text(WORKER), "report"))
    return (
        verify_step_units
        + worker_report
        + implementer_section_units("statuses")
        + implementer_section_units("report")
    )


@pytest.fixture
def visual_profile_units():
    """The plain units of the whole visual profile."""
    return plain_units(_text(VISUAL_PROFILE))


@pytest.fixture
def motion_guide_units():
    """The plain units of the motion guide beside the visual profile."""
    return plain_units(_text(PROFILES / "motion.md"))


@pytest.fixture
def visual_profile_rules():
    """The visual profile's rules: the left-margin list items under its "##" sections."""
    return top_level_items(_after_first_level_two(_text(VISUAL_PROFILE)))


@pytest.fixture
def defaults_text():
    """The plain text of the whole visual defaults file."""
    return plain(_text(VISUAL_DEFAULTS))


@pytest.fixture
def defaults_units():
    return plain_units(_text(VISUAL_DEFAULTS))


@pytest.fixture
def frontend_token_units():
    """The plain units of the frontend profile's "Components and the design system" section."""
    return plain_units(reader.read_section(_text(FRONTEND_PROFILE), TOKEN_RULE_SECTION))


@pytest.fixture
def frontend_rules_outside_token_section():
    """The frontend profile's left-margin list items outside "Components and the design system"."""
    text = _text(FRONTEND_PROFILE)
    section = reader.read_section(text, TOKEN_RULE_SECTION)
    return top_level_items(text.replace(section, ""))


@pytest.fixture
def brainstorm_units():
    """The plain units of the named sections of brainstorm's SKILL.md, in the order given."""

    def found(*titles):
        text = _text(BRAINSTORM)
        return [unit for title in titles for unit in plain_units(reader.read_section(text, title))]

    return found


@pytest.fixture
def to_spec_lines():
    """Every line of to-spec's SKILL.md, fenced or not."""
    return _text(TO_SPEC).splitlines()


@pytest.fixture
def to_spec_units():
    """The plain units of the whole of to-spec's SKILL.md."""
    return plain_units(_text(TO_SPEC))


@pytest.fixture
def spec_visual_design_units():
    """The plain units under the template's `## Visual design` heading, and the units of to-spec's
    Process section that name the Visual design section."""
    text = _text(TO_SPEC)
    block = plain_units(visual_design_block(text))
    process = plain_units(reader.read_section(text, "process"))
    named = [unit for unit in process if re.search(r"\bVisual design\b", unit, re.IGNORECASE)]
    return block + named


@pytest.fixture
def foundation_units():
    """The plain units of to-tickets' "Slicing" section that name the foundation."""
    found = plain_units(reader.read_section(_text(TO_TICKETS), "slicing"))
    return [unit for unit in found if re.search(r"\bfoundation\b", unit, re.IGNORECASE)]
