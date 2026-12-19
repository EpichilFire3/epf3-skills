"""Harness for the visual audit, skills/ship/visual-audit.py, run as a program against fixture pages.

Spec frontend-visual-suite, Behaviour 12, 17 to 23 and 25, Failure 3 to 6, 10 and 11. Seam (ledger,
Bundle): `python3 skills/ship/visual-audit.py --preview "<command>, then <url>" --out DIR --repo DIR`.
Its outputs are the exit code (0 measured nothing, 1 measured findings, 2 could not run), the files in
--out (report.md, preview.log, the png tiles and their blurred copies) and nothing else.

The preview command is fixtures/serve.py, Python's own HTTP server over the repo folder. It records its
process group and the EPF3_SLOTS it sees in a records folder outside the repo, so the slot wrapper and
the stop of the group are observed as values. The product repo of each run is a temporary folder holding
the fixture pages, theme.css (the only place token values live) and, when the run has one,
docs/DESIGN.md with its `## Tokens`, `## Screens` and `## Audit exceptions` tables.

Each audit run is a session-scoped fixture: it runs once and the tests read its result, which nothing
changes. The audit relaunches itself under epf3-slot; every run gets its own XDG_STATE_HOME and a calm
machine.json (tests/slot_wrapper/conftest.py LEVEL_CONFIGS), with EPF3_SLOTS removed, so the wrapper
neither waits on the suite's own slots nor is skipped because a slot is already held.

Report reading (ledger rulings): a finding line holds ` measured ` and ` expected `, in the form
`<check> <selector> measured <value> expected <set or limit> <tile>` (Behaviour 22); its check is its
first token and its selector the text up to ` measured `. A selector names an element when it carries
the element's id as a whole token. The stress section starts at the first line naming "stress" that is
not a finding line.

Failure 10: the audit tests skip only where the shared browser cache (PLAYWRIGHT_BROWSERS_PATH, or
~/.cache/ms-playwright) holds no Chromium. The `needs_chromium` fixture carries that skip, and every run
fixture depends on it.

The onboarding-template readers are tests/rerun_radius/conftest.py's, loaded by path.
"""

import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

REPO = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parents[1]
AUDIT = REPO / "skills" / "ship" / "visual-audit.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SERVE = FIXTURES / "serve.py"

AUDIT_TIMEOUT_S = 900


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_slot = _load("visual_audit_slot_harness", TESTS / "slot_wrapper" / "conftest.py")
_onboard = _load("visual_audit_onboard_readers", TESTS / "rerun_radius" / "conftest.py")

onboard_template_entries = _onboard.onboard_template_entries
onboard_prose_units = _onboard.onboard_prose_units
onboard_drift_units = _onboard.onboard_drift_units


# The browser.


def browser_cache():
    """The machine's shared browser cache: the folder PLAYWRIGHT_BROWSERS_PATH names, else Playwright's own."""
    named = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    return Path(named) if named else Path.home() / ".cache" / "ms-playwright"


def chromium_in(cache):
    """The Chromium entries of a browser cache, by name."""
    return sorted(path.name for path in cache.glob("chromium*")) if cache.is_dir() else []


@pytest.fixture(scope="session")
def needs_chromium():
    """Skips the test where the shared browser cache holds no Chromium; on a machine with it, nothing."""
    if not chromium_in(browser_cache()):
        pytest.skip("Failure 10: no Chromium for the audit in the shared browser cache")


# The design doc.

TOKENS = [
    ("--space-xs", "space", "tight gaps"),
    ("--space-sm", "space", "small gaps"),
    ("--space-md", "space", "medium gaps"),
    ("--space-lg", "space", "section padding"),
    ("--space-xl", "space", "between sections"),
    ("--text-base", "type", "body text"),
    ("--text-lg", "type", "lead text"),
    ("--text-xl", "type", "headings"),
    ("--color-text", "colour", "text"),
    ("--color-surface", "colour", "surface"),
    ("--color-raised", "colour", "surface-raised"),
    ("--color-muted", "colour", "text-muted"),
    ("--radius-md", "radius", "cards"),
]

