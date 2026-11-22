#!/usr/bin/env python3
"""Stop guard for the test-author subagent, and a sensor for run-tests.

As a Stop hook (agents/test-author.md) it scans every added or modified test
file in the working tree and blocks the agent from finishing while any of
them carries a banned token or a test function without an assertion. The
reason lists each finding; the agent fixes and stops again.

As a command (`python3 check-test-hygiene.py <file>...`) it prints the same
findings for the files named and exits 1 when there are any, which is how
run-tests runs it over a branch.

Tokens are banned because each one is a way to be green without testing:
focus and skip markers, expected failures, sleeps standing in for waits,
suppressions, and swallowing handlers around assertions. A wall-clock read is
banned too, unless it sits inside a pinned-time fixture: a pytest fixture
function, or a beforeEach/beforeAll block. run-tests' sensor 6 runs this same
script, so the stop check and the sensor flag the same lines.
"""
import ast
import importlib.util
import json
import os
import re
import subprocess
import sys

BANNED = [
    (r"\.only\(", "focused test (.only)"),
    (r"\b(it|test|describe)\.skip\(", "skipped test (.skip)"),
    (r"\b(xit|xtest|xdescribe)\(", "skipped test (x-prefix)"),
    (r"\b(it|test)\.todo\(", "todo test"),
    (r"\b(it|test)\.fails\(", "expected-failure test (.fails)"),
    (r"pytest\.mark\.(skip|skipif|xfail)", "pytest skip or xfail marker"),
    (r"pytest\.(skip|xfail)\(", "pytest.skip or pytest.xfail call"),
    (r"unittest\.(skip|expectedFailure)", "unittest skip or expectedFailure"),
    (r"\btime\.sleep\(", "time.sleep in a test"),
    (r"\basyncio\.sleep\(", "asyncio.sleep in a test"),
    (r"new Promise\(\s*\(?\s*r\w*\s*\)?\s*=>\s*setTimeout", "setTimeout used as a wait"),
    (r"#\s*noqa|#\s*type:\s*ignore", "python suppression"),
    (r"eslint-disable|@ts-ignore|@ts-expect-error", "typescript suppression"),
    (r"\bas any\b|as unknown as", "any cast"),
    (r"\bassert True\b|expect\(true\)\.toBe\(true\)", "vacuous assertion"),
    (r"^\s*(import|from)\s+.*\b(src|app)\b.*\b(_private|internal)\b", "import of a private module"),
]
WALL_CLOCK = re.compile(r"datetime\.now\(|date\.today\(|time\.time\(|Date\.now\(|new Date\(\)")
TS_FIXTURE_OPEN = re.compile(r"^(\s*)(beforeEach|beforeAll)\(")
TEST_PATHS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-implementer-tests.py")
CODE_FILE = re.compile(r"\.(py|ts|tsx|js|jsx|mts|cts)$")
PY_ASSERTS = ("assert", "raises", "fail", "approx", "assertEqual", "assertTrue",
              "assertRaises", "assertIn", "assertIs", "assertAlmostEqual", "assertDictEqual")


def python_findings(path: str, source: str) -> list:
    out = []
    try:
        tree = ast.parse(source)
    except SyntaxError as err:
        return [f"{path}:{err.lineno}: syntax error: {err.msg}"]
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            body_src = ast.get_source_segment(source, node) or ""
            if not any(tok in body_src for tok in PY_ASSERTS):
                out.append(f"{path}:{node.lineno}: {node.name} has no assertion")
            for sub in ast.walk(node):
                if isinstance(sub, ast.Try) and any(
                    isinstance(h.type, ast.Name) and h.type.id in ("Exception", "BaseException")
                    or h.type is None
                    for h in sub.handlers
                ):
                    out.append(f"{path}:{sub.lineno}: broad except inside {node.name}")
    return out


def is_fixture_decorator(node) -> bool:
    """The pytest fixture decorator itself, bare or called: fixture, pytest.fixture, with or without ()."""
    if isinstance(node, ast.Call):
        node = node.func
    return (isinstance(node, ast.Name) and node.id == "fixture") or (
        isinstance(node, ast.Attribute) and node.attr == "fixture")


def fixture_lines(path: str, source: str) -> set:
    """Line numbers inside a pinned-time fixture, where a clock read sets the time up."""
    lines = source.splitlines()
    inside = set()
    if path.endswith(".py"):
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return inside
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                is_fixture_decorator(d) for d in node.decorator_list
            ):
                inside.update(range(node.lineno, node.end_lineno + 1))
        return inside
    for start, line in enumerate(lines, 1):
        opened = TS_FIXTURE_OPEN.match(line)
        if not opened:
            continue
        if line.count("(") <= line.count(")") and line.count("{") <= line.count("}"):
            inside.add(start)
            continue
        close = re.compile(r"^" + opened.group(1) + r"\}\s*[,)]")
        end = next((n for n in range(start, len(lines) + 1) if n > start and close.match(lines[n - 1])), start)
        inside.update(range(start, end + 1))
    return inside


def token_findings(path: str, source: str) -> list:
    out = []
    pinned = fixture_lines(path, source)
    for lineno, line in enumerate(source.splitlines(), 1):
        if WALL_CLOCK.search(line) and lineno not in pinned:
            out.append(f"{path}:{lineno}: wall-clock read outside a pinned-time fixture")
        for pattern, label in BANNED:
            if re.search(pattern, line):
                out.append(f"{path}:{lineno}: {label}")
    return out


def check(path: str) -> list:
    try:
        with open(path, encoding="utf-8") as fh:
            source = fh.read()
    except OSError as err:
        return [f"{path}: unreadable: {err}"]
    findings = token_findings(path, source)
    if path.endswith(".py"):
        findings += python_findings(path, source)
    return findings


def load_module(path, name):
    """A sibling hook script as a module; the skills are linked, so no __pycache__ is written."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def is_test_source(name: str, rules) -> bool:
    """A test path by the guards' rules that is also code: fixtures and snapshots under a test
    directory are not scanned."""
    parts = name.split("/")
    return bool(CODE_FILE.search(name)) and (
        any(p in rules.TEST_DIRS for p in parts[:-1]) or bool(rules.TEST_BASENAME.match(parts[-1])))


def changed_test_files(cwd: str, rules) -> list:
    try:
        status = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=cwd, capture_output=True, text=True, check=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    files = []
    for line in status.splitlines():
        if not line or line[0] == "D":
            continue
        name = line[3:].split(" -> ")[-1]
        if is_test_source(name, rules):
            files.append(os.path.join(cwd, name))
    return files


def main() -> None:
    if len(sys.argv) > 1:
        files = sys.argv[1:]
        as_hook = False
        cwd = os.getcwd()
    else:
        try:
            event = json.load(sys.stdin)
        except json.JSONDecodeError:
            event = {}
        cwd = event.get("cwd") or os.getcwd()
        files = changed_test_files(cwd, load_module(TEST_PATHS, "guard_implementer_tests"))
        as_hook = True

    findings = [f for path in files for f in check(path)]
    if not findings:
        sys.exit(0)
    text = "\n".join(findings)
    if as_hook:
        sys.stderr.write("Test hygiene findings; fix each before finishing:\n" + text + "\n")
        sys.exit(2)
    print(text)
    sys.exit(1)


if __name__ == "__main__":
    main()
