"""Harness for vibe mode: its setup, its two hard stops and the one-session /vibe command.

Spec upstream-adoption, Behaviour 30 to 35 and Failure 55 and 65; ticket UA-05. The seams (ledger,
Bundle and Bundle, round 1):

- skills/setup-skills/setup.py run in a project, with --vibe (/setup-skills vibe) or with no
  argument (/setup-skills);
- git itself in a project, whose commits and pushes meet the git hooks setup wrote;
- skills/vibe/vibe.py `session` (what /vibe prints) and `guard` (the hook /vibe turns on);
- the hook commands in the project's .claude/settings.local.json, run as Claude Code runs them.

Nothing of the real machine is seen but git, python3 and the secret scanner: every process gets an
environment built from scratch, with HOME, CLAUDE_CONFIG_DIR and the XDG folders under tmp_path.
Every remote a test pushes to is a local bare repository. The one real folder a tool uses is prek's
store, where the scanner is ready, so no test needs the network (ledger, ruling on PREK_HOME).
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SETUP = REPO / "skills" / "setup-skills" / "setup.py"
VIBE = REPO / "skills" / "vibe" / "vibe.py"

GIT_BIN = shutil.which("git")
PREK_BIN = shutil.which("prek") or shutil.which("prek", path=str(Path.home() / ".local" / "bin"))
PREK_STORE = os.environ.get("PREK_HOME") or str(Path.home() / ".cache" / "prek")
SYSTEM_PATH = "/usr/bin:/bin"

GITHUB_ORIGIN = "git@github.com:example-owner/example-repo.git"
SESSION_ID = "vibe-setup-test-session"
NO_HOOKS = ("-c", "core.hooksPath=/dev/null")

# A scanner that cannot start: it prints an error and exits as a scan that found a secret does (1),
# or with another failure (2).
BROKEN_PREK = {
    "broken_exit_1": "#!/bin/sh\necho 'error: the scanner could not start' >&2\nexit 1\n",
    "broken_exit_2": "#!/bin/sh\necho 'error: the scanner could not start' >&2\nexit 2\n",
}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The shared model every hook input is taken from (spec dispatch-binding-and-test-edits, B19-21).
model = _load(REPO / "tests" / "hook_event_model.py", "vibe_setup_event_model")


def tree(top):
    """{path relative to `top`: what is there}, a top-level .git left out and links not followed."""
    top = Path(top)
    found = {}
    for dirpath, dirnames, filenames in os.walk(top):
        here = Path(dirpath)
        dirnames[:] = sorted(name for name in dirnames if not (here == top and name == ".git"))
        for name in dirnames + filenames:
            path = here / name
            found[str(path.relative_to(top))] = (
                ("link", os.readlink(path))
                if path.is_symlink()
                else ("dir",)
                if path.is_dir()
                else ("file", path.read_bytes())
            )
    return found


def _watches(matcher, subject):
    return matcher in (None, "", "*") or re.fullmatch(matcher, subject) is not None


def _printed(result):
    """The hookSpecificOutput a hook printed, or {} when it printed nothing."""
    return json.loads(result.stdout).get("hookSpecificOutput", {}) if result.stdout.strip() else {}


class Machine:
    """A machine of its own under tmp_path, and what a user or Claude does on it."""

    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.config = tmp_path / "home" / ".claude"
        self.config.mkdir(parents=True)
        self.bin = tmp_path / "bin"
        self.bin.mkdir()
        (self.bin / "git").symlink_to(GIT_BIN)
        (self.bin / "python3").symlink_to(os.path.realpath(sys.executable))
        (self.bin / "prek").symlink_to(os.path.realpath(PREK_BIN))
        for name in ("cache", "state", "xdg-config"):
            (tmp_path / name).mkdir()
        self.env = {
            "HOME": str(tmp_path / "home"),
            "CLAUDE_CONFIG_DIR": str(self.config),
            "XDG_CACHE_HOME": str(tmp_path / "cache"),
            "XDG_STATE_HOME": str(tmp_path / "state"),
            "XDG_CONFIG_HOME": str(tmp_path / "xdg-config"),
            "PREK_HOME": PREK_STORE,
            "PATH": str(self.bin),
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "epf3 test",
            "GIT_AUTHOR_EMAIL": "epf3-test@example.invalid",
            "GIT_COMMITTER_NAME": "epf3 test",
            "GIT_COMMITTER_EMAIL": "epf3-test@example.invalid",
            "GIT_SSH_COMMAND": "false",
            "GIT_TERMINAL_PROMPT": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
            "EPF3_FRONTEND": "0",
            "LANG": "C.UTF-8",
        }
        self.terminal_env = {**self.env, "PATH": f"{self.bin}:{SYSTEM_PATH}"}
        self.session_hooks = self.config / "skills" / "vibe" / "hooks"

    def _run(self, command, cwd, env, **kwargs):
        return subprocess.run(
            command, cwd=str(cwd), env=env, capture_output=True, text=True, check=False, timeout=600, **kwargs
        )

    # The scanner.

    def lose_scanner(self, how):
        """`missing`: no prek anywhere on this machine; a BROKEN_PREK key: one that cannot start."""
        (self.bin / "prek").unlink()
        if how == "missing":
            if shutil.which("prek", path=SYSTEM_PATH):
                pytest.fail(f"prek is in {SYSTEM_PATH}: this machine cannot be shown without a scanner")
            return
        (self.bin / "prek").write_text(BROKEN_PREK[how], encoding="utf-8")
        (self.bin / "prek").chmod(0o755)

    # Setup and /vibe.

    def setup(self, repo, *args):
        """/setup-skills typed in `repo`: setup.py run from it, `--vibe` for /setup-skills vibe."""
        return self._run([sys.executable, str(SETUP), *args], repo, self.env, stdin=subprocess.DEVNULL)

    def vibe_session(self, repo):
        """What /vibe typed in `repo` prints."""
        return self._run([sys.executable, str(VIBE), "session"], repo, self.terminal_env, stdin=subprocess.DEVNULL)

    def in_vibe_session(self, command):
        """`git <command>` as /vibe tells Claude to write it: with the session's hooks folder."""
        return f'git -c core.hooksPath="{self.session_hooks}" {command}'

    def vibe_guard_raw(self, repo, text):
        """The hook /vibe turns on, handed `text` on stdin."""
        return self._run([sys.executable, str(VIBE), "guard"], repo, self.terminal_env, input=text)

    def vibe_guard(self, repo, command):
        """(exit code, decision) of the hook /vibe turns on, for Claude's Bash call `command`."""
        call = model.tool_call(SESSION_ID, repo, "Bash", {"command": command})
        result = self.vibe_guard_raw(repo, json.dumps(call))
        return result.returncode, _printed(result).get("permissionDecision", "allow")

    # Git, as a person or Claude runs it.

    def git(self, repo, *args):
        """Run git to build or read state; it must succeed. Returns its stripped stdout."""
        return subprocess.run(
            [GIT_BIN, "-C", str(repo), *args],
            env=self.terminal_env,
            capture_output=True,
            text=True,
            check=True,
            timeout=120,
        ).stdout.strip()

    def shell(self, repo, command, who="terminal"):
        """Run a command line in `repo`, typed in a terminal or run by Claude Code's Bash tool, whose
        shells carry CLAUDECODE=1."""
        env = {**self.terminal_env, **{"terminal": {}, "claude": {"CLAUDECODE": "1"}}[who]}
        return self._run(["/bin/sh", "-c", command], repo, env, stdin=subprocess.DEVNULL)

    def stage(self, repo, name, text):
        path = Path(repo) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.git(repo, "add", "--", name)

    def commit_without_hooks(self, repo, name, text):
        """Build a commit no git hook sees."""
        self.stage(repo, name, text)
        self.git(repo, *NO_HOOKS, "commit", "-q", "-m", f"arrange {name}")

    def rewrite_tip(self, repo):
        """Replace the checked out branch's last commit, so its remote can only be overwritten."""
        self.git(repo, *NO_HOOKS, "commit", "-q", "--amend", "--allow-empty", "-m", "rewritten")

    def head(self, repo, ref="HEAD"):
        return self.git(repo, "rev-parse", ref)

    def hooks_path(self, repo):
        """The repo's own core.hooksPath, or "" when it has none."""
        return self.git(repo, "config", "--local", "--default", "", "--get", "core.hooksPath")

    def make_repo(self, name, origin, branch="main"):
        """A repo on `branch` with one commit, and a `feature` branch beside it."""
        root = self.tmp / name
        root.mkdir()
        self.git(root, "init", "-q", "-b", branch)
        self.git(root, "remote", "add", "origin", origin)
        self.commit_without_hooks(root, "README.md", "example\n")
        self.git(root, "branch", "feature")
        return root.resolve()

    # What a project holds.

    def state(self, repo):
        """Everything of a project a setup could change."""
        git_dir = Path(repo) / ".git"
        return {
            "files": tree(repo),
            "git hooks": tree(git_dir / "hooks"),
            "epf3 hooks": tree(git_dir / "epf3-hooks"),
            "git info": tree(git_dir / "info"),
            "git config": (git_dir / "config").read_bytes(),
            "manifests": {path.name: path.read_bytes() for path in git_dir.glob("*.json")},
            "refs": self.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
        }

    def settings(self, repo):
        return json.loads((Path(repo) / ".claude" / "settings.local.json").read_text(encoding="utf-8"))

    def _fired(self, repo, event, subject, hook_input):
        """Run every hook command of `event` whose matcher takes `subject`, as Claude Code does."""
        env = {**self.terminal_env, "CLAUDE_PROJECT_DIR": str(repo)}
        return [
            self._run(["/bin/sh", "-c", entry["command"]], repo, env, input=json.dumps(hook_input))
            for group in self.settings(repo).get("hooks", {}).get(event, [])
            if _watches(group.get("matcher"), subject)
            for entry in group["hooks"]
        ]

    def startup_texts(self, repo, source):
        """The text each of the project's SessionStart hooks gives a session starting from `source`."""
        started = self._fired(repo, "SessionStart", source, model.session_start(SESSION_ID, repo, source))
        return [_printed(result).get("additionalContext", "") for result in started]

    def project_decisions(self, repo, command):
        """The decision of each of the project's PreToolUse hooks on Claude's Bash call `command`."""
        call = model.tool_call(SESSION_ID, repo, "Bash", {"command": command})
        return [
            _printed(result).get("permissionDecision", "allow")
            for result in self._fired(repo, "PreToolUse", "Bash", call)
        ]


