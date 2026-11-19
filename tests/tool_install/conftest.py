"""Harness for installing the epf3 tools from a main checkout, inside a temporary home folder.

Spec merge-epf3-tools, Behaviour 10 to 14 and Failure 40. Technical constraint: automated tests
run against a temporary home folder and fake tools, never the real Claude Code settings, the
Windows registry or an editor.

This checkout is itself a linked worktree, and a real install from a linked worktree is refused
(Failure 40). So the main checkout is stood in for by a temporary git repository whose primary
working tree holds copies of tools/wsl-notify, tools/input-cap, tools/weekly-warning (#121) and
skills/setup-skills/shared, and a linked worktree of that repository serves the refusal tests.
weekly-warning has no earlier copied-script install, so the copied-install fixtures cover only the
other two tools.

External boundaries (ledger, Bundle round 1, ruling on the fake boundary):
- The Windows side. `powershell` and `powershell_json` are replaced in every loaded tool module by a
  fake that answers as the captured machine does (detect()'s "env" values, with the Windows paths
  moved to drive Z: and the user renamed) and keeps the registry in memory. PATH is cut down to
  Linux folders plus a fake bin folder: its powershell.exe refuses every call, and its wslpath maps
  Windows paths into a temporary folder, so nothing can reach the real Windows side.
- The editor. The `vscode` fixture lays out VS Code's server folder as captured
  (<HOME>/.vscode-server/bin/<commit>/bin/code-server and the Claude Code extension with its
  webview/index.css from fixtures/). The code-server there is a fake that installs a .vsix into
  the server's extensions folder and refuses anything it does not handle.

The earlier, copied-script install is laid down as the surface bundle quotes it from a real
settings file, with the home folder replaced by the temporary one.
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
STYLESHEET_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "claude-code-webview-index.css"
SHARED_PARTS = ("skills", "setup-skills", "shared")
TOOL_NAMES = ("wsl-notify", "input-cap", "weekly-warning")

# Modules the tool installers import from their own folder, and the shared loader. Every tool
# carries an install.py, so a copy cached by one test must not answer another tool's import.
TOOL_LOCAL_MODULES = (
    "_common",
    "install",
    "uninstall",
    "patch",
    "detect",
    "build_vsix",
    "settings_file",
)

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

# The copied script an earlier install left in each tool's data folder, relative to HOME.
COPIED_SCRIPTS = {
    "wsl-notify": (".local", "share", "claude-wsl-notify", "notify.py"),
    "input-cap": (".local", "share", "claude-input-cap", "patch.py"),
}

OTHER_COMMAND = "/home/someone/bin/format-on-save.sh"
OTHER_GROUP = {"matcher": "Bash", "hooks": [{"type": "command", "command": OTHER_COMMAND}]}

# wsl-notify options a user set against the defaults (stop is off by default, --silent turns sound
# off), in the config shape captured from the installer's dry run.
WSL_NOTIFY_OPTIONS = {
    "events": {"input": True, "stop": True},
    "sound": False,
    "debounce_seconds": 5,
    "clear_on_answer": True,
}

# detect()'s "env" as captured, Windows paths moved to drive Z: and the user renamed.
MACHINE_ENV = {
    "distro": "Ubuntu",
    "ps_version": "5.1.26100.9818",
    "userprofile": "Z:\\Users\\someone",
    "localappdata": "Z:\\Users\\someone\\AppData\\Local",
    "appdata": "Z:\\Users\\someone\\AppData\\Roaming",
    "claude_pkg": "Z:\\Program Files\\WindowsApps\\Claude_6.6395.0.0_x64__pzs8sxrjxfjjc",
    "aumid_name": "Claude Code",
    "aumid_icon": "Z:\\Users\\someone\\AppData\\Local\\ClaudeCodeNotify\\claude.png",
    "toast_enabled": 1,
    "claude_icon_src": (
        "Z:\\Program Files\\WindowsApps\\Claude_6.6395.0.0_x64__pzs8sxrjxfjjc\\assets\\"
        "Square44x44Logo.targetsize-256_altform-unplated.png"
    ),
}
WINDOWS_FOLDERS = (
    ("z", "Users", "someone", "AppData", "Local"),
    ("z", "Users", "someone", "AppData", "Roaming", "Code", "User"),
)

FAKE_POWERSHELL_EXE = """#!/bin/sh
echo "fake powershell.exe: the Windows side is not reachable from the tests" >&2
exit 1
"""

FAKE_WSLPATH = """#!__PYTHON__
import re
import sys

