"""Harness for the skip licence in the hygiene check: skills/implement-tests/hooks/check-test-hygiene.py.

Spec dispatch-binding-and-test-edits, Behaviour 15 to 18 and Failure 28. The script is one check with
two runs (the bundle's exported contract):

- the Stop-hook run of the test-author: Claude Code's Stop hook JSON on stdin, from a git working
  tree; it blocks while an added or modified test file carries a finding. It checks a skip licence's
  form only;
- the run inside run-tests' test-unslop pass: `check-test-hygiene.py --covers "<Covers text>"
  <file>...`, which also checks the cited item is one the ticket covers. It prints the findings and
  exits 1 when there are any, else 0. The command without `--covers` reads the form only.

The Stop-hook run, the throwaway git repository and the verdict and line readers are the existing
harness in tests/wall_clock_stop_check/conftest.py, loaded by path, so no test here builds a hook
input of its own. Its runners read a sample as `fixtures/<name>`; an absolute path given instead is
read as is.

Each sample here is a template under fixtures/ with a .txt suffix, holding the token REASON_TEXT
where the skip's reason goes. `sample_with(template, reason)` writes the template with the reason
filled in to a temporary folder and returns that file's absolute path.

The instruction-document reader is the one in tests/implementer_test_change/conftest.py, loaded by
path.
"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


harness = _load("skip_licence_hygiene_harness", _TESTS / "wall_clock_stop_check" / "conftest.py")
docs = _load("skip_licence_doc_reader", _TESTS / "implementer_test_change" / "conftest.py")

home = harness.home
checkout = harness.checkout
stop_check = harness.stop_check
sensor = harness.sensor
stop_verdict = harness.stop_verdict
flagged_lines = harness.flagged_lines
has_sentence_with = docs.has_sentence_with

TEMPLATES = Path(__file__).resolve().parent / "fixtures"
TOKEN = "REASON_TEXT"


@pytest.fixture
def sample_with(tmp_path):
    folder = tmp_path / "samples"
    folder.mkdir()

    def write(template, reason):
        text = (TEMPLATES / template).read_text(encoding="utf-8")
        path = folder / template
        path.write_text(text.replace(TOKEN, reason), encoding="utf-8")
        return str(path)

    return write


@pytest.fixture
def covers_run(checkout):
    """Run `check-test-hygiene.py --covers <covers> <file>` on `sample`, the test-unslop pass's run."""

    def run(sample, covers):
        relative = harness._write_sample(checkout, sample)
        return subprocess.run(
            [sys.executable, str(harness.HYGIENE), "--covers", covers, relative],
            cwd=str(checkout),
            env=dict(os.environ),
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run
