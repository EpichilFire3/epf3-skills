"""Harness for the cleanup policy: worktrees, working files and the texts that cite the policy.

Ticket #178 (spec epf3-root, ER-02): Behaviour 9 to 12, 20 to 29 and Failure 38 to 40. Two kinds
of seam (ledger, Bundle):

- the session-start sweep, skills/setup-skills/hooks/sweep.py, loaded by path with importlib and
  called as sweep(start, ...) and list_leftovers(start, ...) on a temporary main checkout with
  linked worktrees under `.worktrees/` and a bare `origin`;
- Markdown read as instructions by an agent (the cleanup policy, ship, diagnose, devops,
  experiment, research), through the reader in tests/parallel_full_run/conftest.py, loaded by path
  as tests/ship_resume/conftest.py does. A unit is one prose paragraph, one heading, one list item,
  one table row or one fenced block, whitespace collapsed.

Isolation: HOME, XDG_STATE_HOME, XDG_CONFIG_HOME and TMPDIR point into tmp_path, and the process
table is an empty directory passed as proc_root, so no live session is inside any worktree.

Idle: a worktree made "idle" has its commit dated 2001-01-01 and every file under it, and under its
admin folder, set to that time; a worktree made now is not idle. No test reads the clock.
"""

import ast
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

import pytest

_READER_PATH = Path(__file__).resolve().parents[1] / "parallel_full_run" / "conftest.py"
_reader_spec = importlib.util.spec_from_file_location("cleanup_policy_markdown_reader", _READER_PATH)
reader = importlib.util.module_from_spec(_reader_spec)
_reader_spec.loader.exec_module(reader)

read_section = reader.read_section
units = reader.units
sentences = reader.sentences
any_unit_matches = reader.any_unit_matches

REPO = reader.REPO
SKILLS = REPO / "skills"
SWEEP_PATH = SKILLS / "setup-skills" / "hooks" / "sweep.py"
SESSION_BRIEF_PATH = SKILLS / "setup-skills" / "hooks" / "session-brief.py"
POLICY_PATH = SKILLS / "setup-skills" / "cleanup-policy.md"
SHIP_SKILL = SKILLS / "ship" / "SKILL.md"
SHIP_RESUME = SKILLS / "ship" / "resume.md"
SHIP_REVIEWER_PROMPT = SKILLS / "ship" / "reviewer-prompt.md"
SHIP_MOVED_TARGET = SKILLS / "ship" / "moved-target.md"
UNSLOP_CODE = SKILLS / "implement" / "unslop-code.md"
DIAGNOSE_SKILL = SKILLS / "diagnose" / "SKILL.md"
DEVOPS_SKILL = SKILLS / "devops" / "SKILL.md"
DEVOPS_RELEASE = SKILLS / "devops" / "release.md"
DEVOPS_KUBERNETES = SKILLS / "devops" / "kubernetes.md"
EXPERIMENT_SKILL = SKILLS / "experiment" / "SKILL.md"
RESEARCH_SKILL = SKILLS / "research" / "SKILL.md"
CONTEXT_DOC = REPO / "docs" / "CONTEXT.md"

# The worktree root stays at the top level as `.worktrees/` (spec epf3-root, Rejected options).
WORKTREE_ROOT = ".worktrees"
# The ship working folder under the working root (spec epf3-root, Behaviour 1).
SHIP_FOLDER = ".epf3/ship"

OLD_TIME = 978307200  # 2001-01-01T00:00:00Z
OLD_DATE = "2001-01-01T00:00:00+0000"
BUDGET_FACTOR = 50
SUBPROCESS_TIMEOUT_S = 60

GIT = (
    "git",
    "-c",
    "user.name=epf3 test",
    "-c",
    "user.email=epf3-test@example.invalid",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "init.defaultBranch=main",
)

# Ship's steps, by the line opening each and the line opening the step after it (ledger, Bundle).
SHIP_STEPS = {
    6: (r"6\.\s+\*\*Review\.\*\*", r"7\.\s"),
    11: (r"11\.\s+\*\*Hand over\.\*\*", r"12\.\s"),
    12: (r"12\.\s+\*\*Merge on the gate, or stop\.\*\*", r"13\.\s"),
    13: (r"13\.\s+\*\*After the merge", r"14\.\s+\*\*Report\.\*\*"),
}

