"""Harness for the move of the working folders under the working root, and the migration.

Spec epf3-root, Behaviour 1, 3, 4, 30 to 35a and Failure 36, 37, 42, 43; ticket ER-04. Seams
(ledger, Bundle):

- skills/sync-skills/migrate.py as sync runs it, `python3 migrate.py <repo> [--confirm]`, on a
  temporary repo laid out the old way. Exit status 0 migrated or already migrated, 1 refused or
  failed, 4 waiting for the user's yes with nothing changed. Its report is stdout and stderr.
- skills/recover/hooks/journal.py: `journal.py drop`, and hook mode, which writes the dispatch
  journal an unfinished dispatch is read from.
- skills/setup-skills/hooks/paths.py and session-brief.py, loaded by path.

The old layout (Bundle, Externals): each working folder of Behaviour 1 at the top of the main
checkout under its name with a leading dot, Onboard's four unmarked .gitignore blocks, the old
marked block in .git/info/exclude beside a user's own line, an agent workflow block in CLAUDE.md
and an agent-litter hook in .pre-commit-config.yaml whose folder group lists the old folders. The
tests build every old name as "." + name, so no tracked file but the migration's table names an
old path (Behaviour 4; ledger, Rulings).

Boundaries: git is real, with a bare `origin`; the tracker is fake_gh.py beside this file, first on
PATH, holding its issues in a JSON file; the process table is the real one, in which no live
session works in a temporary repo unless a test starts a process named claude there (ledger,
Rulings). HOME, XDG_STATE_HOME, XDG_CONFIG_HOME, XDG_CACHE_HOME and TMPDIR point into tmp_path.
"""

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
MIGRATE = REPO / "skills" / "sync-skills" / "migrate.py"
JOURNAL = REPO / "skills" / "recover" / "hooks" / "journal.py"
PATHS_SCRIPT = REPO / "skills" / "setup-skills" / "hooks" / "paths.py"
SESSION_BRIEF = REPO / "skills" / "setup-skills" / "hooks" / "session-brief.py"
FAKE_GH = Path(__file__).resolve().parent / "fake_gh.py"


