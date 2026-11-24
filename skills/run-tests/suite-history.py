#!/usr/bin/env python3
"""suite-history: the suite history of one repo, for `run-tests` and `ship`. Deterministic: the same
history and the same run give the same answer, so no agent does the arithmetic.

  suite-history.py record --ticket N --sha SHA --workers W --summary FILE [--date D]
      Reads the runner's summary text (pytest `in <s>s`, jest `Time:`, vitest `Duration`), appends
      one line (date, ticket, sha, test count, workers, wall seconds), finds the baseline and prints
      one report line. With `--kind radius|wide|full --outcome green|red [--selection TESTS]` the
      line also carries the tree hash of the sha, the run kind, the selection (a radius run's tests,
      sorted, `-` for none) and the outcome; without them it is the six-field line it always was.
      A summary that cannot be read is recorded as `unparsed` and prints
      `Suite  timing unparsed`. Running it twice with the same arguments appends once and prints the
      same line. It exits 0 for a readable or unreadable summary: no timing line fails a run.
  suite-history.py result --kind K [--selection TESTS] [--at REV]
      The newest recorded result for the tree of REV (default HEAD), the run kind and, for a radius
      run, the selection: prints `<outcome>  <recorded line>`, or `none`. A tree differing only in
      the architecture map document, docs/ARCHITECTURE.md, is the same tree, unless a test file
      names the map.
  suite-history.py same-tree TREE [--at REV]
      Whether TREE is the tree of REV (default HEAD) by the rule `result` applies: equal, or
      differing only in the architecture map document unless a test file names the map. Prints `yes`
      or `no`; a name that is not a tree id (a commit, a branch, `HEAD`) or does not resolve is `no`.
  suite-history.py covers [--at REV]
      Whether a green wide run covers the tree of REV: one recorded on that tree, or on an
      earlier commit of the branch REV reaches (or a rewrite of one with the same tree) whose tree
      differs only in test files and documentation files (decided by path: a README at any level,
      anything under docs/, the architecture map; other Markdown is data), and no test file names the
      documentation file (a documentation file a test names is data). Prints `yes  <recorded line>` or `no`.
  suite-history.py slowest --json FILE
      The 25 slowest test files of a jest or vitest JSON report, one `<seconds> <file>` per line.
  suite-history.py newtime (--durations FILE | --json FILE) --files PATH...
      The new-test time of a ticket's first radius run: the summed per-test durations (pytest `--durations=0`
      text, or a jest or vitest JSON report) of the tests whose file is one of PATH, the ticket's own
      test files. Tests of any other file the run selected never count. Prints one `New-test time`
      line; a report that cannot be read prints `New-test time  unparsed`. It always exits 0.

The history is `<git common dir>/epf3-suite-history.tsv`: per repo, shared by its worktrees, and
never part of a commit. The baseline of a run is the latest earlier line with the same worker
count and run kind (a line without one is a full run) whose sha is an ancestor of the sha under
test; `unparsed` and `unknown` lines never are. Both lookups only ever print and exit 0.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from typing import NamedTuple
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

sys.dont_write_bytecode = True

HISTORY_NAME = "epf3-suite-history.tsv"
UNPARSED = "unparsed"
UNKNOWN = "unknown"
NO_SELECTION = "-"
ARCHITECTURE_MAP = "docs/ARCHITECTURE.md"
KINDS = ("radius", "wide", "full")
OUTCOMES = ("green", "red")
TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|[^/]*_test\.py|[^/]*\.(test|spec)\.[cm]?[jt]sx?|__tests__/[^/]+\.[cm]?[jt]sx?)$")
DOC_FILE = re.compile(r"(^|/)README(\.[^/]*)?$|^docs/", re.I)
PYTEST_COUNTED = {"passed", "failed", "skipped", "xfailed", "xpassed", "error", "errors"}


class Summary(NamedTuple):
    tests: int
    seconds: Decimal


class Row(NamedTuple):
    """One line of the suite history."""
    date: str
    ticket: str
    sha: str
    tests: str
    workers: str
    wall: str
    tree: str = ""
    kind: str = ""
    selection: str = ""
    outcome: str = ""

    def line(self):
        """The history line: six fields, or ten when the run carries a tree, kind and outcome."""
        return "\t".join(self if self.kind else self[:6])


def parse_pytest(text):
    for line in reversed(text.splitlines()):
        wall = re.search(r"\bin (\d+(?:\.\d+)?)s\b", line)
        if wall and re.search(r"\b(passed|failed|skipped|error|errors|xfailed|xpassed)\b", line):
            counts = re.findall(r"(\d+) (\w+)", line)
            return Summary(sum(int(n) for n, word in counts if word in PYTEST_COUNTED), Decimal(wall.group(1)))
    return None


def parse_jest(text):
    tests = re.search(r"^\s*Tests:.*?(\d+) total", text, re.M)
    wall = re.search(r"^\s*Time:\s+(\d+(?:\.\d+)?)\s*(ms|min|m|s)?\b", text, re.M)
    if tests and wall:
        number = Decimal(wall.group(1))
        factor = {"ms": Decimal("0.001"), "min": Decimal(60), "m": Decimal(60)}.get(wall.group(2), Decimal(1))
        return Summary(int(tests.group(1)), number * factor)
    return None


def parse_vitest(text):
    tests = re.search(r"^\s*Tests\s+.*\((\d+)\)\s*$", text, re.M)
    wall = re.search(r"^\s*Duration\s+(?:(\d+)m\s*)?(\d+(?:\.\d+)?)(ms|s)\b", text, re.M)
    if tests and wall:
        minutes = Decimal(wall.group(1) or 0) * 60
        seconds = Decimal(wall.group(2)) / (1000 if wall.group(3) == "ms" else 1)
        return Summary(int(tests.group(1)), minutes + seconds)
    return None


def parse_summary(text):
    """The test count and wall seconds from the first runner whose summary the text carries, or None."""
    for parse in (parse_pytest, parse_jest, parse_vitest):
        found = parse(text)
        if found:
            return found
    return None


def history_path():
    out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        sys.exit("suite-history: not inside a git repository")
    return Path(out.stdout.strip()) / HISTORY_NAME


def resolve_sha(rev):
    """The full commit sha a revision names; a revision git cannot resolve is kept as given."""
    out = subprocess.run(["git", "rev-parse", "--verify", "--quiet", rev + "^{commit}"],
                         capture_output=True, text=True, timeout=30)
    return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else rev


def git_out(*args):
    out = subprocess.run(["git", *args], capture_output=True, text=True, timeout=120)
    return out.stdout if out.returncode == 0 else None


def tree_of(rev):
    out = git_out("rev-parse", "--verify", "--quiet", rev + "^{tree}")
    return out.strip() if out and out.strip() else UNKNOWN


def named_by_test(tree, path):
    """Whether a test file of the tree contains the repo path: one fixed-string search."""
    out = git_out("grep", "-l", "-F", "-e", path, tree)
    if not out:
        return False
    return any(TEST_FILE.search(line.split(":", 1)[-1]) for line in out.splitlines())


def same_tree_key(tree):
    """A key equal for trees differing only in the architecture map document, when no test names it."""
    if named_by_test(tree, ARCHITECTURE_MAP):
        return tree
    listing = git_out("ls-tree", "-r", tree)
    if listing is None:
        return tree
    kept = [entry for entry in listing.splitlines() if entry.split("\t", 1)[-1] != ARCHITECTURE_MAP]
    return hashlib.sha1("\n".join(kept).encode()).hexdigest()


def normal_selection(text):
    return " ".join(sorted(set((text or "").split()))) or NO_SELECTION


def load_rows(path):
    """The history lines of six fields (old) or ten (tree, kind, selection, outcome); others are skipped."""
    lines = path.read_text().splitlines() if path.exists() else []
    split = (line.split("\t") for line in lines if line.strip())
    return [Row(*fields) for fields in split if len(fields) in (6, 10)]


def usable_baseline(row, workers, tree, kind):
    if (row.kind or "full") != kind or row.workers != workers or UNPARSED in (row.tests, row.wall) or workers == UNKNOWN:
        return False
    done = subprocess.run(["git", "merge-base", "--is-ancestor", row.sha, tree],
                          capture_output=True, timeout=30)
    return done.returncode == 0


def report_line(row, baseline):
    if UNPARSED in (row.tests, row.wall):
        return "Suite  timing unparsed"
    noun = "worker" if row.workers == "1" else "workers"
    head = f"Suite  {row.tests} tests"
    tail = f"{row.wall} s at {row.workers} {noun}"
    if baseline is None:
        return f"{head}, {tail}, no baseline"
    base_wall = Decimal(baseline.wall)
    delta = int(row.tests) - int(baseline.tests)
    line = f"{head} ({delta:+d} vs baseline), {tail}, baseline {baseline.wall} s ({baseline.sha[:7]})"
    if base_wall > 0 and Decimal(row.wall) * 10 > base_wall * 11:
        over = ((Decimal(row.wall) - base_wall) / base_wall * 100).quantize(Decimal("0.1"), ROUND_HALF_UP)
        line += f", growth flag: +{over}% over baseline"
    return line


def record(args):
    try:
        parsed = parse_summary(Path(args.summary).read_text())
    except OSError:
        parsed = None
    workers = args.workers.strip() or UNKNOWN
    sha = resolve_sha(args.sha)
    tests, wall = (str(parsed.tests), format(parsed.seconds.quantize(Decimal("0.01"), ROUND_HALF_UP), "f")) \
        if parsed else (UNPARSED, UNPARSED)
    row = Row(args.date or date.today().isoformat(), str(args.ticket), sha, tests, workers, wall)
    if args.kind:
        selection = normal_selection(args.selection) if args.kind == "radius" else NO_SELECTION
        row = row._replace(tree=tree_of(sha), kind=args.kind, selection=selection, outcome=args.outcome)
    path = history_path()
    rows = load_rows(path)
    if row in rows:
        index = rows.index(row)
    else:
        index = len(rows)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as handle:
            handle.write(row.line() + "\n")
    baseline = None
    if UNPARSED not in (tests, wall):
        for earlier in reversed(rows[:index]):
            if usable_baseline(earlier, workers, sha, row.kind or "full"):
                baseline = earlier
                break
    print(report_line(row, baseline))


def find_result(rows, tree, kind, selection):
    """The newest row recorded on this tree (or its architecture-map twin) for the kind and selection,
    so a green run after a red one on the same tree replaces it."""
    key = same_tree_key(tree)
    keys = {}
    for row in reversed(rows):
        if row.kind != kind or (kind == "radius" and row.selection != selection) or row.tree == UNKNOWN:
            continue
        if row.tree not in keys:
            keys[row.tree] = same_tree_key(row.tree)
        if keys[row.tree] == key:
            return row
    return None


def result(args):
    selection = normal_selection(args.selection)
    tree = tree_of(args.at)
    found = find_result(load_rows(history_path()), tree, args.kind, selection) if tree != UNKNOWN else None
    print(f"{found.outcome}  {found.line()}" if found else "none")


def same_tree(args):
    named = git_out("cat-file", "-t", args.tree)
    tree, head = tree_of(args.tree), tree_of(args.at)
    is_tree = named is not None and named.strip() == "tree" and UNKNOWN not in (tree, head)
    print("yes" if is_tree and same_tree_key(tree) == same_tree_key(head) else "no")


def test_only_change(old_tree, new_tree):
    """Whether the two trees differ only in test files and documentation files."""
    names = git_out("diff", "--name-only", "--no-renames", "-z", old_tree, new_tree)
    if names is None:
        return False
    return all(TEST_FILE.search(name) or (DOC_FILE.search(name) and not named_by_test(new_tree, name))
               for name in names.split("\0") if name)


def covers(args):
    head_tree = tree_of(args.at)
    head = resolve_sha(args.at)
    history = git_out("log", "--format=%T", head)
    branch_trees = set(history.split()) if history else set()
    for row in load_rows(history_path()):
        if row.kind != "wide" or row.outcome != "green" or row.tree == UNKNOWN or head_tree == UNKNOWN:
            continue
        if same_tree_key(row.tree) == same_tree_key(head_tree):
            print(f"yes  {row.line()}")
            return
        reached = row.tree in branch_trees or subprocess.run(
            ["git", "merge-base", "--is-ancestor", row.sha, head], capture_output=True, timeout=30).returncode == 0
        if reached and test_only_change(row.tree, head_tree):
            print(f"yes  {row.line()}")
            return
    print("no")


def slowest(args):
    report = json.loads(Path(args.json).read_text())
    timed = []
    for result in report.get("testResults", []):
        name = result.get("name") or result.get("testFilePath", "")
        stats = result.get("perfStats") or {}
        if "runtime" in stats:
            seconds = Decimal(str(stats["runtime"])) / 1000
        else:
            span = Decimal(str(result.get("endTime", 0))) - Decimal(str(result.get("startTime", 0)))
            seconds = span / 1000
        timed.append((seconds, name))
    for seconds, name in sorted(timed, key=lambda item: (-item[0], item[1]))[:25]:
        print(f"{seconds.quantize(Decimal('0.01'), ROUND_HALF_UP):f} {name}")


def is_own_file(name, files):
    """Whether a test file path from a runner's report is one of the ticket's own files."""
    name = Path(name).as_posix()
    return any(name == f or name.endswith("/" + f) for f in (Path(p).as_posix().removeprefix("./") for p in files))


def sum_own_durations(report, files, is_json):
    """Seconds of the own-file tests in a pytest durations text or a jest/vitest JSON report."""
    total = Decimal(0)
    if is_json:
        for result in json.loads(Path(report).read_text()).get("testResults", []):
            name = result.get("name") or result.get("testFilePath", "")
            if is_own_file(name, files):
                for case in result.get("assertionResults", []):
                    total += Decimal(str(case.get("duration") or 0)) / 1000
    else:
        for line in Path(report).read_text().splitlines():
            found = re.match(r"\s*(\d+(?:\.\d+)?)s\s+(?:setup|call|teardown)\s+(\S+?)::(\S.*)$", line)
            if found and is_own_file(found.group(2), files):
                total += Decimal(found.group(1))
    return total


def newtime(args):
    try:
        total = sum_own_durations(args.json or args.durations, args.files, bool(args.json))
    except (OSError, ValueError):
        print("New-test time  unparsed")
        return
    print(f"New-test time  {total.quantize(Decimal('0.01'), ROUND_HALF_UP):f} s")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record")
    rec.add_argument("--ticket", required=True)
    rec.add_argument("--sha", required=True)
    rec.add_argument("--workers", required=True)
    rec.add_argument("--summary", required=True)
    rec.add_argument("--date")
    rec.add_argument("--kind", choices=KINDS)
    rec.add_argument("--outcome", choices=OUTCOMES)
    rec.add_argument("--selection", default="")
    rec.set_defaults(run=record)
    res = sub.add_parser("result")
    res.add_argument("--kind", choices=KINDS, required=True)
    res.add_argument("--selection", default="")
    res.add_argument("--at", default="HEAD")
    res.set_defaults(run=result)
    same = sub.add_parser("same-tree")
    same.add_argument("tree")
    same.add_argument("--at", default="HEAD")
    same.set_defaults(run=same_tree)
    cov = sub.add_parser("covers")
    cov.add_argument("--at", default="HEAD")
    cov.set_defaults(run=covers)
    slow = sub.add_parser("slowest")
    slow.add_argument("--json", required=True)
    slow.set_defaults(run=slowest)
    new = sub.add_parser("newtime")
    source = new.add_mutually_exclusive_group(required=True)
    source.add_argument("--durations")
    source.add_argument("--json")
    new.add_argument("--files", nargs="+", required=True)
    new.set_defaults(run=newtime)
    args = parser.parse_args()
    if args.command == "record" and bool(args.kind) != bool(args.outcome):
        parser.error("--kind and --outcome go together")
    args.run(args)


if __name__ == "__main__":
    main()
