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
focus markers, expected failures, sleeps standing in for waits, suppressions,
and swallowing handlers around assertions. A skip is banned unless it carries
a skip licence: its reason, the arguments of the skip call, cites a spec item
in the form of a ticket's Covers line (`Behaviour 15`, `Failure 27, 28`). Every
skip form counts: markers, `.skip` and `skipIf` calls, `importorskip`,
`skipTest`, and a bare imported `skip(...)`. Run as the Stop hook, or as a
command with no `--covers`, the check reads the form only. As a command with
`--covers "<the ticket's Covers text>"` (run-tests' test-unslop pass) it also
reports a skip citing an item the ticket does not cover. A wall-clock read is
banned too, unless a clock freeze surrounds it in the same file: a freeze_time
or time_machine.travel context manager or decorator, the freezer fixture, an
earlier monkeypatch.setattr of the clock function it calls, an earlier
useFakeTimers or setSystemTime in the same test or hook, or a freeze in the
test's setup (a freezing beforeEach/beforeAll covers its describe block; a
freezing pytest fixture covers the tests that request it). A fixture or hook
gets no exemption of its own. A freeze entered in an imported helper is not
seen. run-tests' sensor 6 runs this same script, so the stop check and the
sensor flag the same lines.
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
    (r"\b(it|test)\.todo\(", "todo test"),
    (r"\b(it|test)\.fails\(", "expected-failure test (.fails)"),
    (r"pytest\.mark\.xfail", "pytest xfail marker"),
    (r"pytest\.xfail\(", "pytest.xfail call"),
    (r"unittest\.expectedFailure", "unittest expectedFailure"),
    (r"\btime\.sleep\(", "time.sleep in a test"),
    (r"\basyncio\.sleep\(", "asyncio.sleep in a test"),
    (r"new Promise\(\s*\(?\s*r\w*\s*\)?\s*=>\s*setTimeout", "setTimeout used as a wait"),
    (r"#\s*noqa|#\s*type:\s*ignore", "python suppression"),
    (r"eslint-disable|@ts-ignore|@ts-expect-error", "typescript suppression"),
    (r"\bas any\b|as unknown as", "any cast"),
    (r"\bassert True\b|expect\(true\)\.toBe\(true\)", "vacuous assertion"),
    (r"^\s*(import|from)\s+.*\b(src|app)\b.*\b(_private|internal)\b", "import of a private module"),
]
SKIPS = [
    (r"\b(it|test|describe)(\.\w+)*\.skip\b", "skipped test (.skip)"),
    (r"\b(it|test|describe)(\.\w+)*\.(skipIf|runIf)\b", "conditional skip (skipIf or runIf)"),
    (r"\b(xit|xtest|xdescribe)\(", "skipped test (x-prefix)"),
    (r"pytest\.mark\.skip\w*", "pytest skip marker"),
    (r"pytest\.skip\(", "pytest.skip call"),
    (r"unittest\.skip\w*", "unittest skip"),
    (r"\bimportorskip\(", "skip on a missing import (importorskip)"),
    (r"\b(skipTest|this\.skip)\(", "skip call of the test case itself"),
    (r"(?<![\w.])(skip|skipIf|skipUnless)\(|^\s*@(skip|skipIf|skipUnless)\b", "bare imported skip call"),
]
SPEC_ITEM = re.compile(r"\b(Behaviour|Failure)\s+(\d+(?:\s*,\s*\d+)*)")
WALL_CLOCK = re.compile(r"datetime\.now\(|date\.today\(|time\.time\(|Date\.now\(|new Date\(\)")
FREEZE_CALL = re.compile(r"\b(useFakeTimers|setSystemTime)\(")
TS_BLOCK_OPEN = re.compile(r"^(\s*)(describe|it|test|beforeEach|beforeAll|afterEach|afterAll)(\.\w+)*\(")
CLOCK_NAME = {"datetime.now(": "now", "date.today(": "today", "time.time(": "time"}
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


def is_freeze(node) -> bool:
    """A freeze_time or time_machine.travel expression, bare or called."""
    target = node.func if isinstance(node, ast.Call) else node
    if isinstance(target, ast.Name):
        return target.id == "freeze_time"
    if isinstance(target, ast.Attribute):
        owner = target.value
        owner_name = owner.id if isinstance(owner, ast.Name) else getattr(owner, "attr", "")
        return target.attr == "freeze_time" or (target.attr == "travel" and owner_name == "time_machine")
    return False


