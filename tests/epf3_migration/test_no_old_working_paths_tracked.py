"""No tracked file names a working folder at its old top-level path, but the migration's table.

Expected values come from spec epf3-root, Behaviour 4 ("Every skill, agent prompt, hook and script
that names a working path names it under the working root. After the change no tracked file names a
working folder at its old top-level path, except the migration's old-to-new table"), Behaviour 35
("nothing reads the old paths"), the technical constraint that the rename covers tests that name
working paths, and ticket ER-04 criterion 2 (a search of tracked files finds old top-level working
folder paths only in the migration's old-to-new table).

Seam: the tracked files of this checkout (`git ls-files`), read as text. An old path is a dotted
Behaviour 1 name followed by `/`, at a token's start or after `./` (not after a word character, a
dot, a hyphen or another `<segment>/`, which makes the path nested, not top-level), and not
preceded by `~/`, `HOME/` or `HOME}/`, the home folder that keeps files that do not move (ledger,
Rulings). The table is the module-level assignment to OLD_TO_NEW in
skills/sync-skills/migrate.py, found by ast; its lines are the one exception. Binary files are
left out. The search is split by area so a failure names where the old paths are.
"""

import ast
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MIGRATE_REL = "skills/sync-skills/migrate.py"

NAMES = [
    "brainstorm",
    "research",
    "experiment",
    "recon",
    "spec",
    "implement",
    "implement-tests",
    "run-tests",
    "wizard",
    "devops",
    "ship",
    "diagnose",
    "dispatch",
    "oneshot",
]

OLD_PATH = re.compile(
    r"(?<![\w.-])\.(?:" + "|".join(re.escape(name) for name in sorted(NAMES, key=len, reverse=True)) + r")/"
)
HOME_PREFIXES = ("~/", "HOME/", "HOME}/")

AREAS = ["skills", "agents", "docs", "tests", "top_level", "other"]


def _area(rel):
    first = rel.split("/", 1)[0]
    if "/" not in rel:
        return "top_level"
    return first if first in ("skills", "agents", "docs", "tests") else "other"


def _tracked():
    listing = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z"], check=True, capture_output=True, timeout=60
    ).stdout.decode("utf-8")
    return [rel for rel in listing.split("\0") if rel]


def _table_lines():
    """The line numbers of the module-level assignment to OLD_TO_NEW in migrate.py."""
    tree = ast.parse((REPO / MIGRATE_REL).read_text(encoding="utf-8"), filename=MIGRATE_REL)
    lines = set()
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
        if any(isinstance(target, ast.Name) and target.id == "OLD_TO_NEW" for target in targets):
            lines.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    return lines


def _text(path):
    """The file's text, or None for a link, a missing file or one that is not UTF-8 text."""
    if path.is_symlink() or not path.is_file():
        return None
    data = path.read_bytes()
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _top_level(prefix):
    """True when the text before a match leaves it at the top level: at a token's start, or after `./`.

    A match after any other `<segment>/` (`src/` + a dotted name) is a nested path, not a top-level one.
    """
    if not prefix.endswith("/"):
        return True
    if not prefix.endswith("./"):
        return False
    before = prefix[:-2]
    return not before or before[-1] not in "./-_" and not before[-1].isalnum()


def _hits(rel, table):
    text = _text(REPO / rel)
    if text is None:
        return []
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if rel == MIGRATE_REL and number in table:
            continue
        for match in OLD_PATH.finditer(line):
            prefix = line[: match.start()]
            if not prefix.endswith(HOME_PREFIXES) and _top_level(prefix):
                found.append(f"{rel}:{number}: {line.strip()[:160]}")
    return found


@pytest.mark.parametrize("area", AREAS, ids=AREAS)
def test_tracked_files_name_no_old_working_path(area):
    table = _table_lines()

    # .gitignore's old unmarked blocks are the migration's to rewrite, in each repo, when sync runs
    # there (spec rule 33), so this repo's .gitignore is checked after its sync, not here.
    hits = [
        hit
        for rel in _tracked()
        if _area(rel) == area and rel != ".gitignore"
        for hit in _hits(rel, table)
    ]

    assert hits == [], "old top-level working paths in tracked files:\n" + "\n".join(hits)