ROOT = "__ROOT__"
args = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
path = args[-1] if args else ""
drive = re.match(r"^([A-Za-z]):[\\\\/]*(.*)$", path)
if drive:
    print(ROOT + "/" + drive.group(1).lower() + "/" + drive.group(2).replace("\\\\", "/"))
elif path.startswith("/"):
    print("\\\\\\\\wsl.localhost\\\\Ubuntu" + path.replace("/", "\\\\"))
else:
    sys.exit("fake wslpath: cannot translate " + repr(path))
"""

FAKE_CODE_SERVER = """#!__PYTHON__
import json
import pathlib
import re
import shutil
import sys
import zipfile

args = sys.argv[1:]
extensions = pathlib.Path("__EXTENSIONS__")
if "--extensions-dir" in args:
    extensions = pathlib.Path(args[args.index("--extensions-dir") + 1])


def extension_id(folder):
    found = re.match(r"^(.*?)-[0-9]", folder.name)
    return found.group(1) if found else folder.name


if "--install-extension" in args:
    target = pathlib.Path(args[args.index("--install-extension") + 1])
    if not target.is_file():
        sys.exit("fake code-server: only a .vsix file can be installed here, got " + str(target))
    with zipfile.ZipFile(target) as vsix:
        manifest = json.loads(vsix.read("extension/package.json"))
    name = manifest["publisher"] + "." + manifest["name"] + "-" + manifest["version"]
    (extensions / name).mkdir(parents=True, exist_ok=True)
    (extensions / name / "package.json").write_text(json.dumps(manifest))
    print("Extension '" + target.name + "' was successfully installed.")
elif "--uninstall-extension" in args:
    wanted = args[args.index("--uninstall-extension") + 1].lower()
    for folder in list(extensions.iterdir()):
        if extension_id(folder).lower() == wanted:
            shutil.rmtree(folder)
    print("Extension '" + wanted + "' was successfully uninstalled!")
elif "--list-extensions" in args:
    for folder in sorted(extensions.iterdir()):
        print(extension_id(folder))
else:
    sys.exit("fake code-server: unhandled request " + " ".join(args))
