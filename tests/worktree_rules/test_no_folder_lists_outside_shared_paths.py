"""No hook or script keeps its own working-folder list, folder regex or main-checkout lookup.

Spec epf3-root, Behaviour 5: every hook and script that needs a working path, the working root,
the worktree root, a working folder name or the main checkout takes it from one shared definition.
Technical constraint: rules out a folder list or regex of folder names kept separately in any hook
or script, and the separate main-checkout lookups. Ticket ER-01, criterion 2.

The seam is the source of every Python file under skills/ that names one today (bundle), read as
text and parsed: its string constants, docstrings left out, f-string parts included. The shared
definition, skills/setup-skills/hooks/paths.py, is the one file allowed to name them. The folder
names are today's working folders (the epf3 block of .gitignore lines, `.spec` left out because
`.spec` is also a test-file suffix the test guards name) and the worktree root;
git's common directory is how the main checkout is found (Behaviour 7).
"""

import ast
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

HOOKS_AND_SCRIPTS = [
    "skills/setup-skills/hooks/edit-counter.py",
    "skills/setup-skills/hooks/session-brief.py",
    "skills/setup-skills/hooks/guard-dispatch.py",
    "skills/setup-skills/hooks/sweep.py",
    "skills/setup-skills/hooks/machine.py",
    "skills/setup-skills/setup.py",
    "skills/setup-skills/epf3-slot.py",
    "skills/recover/hooks/journal.py",
    "skills/one-shot/hooks/run_guard.py",
    "skills/one-shot/preflight.py",
    "skills/setup-tools/tools.py",
    "skills/implement-tests/hooks/guard-test-author.py",
    "skills/implement-tests/hooks/guard-implementer-tests.py",
    "skills/diagnose/hooks/check-debug-tags.py",
]

WORKING_FOLDERS = {
    ".brainstorm",
    ".research",
    ".experiment",
    ".recon",
    ".implement",
    ".implement-tests",
    ".run-tests",
    ".wizard",
    ".devops",
    ".ship",
    ".diagnose",
    ".dispatch",
    ".oneshot",
    ".worktrees",
}

FOLDER_REGEX = re.compile(
    r"\\\.(brainstorm|research|experiment|recon|implement|implement-tests|run-tests|wizard|"
    r"devops|ship|diagnose|dispatch|oneshot|worktrees)\b"
)

MAIN_CHECKOUT_LOOKUP = "--git-common-dir"


def _docstring_nodes(tree):
    holders = [tree] + [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]
    return {
        id(holder.body[0].value)
        for holder in holders
        if holder.body
        and isinstance(holder.body[0], ast.Expr)
        and isinstance(holder.body[0].value, ast.Constant)
        and isinstance(holder.body[0].value.value, str)
    }


def _string_constants(relative):
    """(line, value) of every string constant of the file that is not a docstring."""
    tree = ast.parse((REPO / relative).read_text(encoding="utf-8"), filename=relative)
    docstrings = _docstring_nodes(tree)
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings
    ]


@pytest.mark.parametrize("relative", HOOKS_AND_SCRIPTS, ids=HOOKS_AND_SCRIPTS)
def test_hook_or_script_names_no_working_folder_outside_the_shared_definition(relative):
    named = [(line, value) for line, value in _string_constants(relative) if value.strip("/") in WORKING_FOLDERS]

    assert named == []


@pytest.mark.parametrize("relative", HOOKS_AND_SCRIPTS, ids=HOOKS_AND_SCRIPTS)
def test_hook_or_script_holds_no_working_folder_regex(relative):
    patterns = [(line, value) for line, value in _string_constants(relative) if FOLDER_REGEX.search(value)]

    assert patterns == []


def _is_path_join(node):
    return isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)


def _parent_steps_of_git_dir(scope):
    """Line of each step in `scope` that takes the parent (the dirname) of something that is not a
    joined file path: the step that turns git's common directory into the main checkout."""
    steps = []
    for node in ast.walk(scope):
        if isinstance(node, ast.Attribute) and node.attr in ("parent", "parents"):
            if not _is_path_join(node.value):
                steps.append(node.lineno)
        elif isinstance(node, ast.Call) and node.args:
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name == "dirname" and not _is_path_join(node.args[0]):
                steps.append(node.lineno)
    return steps


def _main_checkout_lookups(relative):
    """(line, value) of each `--git-common-dir` string constant that sits in a function (or the
    module) which also takes the parent of the result: that works out the main checkout from git's
    common directory. Reading files inside git's own directory does not take a parent, so is not one."""
    tree = ast.parse((REPO / relative).read_text(encoding="utf-8"), filename=relative)
    docstrings = _docstring_nodes(tree)
    functions = [
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    lookups = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in docstrings or MAIN_CHECKOUT_LOOKUP not in node.value:
            continue
        enclosing = [
            fn for fn in functions if fn.lineno <= node.lineno <= (fn.end_lineno or fn.lineno)
        ]
        scope = min(enclosing, key=lambda fn: (fn.end_lineno or fn.lineno) - fn.lineno) if enclosing else tree
        if _parent_steps_of_git_dir(scope):
            lookups.append((node.lineno, node.value))
    return lookups


@pytest.mark.parametrize("relative", HOOKS_AND_SCRIPTS, ids=HOOKS_AND_SCRIPTS)
def test_hook_or_script_looks_up_no_main_checkout_of_its_own(relative):
    assert _main_checkout_lookups(relative) == []
