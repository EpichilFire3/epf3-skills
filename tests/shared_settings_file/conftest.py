"""Loading the skills installer and the two epf3 tool installers for the shared-code tests.

Spec merge-epf3-tools, Behaviour 27 and 28: the shared code lives in skills/setup-skills/shared,
and the skills installer and both tool installers take the hook-removal helper and the JSON
loader from it. Each installer is loaded from its file with HOME pointed at a temporary folder,
because the tool installers read the home folder at import time and the tests must not touch the
real Claude Code settings.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SHARED = REPO / "skills" / "setup-skills" / "shared"
SHARED_MODULE = SHARED / "settings_file.py"
TOOLS = REPO / "tools"

INSTALLERS = {
    "skills": REPO / "skills" / "setup-skills" / "setup.py",
    "wsl-notify": TOOLS / "wsl-notify" / "install.py",
    "input-cap": TOOLS / "input-cap" / "install.py",
    "weekly-warning": TOOLS / "weekly-warning" / "install.py",
}

# Modules the tool installers import from their own folder. Every tool carries an install.py, so
# a copy cached by one test must not answer another tool's import.
TOOL_LOCAL_MODULES = ("_common", "install", "uninstall", "patch", "detect", "build_vsix")


def _forget_tool_local_modules():
    for name in TOOL_LOCAL_MODULES:
        sys.modules.pop(name, None)


@pytest.fixture
def load_installer(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.syspath_prepend(str(SHARED))

    def load(key):
        path = INSTALLERS[key]
        _forget_tool_local_modules()
        monkeypatch.syspath_prepend(str(path.parent))
        name = "epf3_shared_code_" + key.replace("-", "_") + "_installer"
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    yield load
    _forget_tool_local_modules()