def _load_event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from (spec
    dispatch-binding-and-test-edits, Behaviour 19 to 21), loaded by path."""
    spec = importlib.util.spec_from_file_location("epf3_migration_event_model", REPO / "tests" / "hook_event_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


event_model = _load_event_model()

SUBPROCESS_TIMEOUT_S = 300

# Behaviour 1: the working folders, one per skill, named without a leading dot.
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
# The old layout: each at the top of the main checkout as `.<name>`.
OLD = {name: "." + name for name in NAMES}
WORKING_ROOT = ".epf3"
WORKTREE_ROOT = ".worktrees"

# setup.py's markers (Bundle, Models).
EXCLUDE_START = "# >>> epf3 (setup-skills; generated, rewritten on every run)"
EXCLUDE_END = "# <<< epf3"
REGION_START = "# >>> epf3 ignore list (setup-skills; generated, rewritten on every run)"
REGION_END = "# <<< epf3 ignore list"

# Onboard's unmarked .gitignore blocks (Bundle, Externals; the lines tests/setup_skills copied from
# skills/setup-skills/SKILL.md). The working files block carried the old folders.
COMMON_WORKING_LINES = [".worktrees/", ".trail/", "graft/", ".claude/*", "!.claude/settings.json", "!.claude/rules/"]
OLD_FOLDER_LINES = [OLD[name] + "/" for name in NAMES]
TEMP_LINES = ["tmp/", "temp/", "*.tmp", "*.swp", "*.swo", "*~", "nohup.out"]
PYTHON_LINES = [
    "__pycache__/",
    "*.py[cod]",
    ".venv/",
    ".pytest_cache/",
    ".hypothesis/",
    ".ruff_cache/",
    ".mypy_cache/",
    ".coverage",
    "htmlcov/",
    "*.egg-info/",
]
NODE_LINES = ["node_modules/", "coverage/", "*.tsbuildinfo", ".eslintcache"]

USER_BEFORE = ["# repo's own", "dist/", "*.tmp"]
USER_AFTER = ["secrets.env"]

OLD_GITIGNORE_LINES = [
    *USER_BEFORE,
    "",
    "# epf3 working files",
    *OLD_FOLDER_LINES,
    *COMMON_WORKING_LINES,
    "",
    "# temp files",
    *TEMP_LINES,
    "",
    "# python caches",
    *PYTHON_LINES,
    "",
    "# node caches",
    *NODE_LINES,
    "",
    *USER_AFTER,
]

USER_EXCLUDE = [
    "# git ls-files --others --exclude-from=.git/info/exclude",
    "# Lines that start with '#' are comments.",
    "/.friction/",
]
OLD_EXCLUDE_LINES = [*USER_EXCLUDE, EXCLUDE_START, *OLD_FOLDER_LINES, ".worktrees/", EXCLUDE_END]

CLAUDE_MD_OLD = (
    "# Example repo\n"
    "\n"
    "Notes the user wrote.\n"
    "\n"
    "## Agent workflow\n"
    "\n"
    "This repo uses the epf3 skills. The session brief lists the lanes; start work through them.\n"
    "\n"
    f"- Codebase map: docs/ARCHITECTURE.md (committed) and {OLD['recon']}/index.md (derived).\n"
    "- Integration branch: main.\n"
)

# The agent-litter hook as Onboard adapted it before the move: its folder group lists the old
# folders and the worktree root; the rest of the pattern is the branch template's.
LITTER_TAIL = r"|(temp|scratch|\.planning)/|(?!(README|CHANGELOG|CLAUDE|AGENTS|CONTRIBUTING|LICENSE|SECURITY)\.md$)[^/]+\.md$)'"
OLD_LITTER_GROUP = r"\.(" + "|".join([*NAMES, "worktrees"]) + r")/"
OLD_FILES_LINE = "        files: '^(" + OLD_LITTER_GROUP + LITTER_TAIL
# Verbatim from skills/ship/hooks/pre-commit-config.yaml on the branch (Bundle, Seams AC2).
NEW_FILES_LINE = (
    r"        files: '^(\.(epf3|worktrees)/|(temp|scratch|\.planning)/|(?!(README|CHANGELOG|CLAUDE|AGENTS|"
    r"CONTRIBUTING|LICENSE|SECURITY)\.md$)[^/]+\.md$)'"
)
PRE_COMMIT_HEAD = (
    "repos:\n"
    "  - repo: local\n"
    "    hooks:\n"
    "      - id: agent-litter\n"
    "        name: agent litter\n"
    "        entry: agent litter is never committed\n"
    "        language: fail\n"
)
PRE_COMMIT_OLD = PRE_COMMIT_HEAD + OLD_FILES_LINE + "\n"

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


def _git(*args):
    return subprocess.run(
        [*GIT, *args], check=True, capture_output=True, text=True, timeout=SUBPROCESS_TIMEOUT_S
    ).stdout.strip()


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lines_text(lines):
    return "\n".join(lines) + "\n"


def output(done):
    """The report of a finished run: stdout and stderr together."""
    return done.stdout + done.stderr


def described(done):
    return f"exit {done.returncode}\nstdout:\n{done.stdout}\nstderr:\n{done.stderr}"


def tree(top):
    """{path relative to top: what is there} for everything under `top`, a top-level .git left out:
    ("link", target), ("dir",) or ("file", bytes)."""
    found = {}
    top = Path(top)
    for dirpath, dirnames, filenames in os.walk(top):
        here = Path(dirpath)
        dirnames[:] = sorted(name for name in dirnames if not (here == top and name == ".git"))
        for name in dirnames + filenames:
            path = here / name
            rel = str(path.relative_to(top))
            found[rel] = (
                ("link", os.readlink(path))
                if path.is_symlink()
                else ("dir",)
                if path.is_dir()
                else ("file", path.read_bytes())
            )
    return found


def files_under(top):
    """The sorted paths of the files and links under `top`, relative to it; [] when it is absent."""
    return sorted(rel for rel, entry in tree(top).items() if entry[0] != "dir")


class OldRepo:
    """A main checkout laid out the old way, with a bare `origin`."""

    def __init__(self, root, origin):
        self.root = root
        self.origin = origin

    def git(self, *args, cwd=None):
        return _git("-C", str(self.root if cwd is None else cwd), *args)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_bytes(self, rel, data):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def exclude(self):
        return (self.root / ".git" / "info" / "exclude").read_text(encoding="utf-8")

    def head(self):
        return self.git("rev-parse", "HEAD")

    def commits_since(self, base, ref="main"):
        listing = self.git("rev-list", "--no-merges", f"{base}..{ref}")
        return [line for line in listing.splitlines() if line]

    def message(self, commit):
        return self.git("log", "-1", "--format=%B", commit)

    def registered(self):
        listing = self.git("worktree", "list", "--porcelain")
        return {
            Path(line[len("worktree ") :]).resolve()
            for line in listing.splitlines()
            if line.startswith("worktree ")
        }

    def has_branch(self, branch):
        done = subprocess.run(
            [*GIT, "-C", str(self.root), "show-ref", "--verify", "--quiet", "refs/heads/" + branch],
            capture_output=True,
            check=False,
            timeout=SUBPROCESS_TIMEOUT_S,
        )
        return done.returncode == 0

    def state(self):
        """Everything a migration could change: the work tree, the exclude file, refs and worktrees."""
        return {
            "tree": tree(self.root),
            "exclude": self.exclude(),
            "refs": self.git("for-each-ref", "--format=%(refname) %(objectname)"),
            "worktrees": self.git("worktree", "list", "--porcelain"),
            "index": self.git("ls-files", "--stage"),
        }


class Tracker:
    """The fake gh's issues, in the JSON file the fake reads and writes."""

    def __init__(self, path):
        self.path = path
        self.save({"issues": [], "next_number": 901})

    def load(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, state):
        self.path.write_text(json.dumps(state), encoding="utf-8")

    def add(self, number, title, body, state="OPEN"):
        current = self.load()
        current["issues"].append({"number": number, "title": title, "body": body, "state": state, "labels": []})
        self.save(current)

    def issues(self):
        return self.load()["issues"]

    def body(self, number):
        return [issue["body"] for issue in self.issues() if issue["number"] == number][0]

    def filed(self):
        """The issues the code under test created: numbers from 901 up."""
        return [issue for issue in self.issues() if issue["number"] >= 901]


