"""Harness for the shared paths definition, the worktree rules and the dispatch guards.

Spec epf3-root, Behaviour 2, 5, 6, 7, 8, 16, 17, 18, 19 and Failure 41; ticket ER-01. The seams:

- skills/setup-skills/hooks/paths.py, the one shared definition, loaded by path the way the hooks
  load it (WORKTREE_ROOT, find_main_checkout, get_work_dir, list_worktrees, is_work_folder).
- The PreToolUse guards guard-dispatch.py, guard-test-author.py and guard-implementer-tests.py and
  the Stop check check-debug-tags.py, each run as the harness runs it: `python3 <script>` with the
  hook JSON on stdin and the cwd the test sets. A PreToolUse deny is a JSON object on stdout; a
  Stop block is exit 2 with the reason on stderr or a JSON `decision` "block" on stdout; an allow
  prints nothing.
- The agent-litter hook of both pre-commit configs, run by prek in a temporary repo.
- Skill and agent Markdown, read with the section, unit and sentence readers of
  tests/parallel_full_run/conftest.py and the numbered-step reader of tests/author_reuse/conftest.py.

Each git-backed test builds a real temporary main checkout (one commit on main) and its linked
worktrees under <main>/.worktrees/, with git's global and system config cut off and HOME in a
temporary folder. Before the move (ER-04) the working folders sit at the top of the main checkout
under their dotted names; since the move (ER-04) they sit under the working root .epf3/, and the
tests place ledgers and sidecars where paths.get_work_dir says.

The dispatch-guard project (agents copied, guard script stand-ins, a trust record) is
tests/dispatch_guard/conftest.py's, loaded by path and re-exported.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
TESTS = REPO / "tests"

PATHS_SCRIPT = REPO / "skills" / "setup-skills" / "hooks" / "paths.py"
DISPATCH_GUARD = REPO / "skills" / "setup-skills" / "hooks" / "guard-dispatch.py"
TEST_AUTHOR_GUARD = REPO / "skills" / "implement-tests" / "hooks" / "guard-test-author.py"
IMPLEMENTER_GUARD = REPO / "skills" / "implement-tests" / "hooks" / "guard-implementer-tests.py"
DEBUG_TAG_CHECK = REPO / "skills" / "diagnose" / "hooks" / "check-debug-tags.py"
JOURNAL_HOOK = REPO / "skills" / "recover" / "hooks" / "journal.py"

SESSION_ID = "worktree-rules-test-session"
# The agent id run_pre_tool puts in the hook input of the implementer: f"{agent_type}-under-test".
IMPLEMENTER_AGENT_ID = "implementer-under-test"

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

GIT_STATE_VARS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
)

# A sentence that negates or refuses what it names is excused: "never with isolation: worktree".
NEGATION = (
    r"\b(not|never|no|none|nor|without|instead of|rather than|in place of|no longer|"
    r"refuse[sd]?|refusing|block(s|ed)?|den(y|ies|ied)|forbid\w*|outside)\b|n't\b"
)


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_dispatch = _load(TESTS / "dispatch_guard" / "conftest.py", "worktree_rules_dispatch_harness")
reader = _load(TESTS / "parallel_full_run" / "conftest.py", "worktree_rules_markdown_reader")
_steps = _load(TESTS / "author_reuse" / "conftest.py", "worktree_rules_step_reader")

# The dispatch-guard project and its readers, re-exported as fixtures of this package.
claude_config = _dispatch.claude_config
project = _dispatch.project
ledgers = _dispatch.ledgers
ledger_prompt = _dispatch.ledger_prompt
verdict = _dispatch.verdict
refusal_reason = _dispatch.refusal_reason


def _git(*args):
    return subprocess.run([*GIT, *args], check=True, capture_output=True, text=True).stdout.strip()


def git_in(root, *args):
    """Run git in a checkout; returns its stripped stdout."""
    return _git("-C", str(root), *args)


@pytest.fixture
def git_clean_env(monkeypatch):
    """No git state inherited from the process that runs the suite (a hook, a worktree)."""
    for name in GIT_STATE_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")


@pytest.fixture
def hook_env(tmp_path, monkeypatch, git_clean_env):
    """HOME, the state dir and Claude Code's config dir in temporary folders; git's global and
    system config cut off."""
    home = tmp_path / "hook-home"
    home.mkdir()
    (tmp_path / "hook-state").mkdir()
    (tmp_path / "hook-claude-config").mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "hook-state"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "hook-claude-config"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    return home


@pytest.fixture
def git():
    """Run git in a checkout; returns its stripped stdout."""
    return git_in


@pytest.fixture
def make_main(tmp_path, hook_env):
    """Build a main checkout: a git repository on main with src/app.py in one commit."""

    def make(folder="main-checkout"):
        root = tmp_path / folder
        (root / "src").mkdir(parents=True)
        (root / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
        _git("init", "-q", "-b", "main", str(root))
        git_in(root, "add", "-A")
        git_in(root, "commit", "-q", "-m", "base")
        return root.resolve()

    return make


@pytest.fixture
def main_checkout(make_main):
    return make_main()


@pytest.fixture
def add_worktree():
    """Add a linked worktree at <main>/.worktrees/<folder>, on a new branch or detached (branch
    None), the way epf3 makes them with `git worktree add`; returns its resolved path."""

    def add(main, folder, branch=None):
        path = main / ".worktrees" / folder
        how = {True: ["--detach"], False: ["-b", str(branch)]}[branch is None]
        git_in(main, "worktree", "add", "-q", *how, str(path))
        return path.resolve()

    return add


@pytest.fixture
def paths_module(hook_env):
    """skills/setup-skills/hooks/paths.py, loaded by path."""
    return _load(PATHS_SCRIPT, "worktree_rules_paths")


def _run_script(script, hook_input, cwd, project_dir=None):
    """Run a hook script; CLAUDE_PROJECT_DIR is the session's project, the main checkout, as
    Claude Code sets it for every hook (the dispatch project sets its own)."""
    env = dict(os.environ)
    env.update({True: {}, False: {"CLAUDE_PROJECT_DIR": str(project_dir)}}[project_dir is None])
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(hook_input),
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


@pytest.fixture
def run_pre_tool(hook_env):
    """Run a PreToolUse guard on one tool call; returns the finished process."""

    def run(script, tool_name, tool_input, cwd, agent_type, project_dir):
        hook_input = {
            "session_id": SESSION_ID,
            "cwd": str(cwd),
            "hook_event_name": "PreToolUse",
            "tool_name": tool_name,
            "tool_input": tool_input,
            "agent_type": agent_type,
            "agent_id": f"{agent_type}-under-test",
        }
        return _run_script(script, hook_input, cwd, project_dir)

    return run


def _file_tool_input(tool_name, target):
    shapes = {
        "Read": lambda: {"file_path": str(target)},
        "Write": lambda: {"file_path": str(target), "content": "written under test\n"},
        "Edit": lambda: {"file_path": str(target), "old_string": "Status", "new_string": "Status:"},
        "NotebookEdit": lambda: {"notebook_path": str(target), "new_source": "print(1)\n"},
    }
    return shapes[tool_name]()


@pytest.fixture
def author_guard_call(run_pre_tool):
    """Run guard-test-author.py on one file tool call by the test-author, in a session whose project
    is the main checkout `main`."""

    def call(tool_name, target, cwd, main):
        tool_input = _file_tool_input(tool_name, target)
        return run_pre_tool(TEST_AUTHOR_GUARD, tool_name, tool_input, cwd, "test-author", main)

    return call


@pytest.fixture
def implementer_call(run_pre_tool):
    """Run guard-implementer-tests.py on one file-writing tool call by the implementer, in a session
    whose project is the main checkout `main`."""

    def call(tool_name, target, cwd, main):
        tool_input = _file_tool_input(tool_name, target)
        return run_pre_tool(IMPLEMENTER_GUARD, tool_name, tool_input, cwd, "implementer", main)

    return call


@pytest.fixture
def implementer_tree(tmp_path, main_checkout, add_worktree, paths_module):
    """The implementer's world: worktree fix-100-x on branch fix/100-x, ledger 100 written in the
    main checkout's implement working folder (under the working root, from paths.py), its worker
    sidecar not yet written, a second worktree feat-101-y holding ticket 101 with its own ledger,
    and a folder outside every checkout. implement_dir and author_dir are the implement and
    implement-tests working folders."""
    main = main_checkout
    worktree = add_worktree(main, "fix-100-x", "fix/100-x")
    other_worktree = add_worktree(main, "feat-101-y", "feat/101-y")
    ledger_dir = Path(paths_module.get_work_dir(str(main), "implement"))
    author_dir = Path(paths_module.get_work_dir(str(main), "implement-tests"))
    ledger_dir.mkdir(parents=True)
    ledger = ledger_dir / "100.md"
    ledger.write_text("# implement #100\n\nStatus: in progress\n", encoding="utf-8")
    other_ledger = ledger_dir / "101.md"
    other_ledger.write_text("# implement #101\n\nStatus: in progress\n", encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    return SimpleNamespace(
        main=main,
        worktree=worktree,
        other_worktree=other_worktree,
        ledger=ledger,
        sidecar=ledger_dir / "100.workers",
        implement_dir=ledger_dir,
        author_dir=author_dir,
        other_ledger=other_ledger,
        elsewhere=elsewhere,
    )


@pytest.fixture
def hand_ledger_to_implementer(paths_module):
    """Journal the dispatch that handed the implementer under test the ledger `ledger`, as Claude
    Code's hooks report it and journal.py records it in hook mode, run from the main checkout `main`:
    SubagentStart for the agent, then the PostToolUse of the Agent call whose prompt names the ledger
    by absolute path and whose response carries the agent id. Returns the journal file's path, in
    the dispatch working folder of the main checkout (paths.py)."""

    def hand(main, ledger):
        env = dict(os.environ)
        env["CLAUDE_PROJECT_DIR"] = str(main)
        env.pop("CLAUDE_PID", None)

        def send(event, **fields):
            payload = {"hook_event_name": event, "session_id": SESSION_ID, "cwd": str(main), **fields}
            subprocess.run(
                [sys.executable, str(JOURNAL_HOOK)],
                input=json.dumps(payload),
                cwd=str(main),
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )

        send("SubagentStart", agent_id=IMPLEMENTER_AGENT_ID, agent_type="implementer")
        send(
            "PostToolUse",
            tool_name="Agent",
            tool_input={
                "subagent_type": "implementer",
                "description": "implementer for the ticket",
                "prompt": f"Ledger: {ledger}\nImplement the ticket.",
                "run_in_background": True,
            },
            tool_response={"agentId": IMPLEMENTER_AGENT_ID},
        )
        return Path(paths_module.get_work_dir(str(main), "dispatch")) / f"{SESSION_ID}.jsonl"

    return hand


@pytest.fixture
def run_dispatch(project):
    """Run guard-dispatch.py on one Agent call that asks for `isolation`; returns the process.

    target None leaves subagent_type out (the default agent); caller None leaves agent_type out
    (the main thread).
    """

    def run(target, prompt, caller=None, isolation="worktree"):
        tool_input = {"description": "dispatch under test", "prompt": prompt, "isolation": isolation}
        subagent = {True: {}, False: {"subagent_type": target}}[target is None]
        tool_input.update(subagent)
        hook_input = {
            "session_id": SESSION_ID,
            "cwd": str(project),
            "hook_event_name": "PreToolUse",
            "tool_name": "Agent",
            "tool_input": tool_input,
        }
        hook_input.update({True: {}, False: {"agent_type": caller}}[caller is None])
        return _run_script(DISPATCH_GUARD, hook_input, project)

    return run


@pytest.fixture
def run_debug_tag_stop(hook_env):
    """Run check-debug-tags.py as the debugger's Stop hook, its first stop, from `cwd`."""

    def run(cwd):
        hook_input = {
            "session_id": SESSION_ID,
            "cwd": str(cwd),
            "hook_event_name": "SubagentStop",
            "stop_hook_active": False,
        }
        return _run_script(DEBUG_TAG_CHECK, hook_input, cwd, cwd)

    return run


