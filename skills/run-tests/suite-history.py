#!/usr/bin/env python3
"""suite-history: the suite history of one repo, for `run-tests` and `ship`. Deterministic: the same
history and the same run give the same answer, so no agent does the arithmetic.

  suite-history.py record --ticket N --sha SHA --workers W --summary FILE [--date D]
      Reads the runner's summary text (pytest `in <s>s`, jest `Time:`, vitest `Duration`), appends
      one line (date, ticket, sha, test count, workers, wall seconds), finds the baseline and prints
      one report line. A summary that cannot be read is recorded as `unparsed` and prints
      `Suite  timing unparsed`. Running it twice with the same arguments appends once and prints the
      same line. It exits 0 for a readable or unreadable summary: no timing line fails a run.
  suite-history.py slowest --json FILE
      The 25 slowest test files of a jest or vitest JSON report, one `<seconds> <file>` per line.
  suite-history.py newtime (--durations FILE | --json FILE) --files PATH...
      The new-test time of a focused run: the summed per-test durations (pytest `--durations=0`
      text, or a jest or vitest JSON report) of the tests whose file is one of PATH, the ticket's own
      test files. Tests of any other file the run selected never count. Prints one `New-test time`
      line; a report that cannot be read prints `New-test time  unparsed`. It always exits 0.

The history is `<git common dir>/epf3-suite-history.tsv`: per repo, shared by its worktrees, and
never part of a commit. The baseline of a run is the latest earlier line with the same worker
count whose sha is an ancestor of the sha under test; `unparsed` and `unknown` lines never are.
"""
import argparse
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


def usable_baseline(row, workers, tree):
    if row.workers != workers or UNPARSED in (row.tests, row.wall) or workers == UNKNOWN:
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
    path = history_path()
    lines = path.read_text().splitlines() if path.exists() else []
    rows = [Row(*fields) for fields in (line.split("\t") for line in lines if line.strip()) if len(fields) == 6]
    if row in rows:
        index = rows.index(row)
    else:
        index = len(rows)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as handle:
            handle.write("\t".join(row) + "\n")
    baseline = None
    if UNPARSED not in (tests, wall):
        for earlier in reversed(rows[:index]):
            if usable_baseline(earlier, workers, sha):
                baseline = earlier
                break
    print(report_line(row, baseline))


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


def own_file(name, files):
    """Whether a test file path from a runner's report is one of the ticket's own files."""
    name = Path(name).as_posix()
    return any(name == f or name.endswith("/" + f) for f in (Path(p).as_posix().removeprefix("./") for p in files))


def durations_of(args):
    """(seconds, test ids) of the own-file tests in a pytest durations text or a jest/vitest JSON report."""
    total, tests = Decimal(0), set()
    if args.json:
        for result in json.loads(Path(args.json).read_text()).get("testResults", []):
            name = result.get("name") or result.get("testFilePath", "")
            if own_file(name, args.files):
                for case in result.get("assertionResults", []):
                    total += Decimal(str(case.get("duration") or 0)) / 1000
                    tests.add((name, case.get("fullName") or case.get("title")))
    else:
        for line in Path(args.durations).read_text().splitlines():
            found = re.match(r"\s*(\d+(?:\.\d+)?)s\s+(?:setup|call|teardown)\s+(\S+?)::(\S.*)$", line)
            if found and own_file(found.group(2), args.files):
                total += Decimal(found.group(1))
                tests.add((found.group(2), found.group(3)))
    return total, tests


def newtime(args):
    try:
        total, tests = durations_of(args)
    except (OSError, ValueError):
        print("New-test time  unparsed")
        return
    print(f"New-test time  {total.quantize(Decimal('0.01'), ROUND_HALF_UP):f} s over {len(tests)} tests")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record")
    rec.add_argument("--ticket", required=True)
    rec.add_argument("--sha", required=True)
    rec.add_argument("--workers", required=True)
    rec.add_argument("--summary", required=True)
    rec.add_argument("--date")
    rec.set_defaults(run=record)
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
    args.run(args)


if __name__ == "__main__":
    main()
