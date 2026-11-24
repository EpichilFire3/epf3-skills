#!/usr/bin/env python3
"""radius: the radius run of a pytest, jest or vitest repo, for the stages that rerun tests. Deterministic,
standard library and git only: the same diff always prints the same block, and no test is collected.

  radius.py --base REV --head REV [--failing ID...]
      Run from inside the repo. Prints the radius block: base and head, each changed file with the
      rule it hit and the number of tests it selected, the always-run additions, the selection with
      the rule of each test, and the pytest command. The stage appends the command's summary line.

Selection is read from the head tree, never the working tree (the `Always-run tests:` line is read
from the head tree's CLAUDE.md):
  test file          changed test bodies, else changed fixtures' users, else the whole file
  conftest           every test in its directory and below; a root conftest (the repo-root one, or one
                     whose directory holds every test file) means all, whether it changed or only a
                     data file or module reaches it
  test helper        the test files that import it, directly or transitively
  source module      the test files that import it, directly or transitively, over every source root
  any module         plus the test files whose text holds its dotted name or repo path
  data file          the test files whose text holds its path or basename, plus the importers of a
                     module whose text does; no match means all. Any other extension, Markdown
                     outside the documentation paths included
  documentation      a README file (no extension, .md, .rst or .txt) at any level, a file under docs/: nothing, unless a test file's text holds
                     its repo path, then it is a data file and selects those tests
  root configuration all

A repo whose root names jest or vitest (a root jest.config.* or vitest.config.*, or a root package.json
that mentions the runner) gets the runner's own related-test selection instead: every changed module and
test file goes to `jest --findRelatedTests <files>` or `vitest related <files> --run`, and the block
prints that command, with the always-run and failing tests given as their files. The runner picks the
tests when it runs, so the Changed line counts the files handed to it, not tests. The rest of the rules
hold, with jest and vitest names:
  runner configuration, TypeScript configuration, package manifest, lockfile, setup file   all
  data file          as above, the importers of a module whose text holds it going to the runner
  deleted module     all: its importers no longer resolve, so the runner cannot find them
"All" is the wide run: a line `Selection  all  <reason>`. A git failure, a file that does not parse
or any other error prints all with the reason, never an empty selection. The selection is `none` only
when the changes reach no test, and says why.
"""
import argparse
import ast
import functools
import json
import posixpath
import re
import shlex
import subprocess
import sys
from typing import NamedTuple

sys.dont_write_bytecode = True

GIT_TIMEOUT = 120
ROOT_CONFIG = {
    "pyproject.toml", "setup.py", "setup.cfg", "tox.ini", "pytest.ini", "noxfile.py", "MANIFEST.in",
    "Pipfile", "Pipfile.lock", "poetry.lock", "uv.lock", "pdm.lock", ".python-version", ".tool-versions",
    "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "tsconfig.json",
}
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)
JS_MANIFEST = re.compile(
    r"(?:^|/)(?:package(?:-lock)?\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?"
    r"|tsconfig[^/]*\.json)$")
JS_RUNNER_CONFIG = re.compile(r"(?:^|/)(?:(?:jest|vitest|vite)\.config\.[^/]+|vitest\.workspace\.[^/]+)$")
JS_MODULE = re.compile(r"\.[cm]?[jt]sx?$")
JS_TEST = re.compile(r"[.-](?:test|spec)\.[cm]?[jt]sx?$")
JS_SETUP = re.compile(r"(?:^|[.-])(?:global-?)?(?:setup|teardown)(?:-?tests?|-?files)?$", re.IGNORECASE)


class SelectAll(Exception):
    """The selector cannot answer narrowly; the message is the reason."""


class Fixture(NamedTuple):
    dump: str
    autouse: bool
    uses: frozenset


class TestEntry(NamedTuple):
    dump: str
    uses: frozenset


class Pick(NamedTuple):
    rule: str  # the rule name, as the Changed line prints it
    label: str  # the rule with its detail, as the Selection line prints it
    test_id: str