def _stop_output(result):
    """(decision, reason) under either form of the Stop contract: exit 2 with the reason on
    stderr, or exit 0 with JSON `decision` "block" and `reason` on stdout, is a block; exit 0 with
    nothing printed is an allow. Anything else is returned as unrecognised, with what it printed."""
    text = result.stdout.strip()
    if result.returncode == 2:
        return "block", result.stderr.strip()
    if result.returncode == 0 and not text and not result.stderr.strip():
        return "allow", ""
    printed = json.loads(text) if result.returncode == 0 and text.startswith("{") else {}
    if printed.get("decision") == "block":
        return "block", printed.get("reason", "")
    return f"unrecognised: exit {result.returncode}", result.stdout + result.stderr


@pytest.fixture
def stop_verdict():
    """The decision: "block" in either form of a Stop block, "allow" for exit 0 with nothing
    printed, else "unrecognised: exit <code>"."""

    def read(result):
        return _stop_output(result)[0]

    return read


@pytest.fixture
def stop_reason():
    """The reason of a Stop block: stderr under exit 2, the JSON `reason` under exit 0."""

    def read(result):
        return _stop_output(result)[1]

    return read


def read_doc(relative):
    return (REPO / relative).read_text(encoding="utf-8")


def raw_units(raw):
    """Units of raw Markdown, whitespace collapsed, backticks and bold kept."""
    return reader.units(raw)