@pytest.fixture
def migration_env(tmp_path, monkeypatch):
    """HOME, state, config, cache and scratch roots in tmp_path; git reads no user or system
    config and commits as a test identity; the fake gh first on PATH."""
    for name in ("home", "state", "config", "cache", "tmp", "bin"):
        (tmp_path / name).mkdir()
    gh = tmp_path / "bin" / "gh"
    gh.write_text(
        "#!/bin/sh\nexec " + shlex.quote(sys.executable) + " " + shlex.quote(str(FAKE_GH)) + ' "$@"\n',
        encoding="utf-8",
    )
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path / "bin") + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.setenv("FAKE_GH_STATE", str(tmp_path / "tracker.json"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "epf3 test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "epf3-test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "epf3 test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "epf3-test@example.invalid")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_OBJECT_DIRECTORY",
        "GIT_PREFIX",
        "CLAUDE_PROJECT_DIR",
        "CLAUDE_PID",
        "CLAUDE_CODE_SESSION_ID",
        "EPF3_HOOKS",
    ):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


@pytest.fixture
def tracker(migration_env):
    """The fake gh's tracker, empty: issues the code files get numbers from 901."""
    return Tracker(migration_env / "tracker.json")


def _make_repo(base, folder):
    root = base / folder
    origin = base / (folder + "-origin.git")
    _git("init", "-q", "-b", "main", str(root))
    _git("init", "-q", "--bare", "-b", "main", str(origin))
    _git("-C", str(root), "remote", "add", "origin", str(origin))
    return OldRepo(root.resolve(), origin)


def _commit_all(repo, message):
    repo.git("add", "-A")
    repo.git("commit", "-q", "-m", message)
    repo.git("push", "-q", "origin", "main")
    repo.git("remote", "set-head", "origin", "main")


@pytest.fixture
def old_repo(migration_env, tracker):
    """A repo onboarded the old way, committed and pushed, with no working files yet: the tracked
    README.md, pyproject.toml, package.json (the stack calls for both cache blocks), the old
    .gitignore, CLAUDE.md with its agent workflow block and .pre-commit-config.yaml with the old
    agent-litter hook; the old marked block in .git/info/exclude beside the user's /.friction/."""
    repo = _make_repo(migration_env, "repo")
    repo.write("README.md", "example\n")
    repo.write("pyproject.toml", "")
    repo.write("package.json", "{}\n")
    repo.write(".gitignore", lines_text(OLD_GITIGNORE_LINES))
    repo.write("CLAUDE.md", CLAUDE_MD_OLD)
    repo.write(".pre-commit-config.yaml", PRE_COMMIT_OLD)
    _commit_all(repo, "start")
    exclude = repo.root / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    exclude.write_text(lines_text(OLD_EXCLUDE_LINES), encoding="utf-8")
    return repo


@pytest.fixture
def bare_repo(migration_env, tracker):
    """A repo with no epf3 files and no old folder: README.md on main, pushed."""
    repo = _make_repo(migration_env, "bare-repo")
    repo.write("README.md", "example\n")
    _commit_all(repo, "start")
    return repo


@pytest.fixture
def run_migration(migration_env):
    """Run migrate.py on `repo` as sync runs it, from the repo, with `flags`; the finished process."""

    def run(repo, *flags):
        return subprocess.run(
            [sys.executable, str(MIGRATE), str(repo.root), *flags],
            cwd=str(repo.root),
            capture_output=True,
            text=True,
            check=False,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


@pytest.fixture
def session_brief(migration_env):
    """skills/setup-skills/hooks/session-brief.py, loaded by path."""
    return _load(SESSION_BRIEF, "epf3_migration_session_brief")


@pytest.fixture
def paths_module(migration_env):
    """skills/setup-skills/hooks/paths.py, loaded by path."""
    return _load(PATHS_SCRIPT, "epf3_migration_paths")


class ClaudeNamed:
    """A process whose argv[0] and comm are `claude`: a link of that name to the interpreter
    (ledger, Rulings: the stand-in live session)."""

    def __init__(self, link, cwd, code):
        self.proc = subprocess.Popen(
            [str(link), "-c", code],
            cwd=str(cwd),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.pid = self.proc.pid

    def end(self):
        self.proc.kill()
        self.proc.wait(timeout=SUBPROCESS_TIMEOUT_S)


@pytest.fixture
def claude_link(migration_env):
    """A link named claude to the interpreter, in a folder of its own."""
    folder = migration_env / "claude-bin"
    folder.mkdir()
    link = folder / "claude"
    link.symlink_to(os.path.realpath(sys.executable))
    return link


@pytest.fixture
def live_session(claude_link):
    """Start a stand-in live Claude session working in `cwd`, alive until the test ends."""
    started = []

    def start(cwd):
        session = ClaudeNamed(claude_link, cwd, "import sys; sys.stdin.read()")
        started.append(session)
        return session

    yield start
    for session in started:
        session.end()


@pytest.fixture
def run_migration_from_a_session(claude_link):
    """Run migrate.py on `repo` from inside a stand-in Claude session working in the repo, as sync
    does when the user's session is in it; the session's exit status and its child's report."""

    def run(repo):
        code = (
            "import subprocess, sys\n"
            f"done = subprocess.run([{os.path.realpath(sys.executable)!r}, {str(MIGRATE)!r}, {str(repo.root)!r}],"
            " capture_output=True, text=True)\n"
            "sys.stdout.write(done.stdout)\n"
            "sys.stderr.write(done.stderr)\n"
            "sys.exit(done.returncode)\n"
        )
        session = ClaudeNamed(claude_link, repo.root, code)
        stdout, stderr = session.proc.communicate(timeout=SUBPROCESS_TIMEOUT_S)
        return subprocess.CompletedProcess(
            session.proc.args, session.proc.returncode, stdout.decode("utf-8"), stderr.decode("utf-8")
        )

    return run


@pytest.fixture
def journal_dispatch(migration_env):
    """Journal, from the repo and under this process, the main thread's dispatch of `agent_type`
    agent `agent` with `prompt` in session `session`, as the shared event model orders its events."""

    def send(repo, session, agent, agent_type, prompt):
        for payload in event_model.main_thread_dispatch(session, repo.root, (agent, agent_type), prompt):
            subprocess.run(
                [sys.executable, str(JOURNAL)],
                cwd=str(repo.root),
                input=json.dumps(payload),
                env={**os.environ, "CLAUDE_PID": str(os.getpid())},
                capture_output=True,
                text=True,
                check=False,
                timeout=SUBPROCESS_TIMEOUT_S,
            )

    return send


@pytest.fixture
def run_journal_drop(migration_env):
    """Run `journal.py drop` from the repo as session `session`, the repo as the project."""

    def run(repo, session):
        return subprocess.run(
            [sys.executable, str(JOURNAL), "drop"],
            cwd=str(repo.root),
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(repo.root), "CLAUDE_CODE_SESSION_ID": session},
            capture_output=True,
            text=True,
            check=False,
            timeout=SUBPROCESS_TIMEOUT_S,
        )

    return run


def region_lines(text):
    """The lines between Install's region markers; [] when there is no region."""
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if line.strip() == REGION_START]
    ends = [index for index, line in enumerate(lines) if line.strip() == REGION_END]
    if not starts or not ends:
        return []
    return lines[starts[0] + 1 : ends[0]]


def outside_region_lines(text):
    """The non-blank lines before the region's start marker and after its end marker."""
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if line.strip() == REGION_START]
    ends = [index for index, line in enumerate(lines) if line.strip() == REGION_END]
    if not starts or not ends:
        return [line for line in lines if line.strip()]
    kept = lines[: starts[0]] + lines[ends[0] + 1 :]
    return [line for line in kept if line.strip()]