def is_fixture_decorator(node) -> bool:
    """The pytest fixture decorator itself, bare or called: fixture, pytest.fixture, with or without ()."""
    target = node.func if isinstance(node, ast.Call) else node
    return (isinstance(target, ast.Name) and target.id == "fixture") or (
        isinstance(target, ast.Attribute) and target.attr == "fixture")


def arg_names(fn) -> set:
    args = fn.args
    return {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs}


def fixture_name(fn) -> str:
    for dec in fn.decorator_list:
        if is_fixture_decorator(dec) and isinstance(dec, ast.Call):
            for kw in dec.keywords:
                if kw.arg == "name" and isinstance(kw.value, ast.Constant):
                    return str(kw.value.value)
    return fn.name


def enters_freeze(fn) -> bool:
    """A function that freezes the clock for what it yields or returns: the freezer fixture, a freeze
    decorator, or a freeze context manager around a yield or return."""
    if "freezer" in arg_names(fn) or any(is_freeze(d) for d in fn.decorator_list):
        return True
    for node in ast.walk(fn):
        if isinstance(node, (ast.With, ast.AsyncWith)) and any(is_freeze(i.context_expr) for i in node.items):
            if any(isinstance(n, (ast.Yield, ast.YieldFrom, ast.Return)) for b in node.body for n in ast.walk(b)):
                return True
    return False


def patched_name(call):
    """The clock function a monkeypatch.setattr call names, matched by the function's name, or None."""
    func = call.func
    if not (isinstance(func, ast.Attribute) and func.attr == "setattr"
            and isinstance(func.value, ast.Name) and func.value.id == "monkeypatch"):
        return None
    first = call.args[0] if call.args else None
    second = call.args[1] if len(call.args) > 1 else None
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return first.value.split(".")[-1]
    if isinstance(second, ast.Constant) and isinstance(second.value, str):
        return second.value
    return None


