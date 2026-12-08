"""Harness for the test author's stop check on wall-clock reads:
skills/implement-tests/hooks/check-test-hygiene.py.

Spec rerun-radius, Behaviour 34. The script has two entry modes (its module docstring):

- the Stop hook of the test-author agent: `python3 check-test-hygiene.py` with Claude Code's hook
  JSON on stdin. It scans every added or modified test file in the git working tree it runs in and
  blocks the agent from finishing while any of them carries a finding. A block is either form of
  Claude Code's Stop contract: exit 2 with the reason on stderr, or a JSON object on stdout whose
  `decision` is "block", with the reason in `reason` (ledger ruling);
- the command `python3 check-test-hygiene.py <file>...`, which prints the findings for the files
  named and exits 1 when there are any. unslop-tests.md row 6 names this script as the test-unslop
  pass's wall-clock sensor.

Each test gets its own throwaway git repository with one empty commit and a temporary home. The
Stop mode commits a placeholder test file and overwrites it in the working tree, so the file is a
tracked modification. The sample test files live in fixtures/ with a .txt suffix: pytest does not
collect them and the author's own Stop scan does not read them as tests.

"Names the file and line" (ledger ruling): an output line holds the test file's name and the line
number as a standalone number. Repo path prefixes are removed from that line first, and only the
line numbers a test names as candidates count.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load_event_model():
    """tests/hook_event_model.py, the shared model every hook input is taken from (spec
    dispatch-binding-and-test-edits, Behaviour 19 to 21), loaded by path."""
    spec = importlib.util.spec_from_file_location("wall_clock_event_model", REPO / "tests" / "hook_event_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


event_model = _load_event_model()
HYGIENE = REPO / "skills" / "implement-tests" / "hooks" / "check-test-hygiene.py"
SAMPLES = Path(__file__).resolve().parent / "fixtures"
SESSION = "wall-clock-stop-check-session"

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

# Language of a sample (the suffix under .txt) -> where it sits in the throwaway repo.
TARGETS = {".py": "tests/test_clock.py", ".ts": "tests/clock.test.ts"}

# The committed content the sample then replaces in the working tree.
PLACEHOLDERS = {
    ".py": "def test_placeholder():\n    assert 1 + 1 == 2\n",
    ".ts": "test('placeholder', () => {\n  expect(1 + 1).toBe(2);\n});\n",
}

NUMBER = re.compile(r"(?<!\d)\d+(?!\d)")


def _git(*args):
    return subprocess.run([*GIT, *args], check=True, capture_output=True, text=True).stdout.strip()


def _language(sample):
    """The suffix under .txt: body_time_time.py.txt gives .py, mixed.test.ts.txt gives .ts."""
    return Path(sample).with_suffix("").suffix


def _write_sample(checkout, sample):
    """Write `sample` over the test file in the checkout; returns its repo-relative path."""
    relative = TARGETS[_language(sample)]
    target = checkout / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text((SAMPLES / sample).read_text(encoding="utf-8"), encoding="utf-8")
    return relative


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(name, raising=False)
    return path


@pytest.fixture
def checkout(tmp_path, home, monkeypatch):
    """A throwaway git repository with one empty commit, the project dir of every run."""
    root = tmp_path / "repo"
    _git("init", "-q", "-b", "main", str(root))
    _git("-C", str(root), "commit", "-q", "--allow-empty", "-m", "start")
    root = root.resolve()
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    return root


@pytest.fixture
def stop_check(checkout, tmp_path):
    """Run the script as the test author's Stop hook with `sample` as a modified test file."""
    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text("", encoding="utf-8")

    def run(sample):
        language = _language(sample)
        relative = TARGETS[language]
        target = checkout / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(PLACEHOLDERS[language], encoding="utf-8")
        _git("-C", str(checkout), "add", relative)
        _git("-C", str(checkout), "commit", "-q", "-m", "placeholder test")
        _write_sample(checkout, sample)
        hook_input = event_model.subagent_stop(
            SESSION,
            checkout,
            "test-author-under-test",
            "test-author",
            transcript_path=str(transcript),
            stop_hook_active=False,
        )
        return subprocess.run(
            [sys.executable, str(HYGIENE)],
            input=json.dumps(hook_input),
            cwd=str(checkout),
            env=dict(os.environ),
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run


@pytest.fixture
def sensor(checkout):
    """Run the script as the command `python3 check-test-hygiene.py <file>` on `sample`."""

    def run(sample):
        relative = _write_sample(checkout, sample)
        return subprocess.run(
            [sys.executable, str(HYGIENE), relative],
            cwd=str(checkout),
            env=dict(os.environ),
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run


def _stop_verdict(result):
    text = result.stdout.strip()
    printed = json.loads(text) if text.startswith("{") else {}
    if printed.get("decision") == "block":
        return "block", printed.get("reason", "")
    if result.returncode == 2:
        return "block", result.stderr
    return "allow", ""


@pytest.fixture
def stop_verdict():
    """("block", reason) for either form of a Stop block, else ("allow", "")."""
    return _stop_verdict


@pytest.fixture
def findings_text(sensor, stop_check):
    """The text a mode reports its findings in: the sensor's output, or the Stop block's reason."""

    def by_sensor(sample):
        result = sensor(sample)
        return result.stdout + result.stderr

    def by_stop_check(sample):
        return _stop_verdict(stop_check(sample))[1]

    readers = {"sensor": by_sensor, "stop_check": by_stop_check}

    def read(mode, sample):
        return readers[mode](sample)

    return read


@pytest.fixture
def flagged_lines(checkout):
    """The candidate line numbers that `text` names on an output line naming `sample`'s test file."""
    prefixes = sorted({str(checkout), os.path.realpath(checkout)}, key=len, reverse=True)

    def read(text, sample, candidates):
        name = Path(TARGETS[_language(sample)]).name
        found = set()
        for line in text.splitlines():
            if name not in line:
                continue
            for prefix in prefixes:
                line = line.replace(prefix, "")
            found.update(int(number) for number in NUMBER.findall(line))
        return found & set(candidates)

    return read
