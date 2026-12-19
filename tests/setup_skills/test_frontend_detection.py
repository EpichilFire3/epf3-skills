"""Files under a test folder do not make a repo a UI repo (#209).

Seam: setup.py's frontend_signal(repo), which gives the reason a repo ships a UI, or None. Each case is a
git repo whose files are tracked, since the detection reads tracked paths only.
"""

import importlib.util
import subprocess
from pathlib import Path

import pytest

SETUP_PATH = Path(__file__).resolve().parents[2] / "skills" / "setup-skills" / "setup.py"

_spec = importlib.util.spec_from_file_location("setup_skills_frontend_detection", SETUP_PATH)
setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup)

UI_FILES = {
    "page-and-stylesheet": {"site/index.html": "<p>hi</p>", "site/style.css": "p{}"},
    "component": {"src/App.tsx": "export {}"},
    "package": {"web/package.json": '{"dependencies": {"react": "19"}}'},
}


@pytest.fixture
def signal_of(tmp_path, monkeypatch):
    monkeypatch.delenv("EPF3_FRONTEND", raising=False)

    def run(files):
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        for name, text in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
        return setup.frontend_signal(tmp_path)

    return run


@pytest.mark.parametrize("kind", UI_FILES)
def test_ui_files_outside_a_test_folder_make_a_ui_repo(signal_of, kind):
    assert signal_of(UI_FILES[kind]) is not None


@pytest.mark.parametrize("folder", ["tests", "test", "packages/web/__tests__"])
@pytest.mark.parametrize("kind", UI_FILES)
def test_ui_files_under_a_test_folder_do_not(signal_of, kind, folder):
    assert signal_of({f"{folder}/{name}": text for name, text in UI_FILES[kind].items()}) is None


def test_a_stylesheet_under_a_test_folder_does_not_complete_a_page(signal_of):
    assert signal_of({"docs/report.html": "<p>hi</p>", "tests/theme.css": "p{}"}) is None