RTL_PROSE = "Many of our users read right-to-left: the product ships in Arabic and Hebrew."


def _table(heading, header, rows):
    lines = [f"## {heading}", "", "| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def design_doc(tokens=TOKENS, screens=None, exceptions=(), prose="The fixture product's design doc."):
    """docs/DESIGN.md text: prose, then the Tokens, Screens and Audit exceptions tables that are given."""
    parts = ["# Design\n", prose + "\n"]
    if tokens is not None:
        parts.append(_table("Tokens", ["Name", "Axis", "Role"], tokens))
    if screens is not None:
        parts.append(_table("Screens", ["Route", "Purpose", "States", "How each state is reached"], screens))
    if exceptions:
        parts.append(_table("Audit exceptions", ["Selector", "Check", "Reason"], exceptions))
    return "\n".join(parts)


# The product repo and the run.


class AuditRun(NamedTuple):
    returncode: int
    stdout: str
    stderr: str
    report: str
    out: Path
    records: Path
    repo_before: dict
    repo_after: dict

    def describe(self):
        return f"exit {self.returncode}\nstderr:\n{self.stderr[-3000:]}\nreport.md:\n{self.report[-6000:]}"

    def record(self, name):
        path = self.records / name
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""

    def findings(self):
        """The finding lines of the per-render part of the report."""
        return main_findings(self.report)

    def stress(self):
        """The finding lines of the stress section."""
        return stress_findings(self.report)

    def naming(self, check, *element_ids):
        """Per-render findings of this check whose selector names any of the elements."""
        return naming(self.findings(), check, *element_ids)

    def stress_naming(self, *element_ids):
        """Stress findings of any check whose selector names any of the elements."""
        return [f for f in self.stress() if any(names(f.selector, i) for i in element_ids)]

    def tiles(self):
        """(file name, width, height) of every png in --out."""
        return [(path.name, *png_size(path)) for path in pngs(self.out)]

    def last_line(self):
        lines = [line for line in self.report.splitlines() if line.strip()]
        return lines[-1] if lines else ""

    @staticmethod
    def numbers(text):
        """The numbers written in a text, as floats."""
        return numbers(text)


def _snapshot(root):
    return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def _build_repo(root, pages, doc):
    """pages: {served name: (fixture file, marker id or None)}; a marker id replaces MARKER in the page."""
    root.mkdir(parents=True)
    shutil.copy2(FIXTURES / "theme.css", root / "theme.css")
    (root / "api").mkdir()
    shutil.copy2(FIXTURES / "api" / "items.json", root / "api" / "items.json")
    for served, (source, marker) in pages.items():
        text = (FIXTURES / source).read_text(encoding="utf-8")
        (root / served).parent.mkdir(parents=True, exist_ok=True)
        (root / served).write_text(text.replace("MARKER", marker or "MARKER"), encoding="utf-8")
    if doc is not None:
        (root / "docs").mkdir()
        (root / "docs" / "DESIGN.md").write_text(doc, encoding="utf-8")


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _audit_env(base):
    config = base / "config" / "epf3"
    config.mkdir(parents=True)
    (config / "machine.json").write_text(json.dumps(_slot.LEVEL_CONFIGS["calm"]), encoding="utf-8")
    state = base / "state"
    state.mkdir()
    env = dict(os.environ)
    env.pop("EPF3_SLOTS", None)
    env["XDG_CONFIG_HOME"] = str(base / "config")
    env["XDG_STATE_HOME"] = str(state)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _stop_left_over(records):
    """Kill whatever the preview left running; the audit's own stop is what the tests observe."""
    path = records / "pgid"
    if not path.is_file():
        return
    try:
        os.killpg(int(path.read_text(encoding="utf-8").strip()), signal.SIGKILL)
    except ProcessLookupError:
        return


def run_audit(base, pages, doc, *serve_args, url_path="/", port=None, preview=None, earlier=None):
    """Build the repo under `base`, run the audit once with serve.py as the preview, and return the run.

    url_path: the path of the preview URL on serve.py's port. port: that port, else a free one.
    preview: a --preview value used as given in place of serve.py's. earlier: {file name: bytes} put in
    --out before the run, as an earlier run would have left them."""
    repo = base / "repo"
    out = base / "out"
    records = base / "records"
    elsewhere = base / "elsewhere"
    _build_repo(repo, pages, doc)
    out.mkdir()
    for name, data in (earlier or {}).items():
        (out / name).write_bytes(data)
    elsewhere.mkdir()
    port = port or _free_port()
    command = shlex.join(
        [sys.executable, str(SERVE), "--port", str(port), "--record", str(records), *serve_args]
    )
    if preview is None:
        preview = f"{command}, then http://127.0.0.1:{port}{url_path}"
    before = _snapshot(repo)
    done = subprocess.run(
        [sys.executable, str(AUDIT), "--preview", preview, "--out", str(out), "--repo", str(repo)],
        cwd=str(elsewhere),
        env=_audit_env(base),
        capture_output=True,
        text=True,
        check=False,
        timeout=AUDIT_TIMEOUT_S,
    )
    report_path = out / "report.md"
    report = report_path.read_text(encoding="utf-8") if report_path.is_file() else ""
    return AuditRun(done.returncode, done.stdout, done.stderr, report, out, records, before, _snapshot(repo))


@pytest.fixture(scope="session")
def audit_once(tmp_path_factory, needs_chromium):
    """Run the audit once per call and stop anything its preview left behind at the end of the session."""
    runs = []

    def run(name, pages, doc, *serve_args, **options):
        result = run_audit(tmp_path_factory.mktemp(name), pages, doc, *serve_args, **options)
        runs.append(result)
        return result

    yield run

    for result in runs:
        _stop_left_over(result.records)


# The runs.

STATES_SCREENS = [
    ("/index.html", "measured cases", "default", ""),
    (
        "/list.html",
        "item list",
        "default, empty, error, loading, filtered",
        "empty: intercept /api/items empty; error: intercept /api/items error 500; "
        "loading: intercept /api/items loading; filtered: url /list.html?filter=on",
    ),
    ("/ssr.html", "server-rendered list", "empty", "empty: intercept /ssr.html empty"),
]


@pytest.fixture(scope="session")
def states_run(audit_once):
    """Three Screens rows, every state way, the measured cases page; the preview answers after 2 s."""
    pages = {
        "index.html": ("home.html", None),
        "list.html": ("list.html", None),
        "ssr.html": ("ssr.html", None),
    }
    return audit_once("states", pages, design_doc(screens=STATES_SCREENS), "--delay", "2")


@pytest.fixture(scope="session")
def clean_run(audit_once):
    """One tall clean screen with `--spacing` on the root; the preview starts a grandchild."""
    pages = {"index.html": ("tall.html", None)}
    doc = design_doc(screens=[("/", "tall clean page", "default", "")])
    return audit_once("clean", pages, doc, "--grandchild")


@pytest.fixture(scope="session")
def roots_run(audit_once):
    """No design doc: the token set comes from the page root's custom properties."""
    return audit_once("roots", {"index.html": ("roots.html", None)}, None)


@pytest.fixture(scope="session")
def look_alike_routes_run(audit_once):
    """Four Screens rows on one-viewport pages whose routes differ only in separators or in being the root."""
    routes = {"/": "index.html", "/home": "home/index.html", "/a/b.html": "a/b.html", "/a-b.html": "a-b.html"}
    doc = design_doc(screens=[(route, "look-alike route", "default", "") for route in routes])
    return audit_once("look-alike", {served: ("roots.html", None) for served in routes.values()}, doc)


@pytest.fixture(scope="session")
def ghost_run(audit_once):
    """A design doc naming right-to-left users, a Tokens table with a name the page never defines, and no
    Screens table."""
    tokens = [*TOKENS, ("--space-ghost", "space", "never defined by the theme")]
    doc = design_doc(tokens=tokens, prose=RTL_PROSE)
    return audit_once("ghost", {"index.html": ("clean.html", None)}, doc)


EXCEPTED_SCREENS = [("/", "excepted page", "default", "")]


@pytest.fixture(scope="session")
def exception_base_run(audit_once):
    """A clean page with one off-scale padding on #excepted and no Audit exceptions table."""
    pages = {"index.html": ("marked.html", "excepted")}
    return audit_once("exc-base", pages, design_doc(screens=EXCEPTED_SCREENS))


def _excepted_selector(run):
    """The selector the base run's padding finding on #excepted carries, so the row matches it."""
    found = [f.selector for f in main_findings(run.report) if f.check == "padding" and names(f.selector, "excepted")]
    return found[0] if found else "#excepted"


@pytest.fixture(scope="session")
def exception_accept_run(audit_once, exception_base_run):
    selector = _excepted_selector(exception_base_run)
    doc = design_doc(screens=EXCEPTED_SCREENS, exceptions=[(selector, "padding", "accepted for the fixture")])
    return audit_once("exc-accept", {"index.html": ("marked.html", "excepted")}, doc)


@pytest.fixture(scope="session")
def exception_other_check_run(audit_once, exception_base_run):
    selector = _excepted_selector(exception_base_run)
    doc = design_doc(screens=EXCEPTED_SCREENS, exceptions=[(selector, "margin", "a row for another check")])
    return audit_once("exc-other", {"index.html": ("marked.html", "excepted")}, doc)


@pytest.fixture(scope="session", params=["*", "body *", ":is(main, *)", "body :not(script)"])
def exception_whole_page_run(request, audit_once):
    """A padding row whose selector matches every visible element in the body, in four spellings."""
    doc = design_doc(screens=EXCEPTED_SCREENS, exceptions=[(request.param, "padding", "a row for the whole page")])
    return audit_once("exc-whole-page", {"index.html": ("marked.html", "excepted")}, doc)


@pytest.fixture(scope="session")
def exception_scoped_run(audit_once):
    doc = design_doc(screens=EXCEPTED_SCREENS, exceptions=[("main *", "padding", "a row for part of the page")])
    return audit_once("exc-scoped", {"index.html": ("marked.html", "excepted")}, doc)


@pytest.fixture(scope="session")
def exception_stress_run(audit_once):
    """ghost_run's page and right-to-left doc, with a row for the two buttons that only meet under dir=rtl."""
    doc = design_doc(exceptions=[("#rtl-anchor, #rtl-trap", "overlap", "accepted for the fixture")], prose=RTL_PROSE)
    return audit_once("exc-stress", {"index.html": ("clean.html", None)}, doc)


@pytest.fixture(scope="session")
def exception_partial_run(audit_once):
    """fixtures/partly-excepted.html with a row for its seven wide paragraphs in #wide-part and a row for
    #named-part, one of the two buttons #meets-both overlaps."""
    rows = [
        ("#wide-part *", "overflow", "accepted for the fixture"),
        ("#named-part", "overlap", "accepted for the fixture"),
    ]
    doc = design_doc(screens=EXCEPTED_SCREENS, exceptions=rows)
    return audit_once("exc-partial", {"index.html": ("partly-excepted.html", None)}, doc)


@pytest.fixture(scope="session")
def exits_run(audit_once):
    """A preview that starts a grandchild in its group and exits with status 3 without serving."""
    doc = design_doc(screens=[("/", "clean page", "default", "")])
    return audit_once("exits", {"index.html": ("clean.html", None)}, doc, "--grandchild", "--exit-now")


@pytest.fixture(scope="session")
def unreached_run(audit_once):
    """A clean screen whose row lists a state, offline, with no way to reach it."""
    doc = design_doc(screens=[("/", "clean page", "default, offline", "")])
    return audit_once("unreached", {"index.html": ("clean.html", None)}, doc)


LOAD_FAILURES = {
    "status-400": ("/bad.html", None),
    "status-500-once": ("/flaky.html", "clean.html"),
    "uncaught-error": ("/throws.html", "throws.html"),
    "navigation-error": ("/hangup.html", None),
}


@pytest.fixture(scope="session", params=sorted(LOAD_FAILURES), ids=sorted(LOAD_FAILURES))
def load_failure_run(request, audit_once):
    """A failing screen first, then /after.html: a clean page with an off-scale padding on #after-marker."""
    route, source = LOAD_FAILURES[request.param]
    pages = {"after.html": ("marked.html", "after-marker")}
    if source is not None:
        pages[route.lstrip("/")] = (source, None)
    doc = design_doc(
        screens=[(route, "failing screen", "default", ""), ("/after.html", "the next screen", "default", "")]
    )
    return audit_once(f"load-{request.param}", pages, doc)


# Runs of the audit with a non-default setup: a preview URL, body values and exception rows, and a bad --preview.


@pytest.fixture(scope="session")
def path_url_run(audit_once):
    """A design doc with no Screens table; the preview URL is /app/landing.html, the only place the page
    carrying #app-marker (a 13 px padding) is served. The server root holds no index page."""
    pages = {"app/landing.html": ("marked.html", "app-marker")}
    return audit_once("path-url", pages, design_doc(), url_path="/app/landing.html")


@pytest.fixture(scope="session")
def body_off_run(audit_once):
    """One screen whose body carries an off-scale value for every checked property (fixtures/body-off.html)."""
    doc = design_doc(screens=[("/", "off-scale body", "default", "")])
    return audit_once("body-off", {"index.html": ("body-off.html", None)}, doc)


@pytest.fixture(scope="session")
def body_on_run(audit_once):
    """One screen whose body carries a token value for every checked property (fixtures/body-on.html)."""
    doc = design_doc(screens=[("/", "on-scale body", "default", "")])
    return audit_once("body-on", {"index.html": ("body-on.html", None)}, doc)


OUTSIDE_PAGE_CHECKS = ("load", "page-error", "not-reached", "token")
LOAD_EXCEPTION_SCREENS = [("/bad.html", "failing screen", "default", "")]


def _load_exception_doc(rows=()):
    """No Tokens table, so no token finding joins the load failure; one Screens row, /bad.html (400)."""
    return design_doc(tokens=None, screens=LOAD_EXCEPTION_SCREENS, exceptions=rows)


@pytest.fixture(scope="session")
def load_exception_base_with_port(audit_once):
    """(the base run, the port its preview served on)."""
    port = _free_port()
    return audit_once("loadexc-base", {}, _load_exception_doc(), port=port), port


@pytest.fixture(scope="session")
def load_exception_base_run(load_exception_base_with_port):
    """The only screen answers 400, and the design doc has no Audit exceptions table."""
    return load_exception_base_with_port[0]


def _outside_page_findings(run):
    """(selector, check) of the base run's findings the audit builds outside the page."""
    return sorted({(f.selector, f.check) for f in main_findings(run.report) if f.check in OUTSIDE_PAGE_CHECKS})


def _load_exception_rows(base, port, other_check):
    """Audit exceptions rows for the base run's outside-page findings, the selector text carried over with
    the base run's port replaced by this run's, so a URL selector names this run's page."""
    run, base_port = base
    found = _outside_page_findings(run) or [("/bad.html", "load")]
    rows = []
    for selector, check in found:
        if other_check:
            check = "page-error" if check != "page-error" else "load"
        row = (selector.replace(f":{base_port}", f":{port}"), check, "accepted for the fixture")
        if row not in rows:
            rows.append(row)
    return rows


@pytest.fixture(scope="session")
def load_exception_accept_run(audit_once, load_exception_base_with_port):
    """The base run again, with a row naming each of its outside-page findings' check and selector text."""
    port = _free_port()
    doc = _load_exception_doc(_load_exception_rows(load_exception_base_with_port, port, other_check=False))
    return audit_once("loadexc-accept", {}, doc, port=port)


@pytest.fixture(scope="session")
def load_exception_other_check_run(audit_once, load_exception_base_with_port):
    """The base run again, with rows naming the same selector text and another outside-page check."""
    port = _free_port()
    doc = _load_exception_doc(_load_exception_rows(load_exception_base_with_port, port, other_check=True))
    return audit_once("loadexc-other", {}, doc, port=port)


EARLIER_REPORT = "# Earlier visual audit\n\nearlier-report-sentinel\n\nearlier summary: 7 measured, 0 exceptions\n"
EARLIER_LOG = "earlier-log-sentinel\n"
EARLIER_TILE = "earlier-tile.png"
EARLIER_FILES = {
    "report.md": EARLIER_REPORT.encode("utf-8"),
    "preview.log": EARLIER_LOG.encode("utf-8"),
    EARLIER_TILE: b"\x89PNG\r\n\x1a\n" + bytes(16),
}


@pytest.fixture(scope="session")
def bad_preview_run(audit_once):
    """A --preview value with no `, then <url>` part, over an --out holding an earlier report.md,
    preview.log and tile."""
    doc = design_doc(screens=[("/", "clean page", "default", "")])
    preview = shlex.join([sys.executable, "-c", "pass"])
    return audit_once("bad-preview", {"index.html": ("clean.html", None)}, doc, preview=preview, earlier=EARLIER_FILES)


# Reading the report and the tiles.


class Finding(NamedTuple):
    check: str
    selector: str
    measured: str
    expected: str
    line: str


_LEAD = re.compile(r"^\s*(?:[-*+]\s+|\d+\.\s+)?")


def _finding(raw):
    text = _LEAD.sub("", raw.replace("`", "")).strip()
    if " measured " not in text or " expected " not in text:
        return None
    head, _, tail = text.partition(" measured ")
    measured, _, expected = tail.partition(" expected ")
    check, _, selector = head.strip().partition(" ")
    return Finding(check.strip(":").lower(), selector.strip(), measured.strip(), expected.strip(), text)


def split_report(report):
    """(per-render lines, stress lines): the stress section starts at the first line naming "stress" that
    is not a finding line."""
    lines = report.splitlines()
    for index, line in enumerate(lines):
        if re.search(r"stress", line, re.IGNORECASE) and _finding(line) is None:
            return lines[:index], lines[index + 1 :]
    return lines, []


def _findings(lines):
    return [found for found in (_finding(line) for line in lines) if found is not None]


def main_findings(report):
    return _findings(split_report(report)[0])


def stress_findings(report):
    return _findings(split_report(report)[1])


def names(selector, element_id):
    """Whether a selector names the element with this id, as a whole token."""
    return re.search(r"(?<![\w-])" + re.escape(element_id) + r"(?![\w-])", selector) is not None


def naming(findings, check, *element_ids):
    """The findings of this check whose selector names any of the elements."""
    return [f for f in findings if f.check == check and any(names(f.selector, i) for i in element_ids)]


def numbers(text):
    return {float(value) for value in re.findall(r"\d+(?:\.\d+)?", text)}


def png_size(path):
    """(width, height) from a png's header."""
    head = path.read_bytes()[:24]
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def pngs(out):
    return sorted(out.glob("*.png"))