"""


def _copied_hooks(tool, home):
    """The hook entries an earlier install wired to its copied script (surface bundle, verbatim)."""
    wsl_notify = {
        "type": "command",
        "command": f"python3 {home}/.local/share/claude-wsl-notify/notify.py 2>/dev/null || true",
        "async": True,
    }
    input_cap = {
        "type": "command",
        "command": f"python3 {home}/.local/share/claude-input-cap/patch.py 2>/dev/null || true",
        "timeout": 15,
    }
    return {
        "wsl-notify": {
            "Notification": [{"hooks": [wsl_notify]}],
            "PreToolUse": [{"matcher": "AskUserQuestion", "hooks": [wsl_notify]}],
            "Stop": [{"hooks": [wsl_notify]}],
            "UserPromptSubmit": [{"hooks": [wsl_notify]}],
            "PostToolUse": [{"matcher": "AskUserQuestion", "hooks": [wsl_notify]}],
        },
        "input-cap": {"SessionStart": [{"hooks": [input_cap]}]},
    }[tool]


class FakeWindows:
    """The Windows side as the captured machine answers it, with the registry kept in memory.

    `registry` maps a key path to its named string values. A PowerShell script that neither creates
    nor removes a registry key is answered with '' (the contract of powershell() when PowerShell
    gives nothing) and kept in `unanswered`.
    """

    def __init__(self):
        self.registry = {}
        self.unanswered = []

    def powershell(self, script, timeout=30):
        key = re.search(r"^\$key = '([^']+)'", script, re.MULTILINE)
        if key and re.search(r"^New-Item -Path \$key", script, re.MULTILINE):
            values = self.registry.setdefault(key.group(1), {})
            pattern = r"^New-ItemProperty -Path \$key -Name (\w+) -Value '([^']*)'"
            values.update(re.findall(pattern, script, re.MULTILINE))
            return "ok"
        removed = re.search(r"^Remove-Item -Path '(HKCU:[^']+)'", script, re.MULTILINE)
        if removed:
            self.registry.pop(removed.group(1), None)
            return "ok"
        self.unanswered.append(script)
        return ""

    def powershell_json(self, script):
        return dict(MACHINE_ENV)


def _forget_tool_local_modules():
    for name in TOOL_LOCAL_MODULES:
        sys.modules.pop(name, None)


def _fake_the_windows_side(loaded, windows, monkeypatch):
    fakes = {"powershell": windows.powershell, "powershell_json": windows.powershell_json}
    cached = [sys.modules[name] for name in TOOL_LOCAL_MODULES if name in sys.modules]
    for module in [loaded, *cached]:
        for name, fake in fakes.items():
            if name in vars(module):
                monkeypatch.setattr(module, name, fake)


def _write_executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace("__PYTHON__", sys.executable), encoding="utf-8")
    path.chmod(0o755)


def _git(*args):
    subprocess.run([*GIT, *args], check=True, capture_output=True, text=True)


@pytest.fixture
def repo_root():
    return REPO


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "home"
    path.mkdir()
    fake_bin = tmp_path / "fake-bin"
    windows_root = tmp_path / "windows"
    for parts in WINDOWS_FOLDERS:
        windows_root.joinpath(*parts).mkdir(parents=True, exist_ok=True)
    _write_executable(fake_bin / "powershell.exe", FAKE_POWERSHELL_EXE)
    _write_executable(fake_bin / "wslpath", FAKE_WSLPATH.replace("__ROOT__", str(windows_root)))
    monkeypatch.setenv("HOME", str(path))
    search_path = [str(fake_bin), str(Path(sys.executable).parent), "/usr/local/bin", "/usr/bin", "/bin"]
    monkeypatch.setenv("PATH", os.pathsep.join(search_path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(name, raising=False)
    return path


@pytest.fixture
def windows():
    return FakeWindows()


@pytest.fixture
def vscode(home):
    """VS Code's server folder as captured: a fake server CLI and the Claude Code extension."""
    server = home / ".vscode-server"
    extensions = server / "extensions"
    cli = server / "bin" / "f1e2d3c4b5a69788" / "bin" / "code-server"
    _write_executable(cli, FAKE_CODE_SERVER.replace("__EXTENSIONS__", str(extensions)))
    claude = extensions / "anthropic.claude-code-2.1.327-linux-x64"
    (claude / "webview").mkdir(parents=True)
    shutil.copyfile(STYLESHEET_FIXTURE, claude / "webview" / "index.css")
    manifest = {"publisher": "Anthropic", "name": "claude-code", "version": "2.1.327"}
    (claude / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    return server


@pytest.fixture
def add_claude_code_build(vscode):
    """Lay down another Claude Code build, as an extension update would; returns its stylesheet."""

    def add(version):
        build = vscode / "extensions" / f"anthropic.claude-code-{version}-linux-x64"
        (build / "webview").mkdir(parents=True)
        shutil.copyfile(STYLESHEET_FIXTURE, build / "webview" / "index.css")
        manifest = {"publisher": "Anthropic", "name": "claude-code", "version": version}
        (build / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
        return build / "webview" / "index.css"

    return add


@pytest.fixture
def checkout(tmp_path, home):
    """A git repository's primary working tree holding the tools and the shared folder."""
    root = tmp_path / "epf3-skills"
    ignore = shutil.ignore_patterns("__pycache__")
    for tool in TOOL_NAMES:
        shutil.copytree(REPO / "tools" / tool, root / "tools" / tool, ignore=ignore)
    shutil.copytree(REPO.joinpath(*SHARED_PARTS), root.joinpath(*SHARED_PARTS), ignore=ignore)
    _git("init", "-q", str(root))
    _git("-C", str(root), "add", "-A")
    _git("-C", str(root), "commit", "-q", "-m", "tools")
    return root.resolve()


@pytest.fixture
def linked_worktree(tmp_path, checkout):
    path = tmp_path / "linked-worktree"
    _git("-C", str(checkout), "worktree", "add", "-q", "--detach", str(path))
    return path.resolve()


@pytest.fixture
def load_tool(home, windows, monkeypatch):
    """Load tools/<tool>/<script>.py from a working tree, HOME already pointed at `home`."""

    def load(root, tool, script="install"):
        _forget_tool_local_modules()
        folder = root / "tools" / tool
        monkeypatch.syspath_prepend(str(root.joinpath(*SHARED_PARTS)))
        monkeypatch.syspath_prepend(str(folder))
        name = "epf3_tool_install_" + tool.replace("-", "_") + "_" + script
        spec = importlib.util.spec_from_file_location(name, folder / f"{script}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _fake_the_windows_side(module, windows, monkeypatch)
        return module

    yield load
    _forget_tool_local_modules()


@pytest.fixture
def run_main(monkeypatch):
    """Run a loaded installer's main() with the given arguments; returns the exit code or None."""

    def run(module, *args):
        monkeypatch.setattr(sys, "argv", [str(module.__file__), *args])
        try:
            module.main()
        except SystemExit as stop:
            return stop.code
        return None

    return run


@pytest.fixture
def run_hook(home):
    """Run a hook command the way Claude Code does: through a shell, hook payload on stdin."""

    def run(command):
        environment = {"HOME": str(home), "PATH": os.environ["PATH"]}
        return subprocess.run(
            ["bash", "-c", command],
            env=environment,
            input="{}",
            text=True,
            capture_output=True,
            check=False,
        )

    return run


@pytest.fixture
def settings_path(home):
    return home / ".claude" / "settings.json"


@pytest.fixture
def write_settings_json(settings_path):
    def write(settings):
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(settings, indent=2), encoding="utf-8")

    return write


@pytest.fixture
def read_settings(settings_path):
    def read():
        return json.loads(settings_path.read_text(encoding="utf-8"))

    return read


@pytest.fixture
def hook_commands():
    """Every hook command in a settings dict as sorted (event, command) pairs."""

    def commands(settings):
        return sorted(
            (event, entry.get("command", ""))
            for event, groups in settings.get("hooks", {}).items()
            for group in groups
            for entry in group.get("hooks", [])
        )

    return commands


@pytest.fixture
def other_group():
    return OTHER_GROUP


@pytest.fixture
def other_command():
    return OTHER_COMMAND


@pytest.fixture
def wsl_notify_config(home):
    return home / ".local" / "share" / "claude-wsl-notify" / "config.json"


@pytest.fixture
def wsl_notify_options(wsl_notify_config):
    """Write wsl-notify's config file with options set against the defaults; returns them."""
    wsl_notify_config.parent.mkdir(parents=True, exist_ok=True)
    wsl_notify_config.write_text(json.dumps(WSL_NOTIFY_OPTIONS, indent=2), encoding="utf-8")
    return WSL_NOTIFY_OPTIONS


@pytest.fixture
def copied_install(home, write_settings_json):
    """Lay down an earlier install of a tool: hooks wired to a script copied into its data folder."""

    def write(tool, with_other=False):
        hooks = _copied_hooks(tool, home)
        extra = [OTHER_GROUP] if with_other else []
        hooks = {**hooks, "PreToolUse": hooks.get("PreToolUse", []) + extra}
        hooks = {event: groups for event, groups in hooks.items() if groups}
        write_settings_json({"hooks": hooks})
        script = home.joinpath(*COPIED_SCRIPTS[tool])
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("# hook script copied here by an earlier install\n", encoding="utf-8")
        return script

    return write


@pytest.fixture
def home_contents(home):
    """Every path under HOME mapped to its bytes (None for a folder)."""

    def snapshot():
        return {
            str(path.relative_to(home)): path.read_bytes() if path.is_file() else None
            for path in sorted(home.rglob("*"))
        }

    return snapshot