def python_unfrozen(source: str, reads: dict):
    """The lines of `reads` (line -> clock function names) with no clock freeze in the file."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set(reads)
    functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    frozen = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.With, ast.AsyncWith)) and any(is_freeze(i.context_expr) for i in node.items):
            frozen.update(range(node.body[0].lineno, node.end_lineno + 1))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and any(
            is_freeze(d) for d in node.decorator_list
        ):
            frozen.update(range(node.lineno, node.end_lineno + 1))
    freezing = {fixture_name(f) for f in functions
                if any(is_fixture_decorator(d) for d in f.decorator_list) and enters_freeze(f)}
    freezing.add("freezer")
    grew = True
    while grew:
        grew = False
        for fn in functions:
            if any(is_fixture_decorator(d) for d in fn.decorator_list) and arg_names(fn) & freezing \
                    and fixture_name(fn) not in freezing:
                freezing.add(fixture_name(fn))
                grew = True
    for fn in functions:
        used = arg_names(fn)
        for dec in fn.decorator_list:
            if isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") == "usefixtures":
                used |= {a.value for a in dec.args if isinstance(a, ast.Constant)}
        if used & freezing:
            frozen.update(range(fn.lineno, fn.end_lineno + 1))
    patches = []
    for fn in functions:
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and patched_name(node):
                patches.append((fn.lineno, fn.end_lineno, node.lineno, patched_name(node)))
    out = set()
    for lineno, names in reads.items():
        if lineno in frozen:
            continue
        if all(any(lo <= lineno <= hi and at < lineno and got == name for lo, hi, at, got in patches)
               for name in names):
            continue
        out.add(lineno)
    return out


def block_end(lines: list, start: int, indent: str) -> int:
    line = lines[start - 1]
    if line.count("(") <= line.count(")") and line.count("{") <= line.count("}"):
        return start
    close = re.compile(r"^" + indent + r"\}\s*[,)]")
    return next((n for n in range(start + 1, len(lines) + 1) if close.match(lines[n - 1])), start)


def ts_unfrozen(source: str, reads: dict):
    """The lines of `reads` with no clock freeze in the file: after useFakeTimers or setSystemTime
    earlier in the same test or hook, or in a test covered by a freezing beforeEach/beforeAll."""
    lines = source.splitlines()
    blocks = []
    for start, line in enumerate(lines, 1):
        opened = TS_BLOCK_OPEN.match(line)
        if opened:
            blocks.append((start, block_end(lines, start, opened.group(1)), opened.group(2)))
    frozen = set()
    for at, line in enumerate(lines, 1):
        if not FREEZE_CALL.search(line):
            continue
        inner = [b for b in blocks if b[2] != "describe" and b[0] <= at <= b[1]]
        if not inner:
            continue
        lo, hi, kind = min(inner, key=lambda b: b[1] - b[0])
        frozen.update(range(at + 1, hi + 1))
        if kind in ("beforeEach", "beforeAll"):
            scopes = [b for b in blocks if b[2] == "describe" and b[0] <= lo and hi <= b[1]]
            s_lo, s_hi = (min(scopes, key=lambda b: b[1] - b[0])[:2]) if scopes else (1, len(lines))
            for b_lo, b_hi, b_kind in blocks:
                if b_kind in ("it", "test") and s_lo <= b_lo and b_hi <= s_hi:
                    frozen.update(range(b_lo, b_hi + 1))
    return {n for n in reads if n not in frozen}


def unfrozen_reads(path: str, source: str) -> list:
    """The lines whose wall-clock read has no clock freeze around it in the file."""
    reads = {}
    for lineno, line in enumerate(source.splitlines(), 1):
        if WALL_CLOCK.search(line):
            reads[lineno] = {CLOCK_NAME.get(m.group(0), "") for m in WALL_CLOCK.finditer(line)}
    if not reads:
        return []
    bad = python_unfrozen(source, reads) if path.endswith(".py") else ts_unfrozen(source, reads)
    return sorted(bad)


def spec_items(text: str) -> set:
    """The (kind, number) pairs a text cites, in the form of a Covers line: `Behaviour 10, 11, Failure 27`."""
    return {(m.group(1), int(n)) for m in SPEC_ITEM.finditer(text) for n in re.findall(r"\d+", m.group(2))}


JS_SKIP_NAME = re.compile(r"""[\w.]+(?:\([^()]*\))?\s*\(\s*(['"`])(?:\\.|(?!\1).)*\1""")


def skip_reason(path: str, lines: list, at: int, col: int) -> str:
    """The reason of the skip starting at lines[at][col:]. A Python skip: its call's parentheses and
    the rest of the line they close on. A JavaScript or TypeScript skip: its test name, never the
    body its call closes after; the rest of its own line when the name is not a literal on it."""
    if not path.endswith(".py"):
        rest = lines[at][col:]
        named = JS_SKIP_NAME.match(rest)
        return (named.group(0) if named else rest) + "\n"
    text, depth = "", 0
    for line in lines[at:at + 10]:
        chunk = line[col:]
        col = 0
        text += chunk + "\n"
        for ch in chunk:
            depth += (ch == "(") - (ch == ")")
        if depth <= 0:
            break
    return text


def skip_finding(path: str, lineno: int, label: str, reason: str, covers) -> str:
    cited = spec_items(reason)
    if not cited:
        return (f"{path}:{lineno}: {label} without a skip licence "
                "(its reason must cite a spec item, as Behaviour <n> or Failure <n>)")
    uncovered = sorted(cited - covers) if covers is not None else []
    if uncovered:
        names = ", ".join(f"{kind} {n}" for kind, n in uncovered)
        return f"{path}:{lineno}: {label} cites {names}, which the ticket does not cover"
    return ""


def token_findings(path: str, source: str, covers=None) -> list:
    out = []
    refused = set(unfrozen_reads(path, source))
    lines = source.splitlines()
    for lineno, line in enumerate(lines, 1):
        if lineno in refused:
            out.append(f"{path}:{lineno}: wall-clock read outside a clock freeze")
        hit = next(((m, label) for pattern, label in SKIPS if (m := re.search(pattern, line))), None)
        if hit:
            reason = skip_reason(path, lines, lineno - 1, hit[0].start())
            out.extend(filter(None, [skip_finding(path, lineno, hit[1], reason, covers)]))
        for pattern, label in BANNED:
            if re.search(pattern, line):
                out.append(f"{path}:{lineno}: {label}")
    return out


def check(path: str, covers=None) -> list:
    try:
        with open(path, encoding="utf-8") as fh:
            source = fh.read()
    except OSError as err:
        return [f"{path}: unreadable: {err}"]
    findings = token_findings(path, source, covers)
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
    args = sys.argv[1:]
    covers = None
    if "--covers" in args:
        at = args.index("--covers")
        covers = spec_items(" ".join(args[at + 1:at + 2]))
        del args[at:at + 2]
    if args:
        files = args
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

    findings = [f for path in files for f in check(path, covers)]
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
