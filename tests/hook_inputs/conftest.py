"""Harness for the shared hook event model and the lint that keeps every hook input inside it.

Spec dispatch-binding-and-test-edits, Behaviour 19 to 21; ticket DBT-01, criterion 7. The seams:

- tests/hook_event_model.py, the one shared model of the hook inputs and their orders, loaded by
  path the way the conftests load each other;
- the test sources under tests/, read as Python syntax trees: a hook input is built wherever the
  `hook_event_name` key is constructed (a dict literal key, a keyword argument, a subscript
  store), and the model is the only file allowed to construct it (ledger, Rulings).
"""

import ast
import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TESTS = REPO / "tests"
MODEL = TESTS / "hook_event_model.py"
EVENT_KEY = "hook_event_name"


@pytest.fixture
def event_model():
    """tests/hook_event_model.py loaded as a module by its path."""
    spec = importlib.util.spec_from_file_location("hook_inputs_event_model", MODEL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _builds_event_key(node):
    """True when the node constructs the hook event name key."""
    dict_key = isinstance(node, ast.Dict) and any(
        isinstance(key, ast.Constant) and key.value == EVENT_KEY for key in node.keys
    )
    keyword = isinstance(node, ast.keyword) and node.arg == EVENT_KEY
    stored = (
        isinstance(node, ast.Subscript)
        and isinstance(node.ctx, ast.Store)
        and isinstance(node.slice, ast.Constant)
        and node.slice.value == EVENT_KEY
    )
    return dict_key or keyword or stored


def hand_built_lines(source):
    """The line numbers at which `source` builds a hook input itself."""
    return sorted({node.lineno for node in ast.walk(ast.parse(source)) if _builds_event_key(node)})


@pytest.fixture
def hand_built():
    """The line numbers at which a Python source builds a hook input itself."""
    return hand_built_lines


@pytest.fixture
def python_sources():
    """Every Python file under tests/ except the shared model, as paths relative to the repo."""
    return sorted(str(path.relative_to(REPO)) for path in TESTS.rglob("*.py") if path != MODEL)
