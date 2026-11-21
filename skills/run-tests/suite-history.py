#!/usr/bin/env python3
"""suite-history: the suite history of one repo, for `run-tests` and `ship`. Deterministic: the same
history and the same run give the same answer, so no agent does the arithmetic.

  suite-history.py record --ticket N --sha SHA --workers W --summary FILE|- [--history PATH] [--date D]
      Reads the runner's summary text (pytest `in <s>s`, jest `Time:`, vitest `Duration`), appends
      one line (date, ticket, sha, test count, workers, wall seconds), finds the baseline and prints
      one report line. A summary that cannot be read is recorded as `unparsed` and prints
      `Suite  timing unparsed`. Running it twice with the same arguments appends once and prints the
      same line. It exits 0 for a readable or unreadable summary: no timing line fails a run.
  suite-history.py slowest --json FILE [--top 25]
      The slowest test files of a jest or vitest `--json --outputFile` report, one `<seconds> <file>`
      per line.

The history is `<git common dir>/epf3-suite-history.tsv`: per repo, shared by its worktrees, and
never part of a commit. The baseline of a run is the latest earlier line with the same worker
count whose sha is an ancestor of the sha under test; `unparsed` and `unknown` lines never are.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

sys.dont_write_bytecode = True

HISTORY_NAME = "epf3-suite-history.tsv"
UNPARSED = "unparsed"
UNKNOWN = "unknown"
PYTEST_COUNTED = {"passed", "failed", "skipped", "xfailed", "xpassed", "error", "errors"}


def to_seconds(value, unit):
    """Seconds as a Decimal, from a runner's number and unit."""
    number = Decimal(value)
    return {"ms": number / 1000, "min": number * 60, "m": number * 60}.get(unit, number)


def parse_pytest(text):
    for line in reversed(text.splitlines()):
        wall = re.search(r"\bin (\d+(?:\.\d+)?)s\b", line)
        if wall and re.search(r"\b(passed|failed|skipped|error|errors|xfailed|xpassed)\b", line):
            counts = re.findall(r"(\d+) (\w+)", line)
            return sum(int(n) for n, word in counts if word in PYTEST_COUNTED), Decimal(wall.group(1))
    return None


def parse_jest(text):
    tests = re.search(r"^\s*Tests:.*?(\d+) total", text, re.M)
    wall = re.search(r"^\s*Time:\s+(\d+(?:\.\d+)?)\s*(ms|min|m|s)?\b", text, re.M)
    if tests and wall:
        return int(tests.group(1)), to_seconds(wall.group(1), wall.group(2))
    return None


def parse_vitest(text):
    tests = re.search(r"^\s*Tests\s+.*\((\d+)\)\s*$", text, re.M)
    wall = re.search(r"^\s*Duration\s+(?:(\d+)m\s*)?(\d+(?:\.\d+)?)(ms|s)\b", text, re.M)
    if tests and wall:
        minutes = Decimal(wall.group(1) or 0) * 60
        return int(tests.group(1)), minutes + to_seconds(wall.group(2), wall.group(3))
    return None


def parse_summary(text):
    """(test count, wall seconds) from the first runner whose summary the text carries, or None."""
    for parse in (parse_pytest, parse_jest, parse_vitest):
        found = parse(text)
        if found:
            return found
    return None


def seconds_text(wall):
    return format(wall.quantize(Decimal("0.01"), ROUND_HALF_UP), "f")


def history_path(given):
    if given:
        return Path(given)
    out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        sys.exit("suite-history: not inside a git repository")
    return Path(out.stdout.strip()) / HISTORY_NAME


def read_lines(path):
    if not path.exists():
        return []
    rows = [line.split("\t") for line in path.read_text().splitlines() if line.strip()]
    return [row for row in rows if len(row) == 6]


def is_ancestor(sha, tree):
    done = subprocess.run(["git", "merge-base", "--is-ancestor", sha, tree],
                          capture_output=True, timeout=30)
    return done.returncode == 0


def usable_baseline(row, workers, tree):
    _, _, sha, tests, row_workers, wall = row
    return (row_workers == workers and UNPARSED not in (tests, wall) and workers != UNKNOWN
            and is_ancestor(sha, tree))


def report_line(row, baseline):
    _, _, _, tests, workers, wall = row
    if UNPARSED in (tests, wall):
        return "Suite  timing unparsed"
    noun = "worker" if workers == "1" else "workers"
    head = f"Suite  {tests} tests"
    tail = f"{wall} s at {workers} {noun}"
    if baseline is None:
        return f"{head}, {tail}, no baseline"
    base_wall = Decimal(baseline[5])
    delta = int(tests) - int(baseline[3])
    line = f"{head} ({delta:+d} vs baseline), {tail}, baseline {baseline[5]} s ({baseline[2][:7]})"
    if base_wall > 0 and Decimal(wall) * 10 > base_wall * 11:
        over = ((Decimal(wall) - base_wall) / base_wall * 100).quantize(Decimal("0.1"), ROUND_HALF_UP)
        line += f", growth flag: +{over}% over baseline"
    return line


def record(args):
    text = sys.stdin.read() if args.summary == "-" else Path(args.summary).read_text()
    parsed = parse_summary(text)
    tests, wall = (str(parsed[0]), seconds_text(parsed[1])) if parsed else (UNPARSED, UNPARSED)
    row = [args.date or date.today().isoformat(), str(args.ticket), args.sha, tests, args.workers, wall]
    path = history_path(args.history)
    rows = read_lines(path)
    if row in rows:
        index = rows.index(row)
    else:
        index = len(rows)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as handle:
            handle.write("\t".join(row) + "\n")
    baseline = None
    if UNPARSED not in (tests, wall) and args.workers != UNKNOWN:
        for earlier in reversed(rows[:index]):
            if usable_baseline(earlier, args.workers, args.sha):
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
    for seconds, name in sorted(timed, key=lambda item: (-item[0], item[1]))[:args.top]:
        print(f"{seconds_text(seconds)} {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record")
    rec.add_argument("--ticket", required=True)
    rec.add_argument("--sha", required=True)
    rec.add_argument("--workers", required=True)
    rec.add_argument("--summary", required=True)
    rec.add_argument("--history")
    rec.add_argument("--date")
    rec.set_defaults(run=record)
    slow = sub.add_parser("slowest")
    slow.add_argument("--json", required=True)
    slow.add_argument("--top", type=int, default=25)
    slow.set_defaults(run=slowest)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
