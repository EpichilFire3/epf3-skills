"""The skills installer and both tool installers take hook removal and JSON loading from the one
shared module, skills/setup-skills/shared/settings_file.py.

Spec merge-epf3-tools, Behaviour 27: the shared code lives in a folder named `shared` inside the
setup-skills skill. Behaviour 28: the installers use one shared helper to remove hook entries, each
passing its own test, and one shared JSON loader; hooks that run during sessions do not change to
use shared code. tools/weekly-warning/install.py (#121) is a tool installer like the other two.
"""

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SHARED_MODULE = REPO / "skills" / "setup-skills" / "shared" / "settings_file.py"
TOOLS = REPO / "tools"

INSTALLER_KEYS = ["skills", "wsl-notify", "input-cap", "weekly-warning"]
TOOL_KEYS = ["wsl-notify", "input-cap", "weekly-warning"]

SETUP_PATH = REPO / "skills" / "setup-skills" / "setup.py"

# Scripts that run as hooks during sessions (and machine.py, which session hooks import).
# Behaviour 28: these do not change to use shared code.
SESSION_HOOKS = [
    "skills/clean-room/hooks/guard-quarantine.py",
    "skills/diagnose/hooks/check-debug-tags.py",
    "skills/implement-tests/hooks/check-test-hygiene.py",
    "skills/implement-tests/hooks/guard-implementer-tests.py",
    "skills/implement-tests/hooks/guard-test-author.py",
    "skills/one-shot/hooks/run_guard.py",
    "skills/recover/hooks/journal.py",
    "skills/setup-skills/hooks/context-nudge.py",
    "skills/setup-skills/hooks/edit-counter.py",
    "skills/setup-skills/hooks/guard-dispatch.py",
    "skills/setup-skills/hooks/guard-limits.py",
    "skills/setup-skills/hooks/machine.py",
    "skills/setup-skills/hooks/session-brief.py",
    "skills/setup-skills/hooks/suite-advice.py",
    "skills/setup-skills/hooks/sweep.py",
    "skills/ship/hooks/guard-git.py",
    "tools/input-cap/patch.py",
    "tools/wsl-notify/hook/notify.py",
]

INSTALLER_SOURCES = {
    "skills_setup": SETUP_PATH,
    "wsl_notify_install": TOOLS / "wsl-notify" / "install.py",
    "wsl_notify_common": TOOLS / "wsl-notify" / "_common.py",
    "input_cap_install": TOOLS / "input-cap" / "install.py",
}


def _tree(path):
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _code_file(function):
    return Path(function.__code__.co_filename).resolve()


def _called_name(call):
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _calls_in(node):
    return [child for child in ast.walk(node) if isinstance(child, ast.Call)]


def _function(tree, name):
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name
    ][0]


def _argument_names(call):
    values = list(call.args) + [keyword.value for keyword in call.keywords]
    return {value.id for value in values if isinstance(value, ast.Name)}


def _is_json_attribute(func, attr):
    return (
        isinstance(func, ast.Attribute)
        and func.attr == attr
        and isinstance(func.value, ast.Name)
        and func.value.id == "json"
    )


def _reads_a_file(node):
    return isinstance(node, ast.Call) and _called_name(node) in {"read", "read_text"}


def _direct_json_file_reads(tree):
    """Line numbers of json.load(...) and json.loads(<something>.read() / .read_text())."""
    lines = []
    for call in _calls_in(tree):
        if _is_json_attribute(call.func, "load"):
            lines.append(call.lineno)
        if _is_json_attribute(call.func, "loads") and call.args and _reads_a_file(call.args[0]):
            lines.append(call.lineno)
    return lines


def _imported_modules(tree):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("key", INSTALLER_KEYS, ids=INSTALLER_KEYS)
def test_installer_takes_strip_hooks_from_the_shared_folder(load_installer, key):
    installer = load_installer(key)

    assert _code_file(installer.strip_hooks) == SHARED_MODULE


@pytest.mark.parametrize("key", INSTALLER_KEYS, ids=INSTALLER_KEYS)
def test_installer_takes_load_json_from_the_shared_folder(load_installer, key):
    installer = load_installer(key)

    assert _code_file(installer.load_json) == SHARED_MODULE


@pytest.mark.parametrize("tool", TOOL_KEYS, ids=TOOL_KEYS)
def test_tool_strip_ours_removes_entries_through_strip_hooks(tool):
    strip_ours = _function(_tree(TOOLS / tool / "install.py"), "strip_ours")

    called = {_called_name(call) for call in _calls_in(strip_ours)}

    assert "strip_hooks" in called


def test_skills_installer_passes_is_our_hook_to_strip_hooks():
    calls = [call for call in _calls_in(_tree(SETUP_PATH)) if _called_name(call) == "strip_hooks"]

    passed = set().union(*(_argument_names(call) for call in calls))

    assert "is_our_hook" in passed


@pytest.mark.parametrize(
    "source", list(INSTALLER_SOURCES.values()), ids=list(INSTALLER_SOURCES.keys())
)
def test_installer_reads_no_json_file_except_through_load_json(source):
    direct_reads = _direct_json_file_reads(_tree(source))

    assert direct_reads == []


@pytest.mark.parametrize("hook", SESSION_HOOKS, ids=SESSION_HOOKS)
def test_session_hook_does_not_import_shared_code(hook):
    imported = _imported_modules(_tree(REPO / hook))

    assert "settings_file" not in imported