def step_by_number(process_raw, number):
    """The raw lines of the numbered item `number`. at the shallowest indent it first appears at, up
    to the next numbered item at the same or a shallower indent."""
    lines = process_raw.splitlines()
    opening = re.compile(rf"^(\s*){number}\.\s")
    starts = [(index, len(match.group(1))) for index, match in ((i, opening.match(line)) for i, line in enumerate(lines)) if match]
    if not starts:
        return ""
    start, indent = min(starts, key=lambda found: (found[1], found[0]))
    collected = [lines[start]]
    for line in lines[start + 1 :]:
        match = re.match(r"^(\s*)\d+\.\s", line)
        if match and len(match.group(1)) <= indent:
            break
        collected.append(line)
    return "\n".join(collected)


@pytest.fixture
def section_units():
    """The raw units of the named sections of a repo file, concatenated in the order given."""

    def found(relative, *titles):
        text = read_doc(relative)
        return [unit for title in titles for unit in raw_units(reader.read_section(text, title))]

    return found


@pytest.fixture
def numbered_step_units():
    """The raw units of numbered step `number` of a section of a repo file."""

    def found(relative, section, number):
        return raw_units(step_by_number(reader.read_section(read_doc(relative), section), number))

    return found


@pytest.fixture
def titled_step_text():
    """The raw text of the numbered step whose bold title is `title`, in a section of a repo file."""

    def found(relative, section, title):
        return _steps.step_raw(reader.read_section(read_doc(relative), section), title)

    return found