_FENCE_OPEN = re.compile(r"^\s*(`{3,}|~{3,})\s*([^\s`]*)")


def _text(path):
    return path.read_text(encoding="utf-8")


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


def fenced_lines(raw):
    """The lines inside the fenced blocks of `raw`, whitespace collapsed."""
    return [" ".join(line.split()) for _, inner in fenced_blocks(raw) for line in inner.splitlines() if line.strip()]


def ship_step_raw(number):
    """Raw text of ship's step `number`, from its opening line up to the next step's."""
    opener, closer = SHIP_STEPS[number]
    lines = _text(SHIP_SKILL).splitlines()
    fenced = reader._fence_flags(lines)
    start = next(
        (i for i, line in enumerate(lines) if not fenced[i] and re.match(opener, line.lstrip())),
        None,
    )
    if start is None:
        return ""
    end = next(
        (i for i in range(start + 1, len(lines)) if not fenced[i] and re.match(closer, lines[i].lstrip())),
        len(lines),
    )
    return "\n".join(lines[start:end])


def bold_paragraph_raw(section_raw, title):
    """Raw text from the line opening with the bold `title` up to the next bold paragraph or heading."""
    lines = section_raw.splitlines()
    fenced = reader._fence_flags(lines)
    start = next(
        (i for i, line in enumerate(lines) if not fenced[i] and line.strip().startswith(title)),
        None,
    )
    if start is None:
        return ""
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if not fenced[i] and (reader._HEADING.match(lines[i]) or lines[i].strip().startswith("**"))
        ),
        len(lines),
    )
    return "\n".join(lines[start:end])


def module_docstring(path):
    return ast.get_docstring(ast.parse(_text(path))) or ""


def _git(*args, cwd=None, date=None):
    env = dict(os.environ)
    if date is not None:
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
    return subprocess.run(
        [*GIT, *args],
        cwd=None if cwd is None else str(cwd),
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=SUBPROCESS_TIMEOUT_S,
    ).stdout.strip()


def _age(top):
    """Set every entry under `top`, and `top`, to OLD_TIME, links not followed."""
    for dirpath, dirnames, filenames in os.walk(top, topdown=False):
        for name in filenames + dirnames:
            os.utime(os.path.join(dirpath, name), (OLD_TIME, OLD_TIME), follow_symlinks=False)
    os.utime(top, (OLD_TIME, OLD_TIME))


class Repo:
    """A main checkout with a bare `origin`, and the linked worktrees a test adds under .worktrees/."""

    def __init__(self, root, origin):
        self.root = root
        self.origin = origin

    def git(self, *args, cwd=None, date=None):
        return _git("-C", str(self.root if cwd is None else cwd), *args, date=date)

    def worktree(self, branch, merged=False, idle=False, change=None, locked=False):
        """Add a linked worktree on a new `branch` at .worktrees/<branch> with one commit of its own,
        pushed to origin. `merged` merges it into main with a merge commit; `change` is None,
        "tracked" (a tracked file edited), "untracked" (a new file not ignored) or "ignored" (a new
        *.log file); `locked` runs `git worktree lock`; `idle` dates the commit and every file 2001."""
        path = self.root / WORKTREE_ROOT / branch
        self.git("worktree", "add", "-q", "-b", branch, str(path), "main")
        work = path / (branch.replace("/", "-") + ".txt")
        work.write_text(branch + "\n", encoding="utf-8")
        self.git("add", work.name, cwd=path)
        self.git("commit", "-q", "-m", "work on " + branch, cwd=path, date=OLD_DATE if idle else None)
        self.git("push", "-q", "origin", branch)
        if merged:
            self.git("merge", "-q", "--no-ff", "-m", "Merge " + branch, branch)
        if change == "tracked":
            work.write_text(branch + "\na tracked change that makes the file longer\n", encoding="utf-8")
        elif change == "untracked":
            (path / "notes.txt").write_text("not committed, not ignored\n", encoding="utf-8")
        elif change == "ignored":
            (path / "build.log").write_text("ignored by the committed .gitignore\n", encoding="utf-8")
        if locked:
            self.git("worktree", "lock", str(path))
        if idle:
            _age(path)
            _age(self.git("rev-parse", "--absolute-git-dir", cwd=path))
        return path.resolve()

    def registered(self):
        """The paths of every worktree git lists, the main checkout included."""
        listing = self.git("worktree", "list", "--porcelain")
        return {
            Path(line[len("worktree ") :]).resolve()
            for line in listing.splitlines()
            if line.startswith("worktree ")
        }

    def has_local_branch(self, branch):
        done = subprocess.run(
            [*GIT, "-C", str(self.root), "show-ref", "--verify", "--quiet", "refs/heads/" + branch],
            capture_output=True,
            check=False,
            timeout=SUBPROCESS_TIMEOUT_S,
        )
        return done.returncode == 0

    def remote_branches(self):
        listing = self.git("ls-remote", "--heads", "origin")
        return {line.split("refs/heads/", 1)[1] for line in listing.splitlines() if "refs/heads/" in line}

    def empty_folders_under_worktree_root(self):
        """The folders strictly under .worktrees/ that hold nothing, relative to the main checkout."""
        top = self.root / WORKTREE_ROOT
        if not top.is_dir():
            return []
        return sorted(
            str(Path(dirpath).relative_to(self.root))
            for dirpath, dirnames, filenames in os.walk(top)
            if Path(dirpath) != top and not dirnames and not filenames
        )


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    """HOME, state, config and scratch roots inside tmp_path; git reads no user or system config."""
    for name in ("home", "state", "config", "tmp"):
        (tmp_path / name).mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "CLAUDE_PROJECT_DIR",
        "CLAUDE_PID",
        "CLAUDE_CODE_SESSION_ID",
        "EPF3_HOOKS",
    ):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