@pytest.fixture
def machine(tmp_path):
    if PREK_BIN is None:
        pytest.fail("prek is not on this machine: the secret scanner of both hard stops runs through it")
    return Machine(tmp_path)


@pytest.fixture
def fake_secret():
    """A line holding an AWS access key id, the shape gitleaks knows; joined here so that no file of
    this repo holds one."""
    return 'aws_access = "' + "".join(["AK", "IA", "Q3ZX7KMW", "B2TRLNYD"]) + '"\n'


@pytest.fixture
def plain_repo(machine):
    """A project with no epf3 setup. Its origin, a local bare repository, holds main and feature."""
    origin = machine.tmp / "origin.git"
    origin.mkdir()
    machine.git(origin, "init", "-q", "--bare", "-b", "main")
    root = machine.make_repo("project", str(origin))
    machine.git(root, "push", "-q", "origin", "main", "feature")
    return root


@pytest.fixture
def vibe_repo(machine, plain_repo):
    """The same project after /setup-skills vibe."""
    machine.setup(plain_repo, "--vibe")
    return plain_repo


@pytest.fixture
def full_repo(machine):
    """A project after /setup-skills. Its origin is on GitHub, as the full setup asks; nothing here
    reaches it."""
    root = machine.make_repo("full-project", GITHUB_ORIGIN)
    machine.setup(root)
    return root


@pytest.fixture
def session_repo(machine, plain_repo):
    """A project with no epf3 setup on a machine where setup has run in another one, so the user has
    the /vibe command."""
    other = machine.make_repo("another-project", GITHUB_ORIGIN)
    machine.setup(other, "--vibe")
    return plain_repo


@pytest.fixture
def described():
    """A finished process, for an assertion's message."""

    def describe(result):
        return f"exit {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"

    return describe


@pytest.fixture
def refusal_names():
    """True when a line the process printed says something was refused and names `what`."""

    def named(result, what):
        printed = (result.stdout + result.stderr).splitlines()
        return any("refused" in line and what in line for line in printed)

    return named