def word(text):
    """A pattern for `text` standing alone: not inside a longer name or number."""
    return r"(?<![\w.-])" + re.escape(text) + r"(?![\w-])"


@pytest.fixture
def harness():
    """The layout's names and the readers, for the test modules (they import nothing from here)."""
    return SimpleNamespace(
        NAMES=NAMES,
        OLD=OLD,
        WORKING_ROOT=WORKING_ROOT,
        WORKTREE_ROOT=WORKTREE_ROOT,
        REGION_START=REGION_START,
        REGION_END=REGION_END,
        COMMON_WORKING_LINES=COMMON_WORKING_LINES,
        OLD_FOLDER_LINES=OLD_FOLDER_LINES,
        TEMP_LINES=TEMP_LINES,
        PYTHON_LINES=PYTHON_LINES,
        NODE_LINES=NODE_LINES,
        USER_BEFORE=USER_BEFORE,
        USER_AFTER=USER_AFTER,
        USER_EXCLUDE=USER_EXCLUDE,
        CLAUDE_MD_OLD=CLAUDE_MD_OLD,
        PRE_COMMIT_HEAD=PRE_COMMIT_HEAD,
        NEW_FILES_LINE=NEW_FILES_LINE,
        REPO=REPO,
        MIGRATE=MIGRATE,
        output=output,
        described=described,
        tree=tree,
        files_under=files_under,
        region_lines=region_lines,
        outside_region_lines=outside_region_lines,
        word=word,
        lines_text=lines_text,
    )