@pytest.fixture
def repo(isolated_env):
    """A main checkout on main (README and a committed .gitignore ignoring *.log), with a bare origin."""
    root = isolated_env / "repo"
    origin = isolated_env / "origin.git"
    _git("init", "-q", "-b", "main", str(root))
    (root / "README.md").write_text("start\n", encoding="utf-8")
    (root / ".gitignore").write_text("*.log\n", encoding="utf-8")
    _git("-C", str(root), "add", "README.md", ".gitignore")
    _git("-C", str(root), "commit", "-q", "-m", "start")
    _git("init", "-q", "--bare", "-b", "main", str(origin))
    _git("-C", str(root), "remote", "add", "origin", str(origin))
    _git("-C", str(root), "push", "-q", "origin", "main")
    return Repo(root.resolve(), origin)


@pytest.fixture
def proc_root(isolated_env):
    """An empty process table: no live session anywhere."""
    path = isolated_env / "proc"
    path.mkdir()
    return path


@pytest.fixture
def sweep_module(isolated_env, monkeypatch):
    """sweep.py loaded by its path, its deadlines raised BUDGET_FACTOR times (ledger, Ruling 3)."""
    spec = importlib.util.spec_from_file_location("epf3_cleanup_policy_sweep", SWEEP_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "BUDGET", module.BUDGET * BUDGET_FACTOR)
    monkeypatch.setattr(module, "LEFTOVER_BUDGET", module.LEFTOVER_BUDGET * BUDGET_FACTOR)
    return module


@pytest.fixture
def run_sweep(sweep_module, repo, proc_root):
    """The session-start sweep of the temporary repo, main-only, with no live session."""

    def run():
        return sweep_module.sweep(str(repo.root), proc_root=str(proc_root), main_only=True)

    return run


@pytest.fixture
def run_leftovers(sweep_module, repo, proc_root):
    """The leftover report of the temporary repo, main-only, with no live session."""

    def run():
        return sweep_module.list_leftovers(str(repo.root), main_only=True, proc_root=str(proc_root))

    return run


@pytest.fixture
def unit_matches():
    """True when one of the given units matches every pattern, case-insensitive by default."""
    return any_unit_matches


@pytest.fixture
def policy_units():
    """The units of the whole cleanup policy."""
    return units(_text(POLICY_PATH))


@pytest.fixture
def ship_step():
    """Raw text of ship's step 6, 11, 12 or 13."""
    return ship_step_raw


@pytest.fixture
def ship_text():
    return _text(SHIP_SKILL)