@pytest.fixture
def fenced_lines():
    """Every line inside a fenced block of a repo file, fence markers left out."""

    def found(relative):
        lines = read_doc(relative).splitlines()
        flags = reader._fence_flags(lines)
        return [line for line, fenced in zip(lines, flags) if fenced and not reader._FENCE.match(line)]

    return found


@pytest.fixture
def matching():
    """The units matching every pattern, case-insensitive."""

    def found(units, *patterns):
        return [unit for unit in units if all(re.search(p, unit, re.IGNORECASE) for p in patterns)]

    return found


@pytest.fixture
def file_units():
    """The raw units of a whole repo file."""

    def found(relative):
        return raw_units(read_doc(relative))

    return found


@pytest.fixture
def doc_lines():
    """The lines of a whole repo file, whitespace collapsed."""

    def found(relative):
        return [" ".join(line.split()) for line in read_doc(relative).splitlines()]

    return found


def _states(unit, pattern):
    """True when a sentence of the unit matches `pattern` without negating or refusing it."""
    return any(
        re.search(pattern, sentence, re.IGNORECASE) and not re.search(NEGATION, sentence, re.IGNORECASE)
        for sentence in reader.sentences(unit)
    )


@pytest.fixture
def units_lacking():
    """The units that state `pattern` and match no part of `lacking`, case-insensitive."""

    def found(units, pattern, lacking):
        return [unit for unit in units if _states(unit, pattern) and not re.search(lacking, unit, re.IGNORECASE)]

    return found


@pytest.fixture
def unexcused():
    """The sentences of the given units matching every pattern and not negating it."""

    def found(units, *patterns):
        sentences = [sentence for unit in units for sentence in reader.sentences(unit)]
        return [
            sentence
            for sentence in sentences
            if all(re.search(p, sentence, re.IGNORECASE) for p in patterns)
            and not re.search(NEGATION, sentence, re.IGNORECASE)
        ]

    return found