class Parts(NamedTuple):
    tests: dict  # "name" or "Class::name" -> TestEntry
    fixtures: dict
    rest: list  # every other top-level statement, dumped; a class contributes its header only
    module_uses: frozenset


def git(*args, stdin=None):
    done = subprocess.run(["git", *args], capture_output=True, input=stdin, timeout=GIT_TIMEOUT)
    if done.returncode:
        raise SelectAll(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def read_blobs(rev, paths):
    """{path: bytes} of the files at rev, through one git process."""
    out = git("cat-file", "--batch", stdin="".join(f"{rev}:{p}\n" for p in paths).encode())
    blobs, pos = {}, 0
    for path in paths:
        end = out.index(b"\n", pos)
        header = out[pos:end].split()
        if header[-1] == b"missing":
            raise SelectAll(f"{path} is missing at {rev}")
        pos = end + 1 + int(header[2]) + 1
        blobs[path] = out[end + 1:pos - 1]
    return blobs


def parse(path, source):
    """The syntax tree of a base or head source; a failure is SelectAll, with the error as the reason."""
    try:
        return ast.parse(source)
    except (SyntaxError, ValueError) as exc:
        raise SelectAll(f"cannot parse {path}: {exc}") from exc


def classify(path):
    parent, name = posixpath.split(path)
    if (not parent and name in ROOT_CONFIG) or re.fullmatch(r"requirements[^/]*\.txt", name) \
            or path.startswith("requirements/"):
        return "root-config"
    if is_docs_path(path):
        return "docs"
    if posixpath.splitext(name)[1] != ".py":
        return "data"
    if name == "conftest.py":
        return "conftest"
    if is_test_file(path):
        return "test"
    return "helper" if {"tests", "test"} & set(parent.split("/")) else "source"


def is_docs_path(path):
    stem, suffix = posixpath.splitext(posixpath.basename(path))
    return (stem.upper() == "README" and suffix in ("", ".md", ".rst", ".txt")) or path.startswith("docs/")


def is_test_file(path):
    name = posixpath.basename(path)
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def collect_strings(*nodes):
    return frozenset(n.value for node in nodes for n in ast.walk(node)
                     if isinstance(n, ast.Constant) and isinstance(n.value, str))


def find_fixture_decorator(func):
    for dec in func.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if (target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")) == "fixture":
            return dec
    return None


def is_autouse(dec):
    return isinstance(dec, ast.Call) and any(
        k.arg == "autouse" and not (isinstance(k.value, ast.Constant) and k.value.value is False)
        for k in dec.keywords)


def collect_uses(func, shared=frozenset()):
    """Names a test or fixture can request: its arguments and every string in it (usefixtures,
    getfixturevalue, indirect parametrisation)."""
    args = func.args
    names = {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs}
    return frozenset(names | collect_strings(func) | shared) - {func.name}


def split_module(tree):
    tests, fixtures, rest, plain = {}, {}, [], []

    def take(func, prefix, shared):
        dec = find_fixture_decorator(func)
        if dec is not None:
            fixtures[func.name] = Fixture(ast.dump(func), is_autouse(dec), collect_uses(func))
        elif func.name.startswith("test"):
            tests[prefix + func.name] = TestEntry(ast.dump(func), collect_uses(func, shared))
        else:
            return False
        return True

    for node in tree.body:
        if isinstance(node, FUNCS) and take(node, "", frozenset()):
            continue
        if isinstance(node, ast.ClassDef):
            members = [m for m in node.body if isinstance(m, FUNCS)
                       and (find_fixture_decorator(m) or m.name.startswith("test"))]
            others = [m for m in node.body if m not in members]
            header = (*node.bases, *node.keywords, *node.decorator_list, *others)
            for member in members:
                take(member, node.name + "::", collect_strings(*header))
            rest.append((node.name, [ast.dump(x) for x in header]))
        else:
            rest.append(ast.dump(node))
            plain.append(node)
    return Parts(tests, fixtures, rest, collect_strings(*plain))


def select_test_file(path, base_source, head_tree):
    """(rules, [Pick]) for one changed test file, from its two syntax trees."""
    new = split_module(head_tree)
    if base_source is None:
        return {"new-test-file"}, [Pick("new-test-file", "new-test-file", path)]
    old = split_module(parse(path, base_source))
    picks = []
    if old.rest != new.rest:
        picks.append(Pick("module-level", "module-level", path))
    removed = old.fixtures.keys() - new.fixtures.keys()
    if removed:
        picks.append(Pick("fixture-removed", f"fixture-removed({sorted(removed)[0]})", path))
    changed = {n for n in old.fixtures.keys() & new.fixtures.keys() if old.fixtures[n] != new.fixtures[n]}
    changed |= new.fixtures.keys() - old.fixtures.keys()
    reached = set(changed)
    while True:
        more = {n for n, f in new.fixtures.items() if n not in reached and f.uses & reached}
        if not more:
            break
        reached |= more
    for name in sorted(reached):
        if new.fixtures[name].autouse or (name in old.fixtures and old.fixtures[name].autouse):
            picks.append(Pick("autouse-fixture", f"autouse-fixture({name})", path))
        elif name in new.module_uses:
            picks.append(Pick("fixture", f"fixture({name})", path))
    for name, entry in sorted(new.tests.items()):
        before = old.tests.get(name)
        if before is None or before.dump != entry.dump:
            picks.append(Pick("test-body", "test-body", f"{path}::{name}"))
        elif entry.uses & reached:
            picks.append(Pick("fixture", f"fixture({sorted(entry.uses & reached)[0]})", f"{path}::{name}"))
    if picks:
        return {pick.rule for pick in picks}, picks
    if old.tests.keys() - new.tests.keys():
        return {"test-removed"}, []
    return {"module-level"}, [Pick("module-level", "module-level", path)]


def find_module_name(path, inits):
    """(importable root, dotted name from it) of a module, climbing while the directory is a package."""
    root = posixpath.dirname(path)
    while root and root in inits:
        root = posixpath.dirname(root)
    return root, build_dotted_name(path[len(root) + 1:] if root else path)


def build_dotted_name(relative):
    name = relative[:-3].replace("/", ".")
    return name[:-len(".__init__")] if name.endswith(".__init__") else name


def build_index(py_paths):
    """(inits, {dotted name: files}), each file under its name from every ancestor directory, so a
    src layout, a namespace package and a rootdir-relative import all resolve."""
    inits = {posixpath.dirname(p) for p in py_paths if posixpath.basename(p) == "__init__.py"}
    index = {}
    for path in py_paths:
        ancestor = find_module_name(path, inits)[0]
        while True:
            name = build_dotted_name(path[len(ancestor) + 1:] if ancestor else path)
            if name:
                index.setdefault(name, set()).add(path)
            if not ancestor:
                break
            ancestor = posixpath.dirname(ancestor)
    return inits, index


def find_imported_files(path, tree, name, inits, index):
    package = name.split(".") if posixpath.basename(path) == "__init__.py" else name.split(".")[:-1]
    wanted = set()

    def add(dotted_name):
        parts = dotted_name.split(".")
        wanted.update(".".join(parts[:i]) for i in range(1, len(parts) + 1))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                keep = package[:max(0, len(package) - node.level + 1)]
                base = ".".join(keep + ([node.module] if node.module else []))
            if base:
                add(base)
            wanted.update(f"{base}.{alias.name}" if base else alias.name for alias in node.names)
        elif isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "pytest_plugins" for t in node.targets):
            for plugin in collect_strings(node.value):
                add(plugin)
    files = set().union(*(index.get(w, set()) for w in wanted))
    directory = posixpath.dirname(path)
    while directory and directory in inits:  # importing a module imports its package initialisers
        files.add(f"{directory}/__init__.py")
        directory = posixpath.dirname(directory)
    return files - {path}


def read_always_run_entries(text):
    in_comment, entries = False, None
    for line in text.splitlines():
        opened, closed = "<!--" in line, "-->" in line
        if in_comment or opened:
            in_comment = not closed
            continue
        found = re.match(r"\s*(?:[-*]\s+)?Always-run tests:\s*(.*)", line)
        if found:
            entries = [e.strip("`") for e in re.split(r"[,\s]+", found.group(1)) if e.strip("`")]
    return entries or []


def record_pick(picks, rules, per_file, path, rule, ids, label=None):
    """Note that the changed `path` hit `rule` and selected `ids`, each under `label`, the rule by default."""
    rules.setdefault(path, set()).add(rule)
    for test_id in ids:
        per_file.setdefault(path, set()).add(test_id)
        picks.setdefault(test_id, set()).add(label or rule)


def find_always_run(head, tree_paths, lines):
    """The always-run entries that exist at head; a missing one is noted in lines."""
    found = []
    instructions = read_blobs(head, ["CLAUDE.md"])["CLAUDE.md"] if "CLAUDE.md" in tree_paths else b""
    for entry in read_always_run_entries(instructions.decode(errors="replace")):
        target = entry.split("::")[0]
        if target in tree_paths or any(p.startswith(target.rstrip("/") + "/") for p in tree_paths):
            found.append(entry)
        else:
            lines.append(f"always-run missing {target}")
    return found


def finish_block(lines, rules, picks, command):
    """The last lines of a block: `none` with its reason, or the selection and `command` over it."""
    if not picks:
        is_docs_only = all(r == {"docs"} for r in rules.values())
        reason = "documentation only, no tests" if is_docs_only and rules else "no test reached by any changed file"
        return lines + [f"Selection  none  {reason}"]
    lines.append("Selection")
    lines += [f"  {i}  {', '.join(sorted(picks[i]))}" for i in sorted(picks)]
    return lines + ["Command  " + command.format(" ".join(shlex.quote(i) for i in sorted(picks)))]


def list_changed_files(base, head):
    tokens = git("diff", "--name-status", "-z", "--no-renames", base, head).decode(errors="replace").split("\0")
    return {path: status for status, path in zip(tokens[0::2], tokens[1::2])}


def find_js_runner(tree_paths, manifest):
    """"vitest" or "jest" when the repo's root names it, in a root file's name or in package.json; vitest
    wins a tie, since a repo moving to it still lists jest. Otherwise None, and the repo is a pytest one."""
    root = "\n".join([*(p for p in tree_paths if "/" not in p), manifest])
    return next((runner for runner in ("vitest", "jest") if re.search(rf"\b{runner}\b", root)), None)


def read_runner_config(head, tree_paths, manifest):
    """The text that names a repo's setup files: its runner configuration files and package.json's jest key."""
    try:
        jest_key = json.dumps(json.loads(manifest or "{}").get("jest", {}))
    except ValueError as exc:
        raise SelectAll(f"cannot parse package.json: {exc}") from exc
    blobs = read_blobs(head, sorted(p for p in tree_paths if JS_RUNNER_CONFIG.search(p)))
    return "\n".join([jest_key, *(blob.decode(errors="replace") for blob in blobs.values())])


def build_js_radius_block(base, head, failing, runner, changed, tree_paths, manifest):
    """The block of a jest or vitest repo: the runner's own related-test selection over the changed files."""
    config_text = read_runner_config(head, tree_paths, manifest)
    modules = sorted(p for p in tree_paths if JS_MODULE.search(p))
    tests = [m for m in modules if JS_TEST.search(m)]
    text = {p: blob.decode(errors="replace") for p, blob in read_blobs(head, modules).items()}
    wide, picks, rules, per_file = [], {}, {}, {}
    pick = functools.partial(record_pick, picks, rules, per_file)
    has_source_change = False
    for path in sorted(changed):
        name = posixpath.basename(path)
        if JS_MANIFEST.search(path) or JS_RUNNER_CONFIG.search(path):
            rules[path] = {"root-config"}
            wide.append(f"{path} is root configuration")
        elif is_docs_path(path):
            named = {t for t in tests if path in text[t]}
            if named:
                pick(path, "data-file", named, f"data-file({path})")
            else:
                rules[path] = {"docs"}
        elif JS_TEST.search(path):
            if changed[path] == "D":
                rules[path] = {"deleted-test-file"}
            else:
                pick(path, "related-tests", [path])
        elif JS_SETUP.search(posixpath.splitext(name)[0]) or path in config_text:
            rules[path] = {"setup-file"}
            wide.append(f"{path} is a setup file")
        elif JS_MODULE.search(path):
            if changed[path] == "D":
                rules[path] = {"deleted-module"}
                wide.append(f"{path} was deleted, so the runner cannot find its importers")
            else:
                has_source_change = True
                pick(path, "related-tests", [path])
        else:
            named = {t for t in tests if path in text[t] or name in text[t]}
            using = [m for m in modules if m not in tests and (path in text[m] or name in text[m])]
            if not named and not using:
                wide.append(f"{path} is referenced by no test or module")
            pick(path, "data-file", [*named, *using], f"data-file({path})")

    lines = ["Radius run", f"Base  {base}", f"Head  {head}", "Changed"]
    for path in sorted(rules):
        n = len(per_file.get(path, ()))
        lines.append(f"  {path}  {'+'.join(sorted(rules[path]))}  {n} file{'' if n == 1 else 's'} to {runner}")
    if wide:
        return lines + [f"Selection  all  wide run: {'; '.join(wide)}"]

    if has_source_change:
        for entry in find_always_run(head, tree_paths, lines):
            target = entry.split("::")[0]
            for file in sorted(p for p in tree_paths if p == target
                               or (p.startswith(target.rstrip("/") + "/") and JS_TEST.search(p))):
                picks.setdefault(file, set()).add("always-run")
    for test_id in failing:
        picks.setdefault(test_id.split("::")[0], set()).add("failing-set")
    return finish_block(lines, rules, picks,
                        "jest --findRelatedTests {}" if runner == "jest" else "vitest related {} --run")


def build_radius_block(base, head, failing):
    base, head = (git("rev-parse", "--verify", rev + "^{commit}").decode().strip() for rev in (base, head))
    changed = list_changed_files(base, head)
    tree_paths = set(git("ls-tree", "-r", "-z", "--name-only", head).decode(errors="replace").split("\0")) - {""}
    manifest = read_blobs(head, ["package.json"])["package.json"] if "package.json" in tree_paths else b""
    manifest = manifest.decode(errors="replace")
    runner = find_js_runner(tree_paths, manifest)
    if runner:
        return build_js_radius_block(base, head, failing, runner, changed, tree_paths, manifest)
    deleted_py = {p for p, s in changed.items() if s == "D" and p.endswith(".py")}
    py_paths = sorted({p for p in tree_paths if p.endswith(".py")} | deleted_py)
    sources = read_blobs(head, [p for p in py_paths if p in tree_paths])
    trees = {}
    for path, source in sources.items():
        try:
            trees[path] = parse(path, source)
        except SelectAll:
            if path in changed:
                raise
    inits, index = build_index(py_paths)
    names = {p: find_module_name(p, inits)[1] for p in py_paths}
    reverse = {}
    for path, tree in trees.items():
        for dep in find_imported_files(path, tree, names[path], inits, index):
            reverse.setdefault(dep, set()).add(path)
    tests = sorted(p for p in trees if is_test_file(p))
    text = {p: sources[p].decode(errors="replace") for p in sources}

    wide = []

    def is_root_conftest(path):
        directory = posixpath.dirname(path)
        return not directory or (bool(tests) and all(t.startswith(directory + "/") for t in tests))

    def select_tests_under(directory):
        return {t for t in tests if t.startswith(directory + "/")}

    def find_reached_tests(start):
        seen, queue = {start}, [start]
        while queue:
            for dependent in sorted(reverse.get(queue.pop(), set()) - seen):
                seen.add(dependent)
                queue.append(dependent)
        found = {f for f in seen if is_test_file(f)}
        for conftest in (f for f in seen if posixpath.basename(f) == "conftest.py"):
            if is_root_conftest(conftest):
                reason = f"the root conftest is reached from {start} and covers the whole test tree"
                if reason not in wide:
                    wide.append(reason)
            found |= select_tests_under(posixpath.dirname(conftest))
        return found - {start}

    def select_tests_with(*needles):
        return {t for t in tests if any(n in text[t] for n in needles)}

    picks, rules, per_file = {}, {}, {}
    pick = functools.partial(record_pick, picks, rules, per_file)

    def reach_module(path, rule):
        pick(path, rule, find_reached_tests(path), f"import-graph({path})")
        pick(path, rule, select_tests_with(names[path]), f"dotted-name({path})")
        pick(path, rule, select_tests_with(path), f"repo-path({path})")

    has_source_change = False
    for path in sorted(changed):
        kind = classify(path)
        if kind == "docs":
            named = select_tests_with(path)
            if named:
                pick(path, "data-file", named, f"data-file({path})")
            else:
                rules[path] = {"docs"}
        elif kind == "root-config":
            rules[path] = {"root-config"}
            wide.append(f"{path} is root configuration")
        elif kind == "conftest":
            if is_root_conftest(path):
                rules[path] = {"root-conftest"}
                wide.append("the root conftest covers the whole test tree")
            else:
                pick(path, "conftest", select_tests_under(posixpath.dirname(path)), f"conftest({path})")
                reach_module(path, "conftest")
        elif kind == "test":
            if changed[path] == "D":
                rules[path] = {"deleted-test-file"}
                continue
            base_source = None if changed[path] == "A" else read_blobs(base, [path])[path]
            found, chosen = select_test_file(path, base_source, trees[path])
            rules[path] = found
            for chosen_pick in chosen:
                pick(path, chosen_pick.rule, [chosen_pick.test_id], chosen_pick.label)
        elif kind in ("helper", "source"):
            has_source_change = has_source_change or kind == "source"
            reach_module(path, f"{kind}-module")
        else:
            rule_ids = select_tests_with(path, posixpath.basename(path))
            modules = [m for m in py_paths if m in text and not is_test_file(m)
                       and (path in text[m] or posixpath.basename(path) in text[m])]
            if not rule_ids and not modules:
                wide.append(f"{path} is referenced by no test or module")
            pick(path, "data-file", rule_ids, f"data-file({path})")
            for module in modules:
                pick(path, "data-file", find_reached_tests(module), f"data-file({path})")

    lines = ["Radius run", f"Base  {base}", f"Head  {head}", "Changed"]

    def count(ids):
        whole = {i for i in ids if "::" not in i}
        return sum(len(split_module(trees[i]).tests) if i in whole else 1
                   for i in ids if i in whole or i.split("::")[0] not in whole)

    for path in sorted(rules):
        n = count(per_file.get(path, set()))
        lines.append(f"  {path}  {'+'.join(sorted(rules[path]))}  {n} test{'' if n == 1 else 's'}")
    if wide:
        return lines + [f"Selection  all  wide run: {'; '.join(wide)}"]

    if has_source_change:
        for entry in find_always_run(head, tree_paths, lines):
            picks.setdefault(entry, set()).add("always-run")
    for test_id in failing:
        picks.setdefault(test_id, set()).add("failing-set")

    whole = {i for i in picks if "::" not in i}
    for test_id in sorted(i for i in picks if "::" in i and i.split("::")[0] in whole):
        picks[test_id.split("::")[0]] |= picks.pop(test_id)
    return finish_block(lines, rules, picks, "pytest {}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--failing", nargs="*", default=[])
    args = parser.parse_args()
    try:
        lines = build_radius_block(args.base, args.head, args.failing)
    except Exception as exc:  # any failure is all, never an empty selection
        reason = exc.args[0] if isinstance(exc, SelectAll) else f"selector failed: {type(exc).__name__}: {exc}"
        lines = ["Radius run", f"Base  {args.base}", f"Head  {args.head}", f"Selection  all  wide run: {reason}"]
    print("\n".join(lines))


if __name__ == "__main__":
    main()