@pytest.fixture
def ship_folder_fence():
    """The one bash fence of ship's `## Ledger` paragraph "Where ship files go.", which defines SHIP."""
    paragraph = bold_paragraph_raw(read_section(_text(SHIP_SKILL), "ledger"), "**Where ship files go.**")
    blocks = [inner for info, inner in fenced_blocks(paragraph) if info == "bash"]
    assert blocks, "ship's Where ship files go. paragraph carries no bash fence"
    return blocks[0]


@pytest.fixture
def ship_after_merge_fence():
    """The one bash fence of ship's step 13 (`13. **After the merge**` up to `14. **Report.**`)."""
    blocks = [inner for info, inner in fenced_blocks(ship_step_raw(13)) if info == "bash"]
    assert blocks, "ship's step 13 carries no bash fence"
    return blocks[0]


@pytest.fixture
def run_bash(isolated_env):
    """Run `script` under bash from `cwd`; the completed process, text."""

    def run(script, cwd):
        path = isolated_env / "script.sh"
        path.write_text(script, encoding="utf-8")
        return subprocess.run(
            ["bash", str(path)],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            check=False,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


@pytest.fixture
def instruction_raw():
    """Raw text of one instruction seam by its name in the ship-files tests."""
    seams = {
        "step_6_review": lambda: ship_step_raw(6),
        "step_11_hand_over": lambda: ship_step_raw(11),
        "step_12_merge": lambda: ship_step_raw(12),
        "step_13_after_merge": lambda: ship_step_raw(13),
        "reviewer_prompt": lambda: _text(SHIP_REVIEWER_PROMPT),
        "moved_target": lambda: _text(SHIP_MOVED_TARGET),
        "unslop_code_range": lambda: read_section(_text(UNSLOP_CODE), "One command over the range"),
        "resume": lambda: _text(SHIP_RESUME),
    }

    def raw(name):
        return seams[name]()

    return raw


@pytest.fixture
def fenced_lines_of():
    """The lines inside the fenced blocks of raw text, whitespace collapsed."""
    return fenced_lines


@pytest.fixture
def prose_sentences_of():
    """The sentences of the prose units of raw text, fenced blocks left out."""

    def of(raw):
        return [
            sentence
            for unit in units(raw)
            if not unit.startswith(("```", "~~~"))
            for sentence in sentences(unit)
        ]

    return of


@pytest.fixture
def diagnose_text():
    return _text(DIAGNOSE_SKILL)


@pytest.fixture
def diagnose_rename_units(diagnose_text):
    """Units of diagnose's `## Ledger` section and of its Process step 5."""
    process = units(read_section(diagnose_text, "process"))
    start = next((i for i, unit in enumerate(process) if re.match(r"5\.\s", unit)), None)
    end = (
        next((i for i in range(start + 1, len(process)) if re.match(r"6\.\s", process[i])), len(process))
        if start is not None
        else 0
    )
    step_5 = process[start:end] if start is not None else []
    return units(read_section(diagnose_text, "ledger")) + step_5


@pytest.fixture
def devops_ledger_raw():
    return read_section(_text(DEVOPS_SKILL), "ledger")


@pytest.fixture
def devops_release_text():
    return _text(DEVOPS_RELEASE)


@pytest.fixture
def kubernetes_snapshot_raw():
    return read_section(_text(DEVOPS_KUBERNETES), "Snapshot before a prod change")


@pytest.fixture
def experiment_record_units():
    return units(read_section(_text(EXPERIMENT_SKILL), "record"))


@pytest.fixture
def research_units():
    return units(_text(RESEARCH_SKILL))


@pytest.fixture
def main_checkout():
    """The main checkout of the repo under test, by git's common dir."""
    common = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
        check=True,
        timeout=SUBPROCESS_TIMEOUT_S,
    ).stdout.strip()
    return Path(common).parent


@pytest.fixture
def leftover_entry_sentences():
    """Sentences of the `**Leftover worktree.**` entry under docs/CONTEXT.md's `## Machine`."""
    found = [unit for unit in units(read_section(_text(CONTEXT_DOC), "machine")) if unit.startswith("**Leftover worktree.**")]
    return sentences(found[0]) if found else []


@pytest.fixture
def session_brief_sentences():
    return sentences(module_docstring(SESSION_BRIEF_PATH))


@pytest.fixture
def remove_folder():
    """Delete a folder a test built, as a user would by hand."""
    return shutil.rmtree
