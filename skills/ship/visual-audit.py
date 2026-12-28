#!/usr/bin/env python3
"""visual-audit: render a product repo's UI and measure it. Evidence for `ship` and the implementer, like a
suite run: the same pages give the same findings.

  visual-audit.py --preview "<command>, then <url>" --out DIR [--repo DIR]

  --preview  the value of the Agent workflow block's `- Preview command:` line: the command that serves the
             UI, a comma, `then`, and the URL it serves. It runs in --repo (default: the current folder)
  --out      the only folder the audit writes: report.md, preview.log, the tiles and their blurred copies. A
             tile is `<route>@<state>-<width>-<nn>.png`, route and state percent-encoded (`%2F` is a slash).
             Earlier report.md, preview.log and .png files in it are replaced, before anything else can fail
  --repo     the product repo; its docs/DESIGN.md, when there is one, names the screens, tokens and exceptions

Run it as a plain `python3`: with no Playwright to import it starts itself again through `epf3-slot --` (a
heavy command: a dev server and a browser) and `uv run --no-project --with <PLAYWRIGHT>`, so nothing is
added to the product repo. Exit 0: it ran and measured nothing. 1: it ran and the report holds measured
findings. 2: it could not run (the preview exited or never answered, no browser, a bad argument). The report
is written in every case, and the last line of it is the summary.

The design doc's machine-read parts are three Markdown tables under fixed headings:
  ## Tokens            name, axis (space, type, colour, radius; others are only checked for a value), role
  ## Screens           route, purpose, states, how each state is reached
  ## Audit exceptions  selector, check, reason
A Screens row's states are comma-separated; the state named `default` (or an empty cell) needs no rule. Its
"how reached" cell is `;`-separated `<state>: <way>`, a way being `url <path or url>` (a bare value that starts
with /, ? or http is a url too) or `intercept <pattern> empty|error [status]|loading`. A listed state with no
way is reported as not reached. A pattern is a substring, or a glob when it holds `*`. Only fetch and xhr
requests are answered, so a page the server renders is never changed by a rule.
An exception's check is the name a finding carries: padding, margin, gap, font-size, text-color,
background-color, border-color, border-radius, overflow, overlap, contrast, target-size, a11y, clipping (stress
only), and for the findings the audit builds outside the page: load, page-error, not-reached, token. A row
accepts one of the findings built outside the page when its selector is the finding's selector text (the
URL, the route or the token name) as written. In the page a row accepts the findings of its check on the
element or part of the page it names (`.wall`, `.wall *`), and a matching row also takes a stress finding
off the list and out of the count. The audit ignores a row whose selector matches every element of a screen
(a screen with more than one), and the report's Advisory section says so once for the row and route; the
Standards axis judges any other broad row.

Widths are 375, 768 and 1440 px, every render waits for network idle and the page's fonts with animations and
transitions off, and each screen renders once per state and width, with no retry. After measuring, the stress
pass replaces the page's text with long, unbreakable and non-Latin strings (and sets dir=rtl too when the
design doc names right-to-left users) and lists the overflow, overlap and clipping it did not already find.
"""
import argparse
import base64
import importlib.util
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple
from urllib.parse import quote, urljoin

sys.dont_write_bytecode = True

PLAYWRIGHT = "playwright==1.65.1"  # setup.py reads this to install the matching Chromium
VIEWPORTS = ((375, 812), (768, 1024), (1440, 900))
PREVIEW_WAIT_S = 90
RENDER_TIMEOUT_MS = 30000
CHECKS = ["offscale", "overflow", "overlap", "contrast", "target-size", "a11y"]
STRESS_CHECKS = ["overflow", "overlap", "clipping"]
QUIET_STYLE = "*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important;caret-color:transparent!important}"
SCREEN_JS = Path(__file__).with_name("visual-audit.js")
DEFAULT_STATE = "default"
AXIS_WORDS = (("colour", ("colo",)), ("spacing", ("space", "spacing", "gap", "pad")), ("type", ("type", "font", "text", "size")), ("radius", ("radius",)))


class Token(NamedTuple):
    name: str
    axis: str


class Way(NamedTuple):
    kind: str  # "url" or "intercept"
    target: str  # the url, or the pattern
    mode: str = ""  # empty, error or loading
    status: int = 500


class Screen(NamedTuple):
    route: str
    states: List[str]
    ways: Dict[str, Way]


class AuditException(NamedTuple):
    selector: str
    check: str
    reason: str


class Doc(NamedTuple):
    path: Optional[Path]
    tokens: Optional[List[Token]]
    screens: Optional[List[Screen]]
    exceptions: List[AuditException]
    has_rtl_users: bool


class Finding(NamedTuple):
    check: str
    selector: str
    measured: str
    expected: str
    tile: str = "-"
    exception: Optional[str] = None

    def line(self):
        return f"{self.check} {self.selector} measured {self.measured} expected {self.expected} {self.tile}"


class NotRun(Exception):
    """The audit could not start rendering: the preview, the browser or the arguments."""


class Run:
    """Everything one audit gathers, in report order."""

    def __init__(self, command, url, repo, out, doc):
        self.command, self.url, self.repo, self.out, self.doc = command, url, repo, out, doc
        self.renders: Dict[Tuple[str, str, str], List[Finding]] = {}
        self.stress: List[Tuple[str, str, str, Finding]] = []
        self.advisory: List[str] = []
        self.counts: Dict[str, int] = {}
        self.not_run: Optional[str] = None
        self.error: Optional[str] = None
        self.stopped = "not started"
        self.tiles = 0
        self.screens = 0

    def measured(self):
        return [f for found in self.renders.values() for f in found if f.exception is None]



def split_preview(text):
    command, sep, url = text.rpartition(", then ")
    if not sep or not command.strip() or not url.strip().startswith("http"):
        raise NotRun(f'--preview must read "<command>, then <url>", got: {text}')
    return command.strip(), url.strip().strip("`")


def slot_command():
    on_path = shutil.which("epf3-slot")
    if on_path:
        return [on_path, "--"]
    return [sys.executable, str(Path(__file__).resolve().parents[1] / "setup-skills" / "epf3-slot.py"), "--"]


def relaunch(argv, script=__file__):
    """Replace this process with the same script (the audit, or tester.py) under the slot wrapper and a uv-run Playwright, when it
    is not already both. EPF3_SLOTS is the wrapper's own mark, set for every command it runs."""
    has_playwright = importlib.util.find_spec("playwright") is not None
    in_slot = "EPF3_SLOTS" in os.environ
    if in_slot and has_playwright:
        return
    command = [] if in_slot else slot_command()
    if has_playwright:
        command.append(sys.executable)
    else:
        uv = shutil.which("uv")
        if not uv:
            raise NotRun("uv is not on the PATH: the audit runs its pinned Playwright through it")
        command += [uv, "run", "--no-project", "--with", PLAYWRIGHT, "python"]
    os.execvp(command[0], command + [str(Path(script).resolve()), *argv])


def table_after(text, heading):
    """The rows of the first Markdown table under `## <heading>`, as dicts keyed by lower-cased header."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(rf"^##\s+{heading}\s*$", l.strip(), re.I)), None)
    if start is None:
        return None
    rows = []
    for line in lines[start + 1:]:
        stripped = line.strip()
        if stripped.startswith("#"):
            break
        if not stripped.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip().replace("`", "").strip() for c in re.split(r"(?<!\\)\|", stripped.strip("|"))]
        rows.append([c.replace("\\|", "|") for c in cells])
    if len(rows) < 2:
        return []
    head = [h.lower() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:] if not all(re.fullmatch(r":?-{2,}:?", c) for c in r if c)]


def column(row, *words):
    return next((v for k, v in row.items() if any(w in k for w in words)), "")


def canonical_axis(cell):
    low = cell.lower()
    return next((axis for axis, words in AXIS_WORDS if any(w in low for w in words)), "other")


def parse_way(text):
    text = text.strip()
    hit = re.match(r"intercept\s+(\S+)\s*(?:->|\u2192)?\s*(empty|loading|error(?:\s+(\d{3}))?)", text, re.I)
    if hit:
        mode = hit.group(2).split()[0].lower()
        return Way("intercept", hit.group(1), mode, int(hit.group(3) or 500))
    hit = re.match(r"(?:url\s+)?((?:https?://|/|\?)\S*)", text, re.I)
    return Way("url", hit.group(1)) if hit else None


def parse_screen(row):
    states = [s.strip() for s in re.split(r"[,;]", column(row, "state")) if s.strip()] or [DEFAULT_STATE]
    ways = {}
    for segment in re.split(r";|<br\s*/?>", column(row, "reach", "how")):
        state, _, way = segment.partition(":")
        parsed = parse_way(way) if state.strip() else None
        if parsed:
            ways[state.strip().lower()] = parsed
    return Screen(column(row, "route") or "/", states, ways)


def read_design_doc(path):
    if not path.is_file():
        return Doc(None, None, None, [], False)
    text = path.read_text(encoding="utf-8", errors="replace")
    tokens = table_after(text, "Tokens")
    screens = table_after(text, "Screens")
    exceptions = [AuditException(column(r, "selector"), column(r, "check").lower(), column(r, "reason")) for r in table_after(text, "Audit exceptions") or [] if column(r, "selector")]
    return Doc(
        path,
        [Token("--" + re.sub(r"^(var\(|--)|\)$", "", column(r, "name")).lstrip("-"), canonical_axis(column(r, "axis"))) for r in tokens if column(r, "name")] if tokens else None,
        [parse_screen(r) for r in screens] if screens else None,
        exceptions,
        bool(re.search(r"right[- ]to[- ]left|\brtl\b", text, re.I)),
    )


def wait_for_url(url, proc):
    deadline = time.monotonic() + PREVIEW_WAIT_S
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise NotRun(f"preview exited with code {proc.returncode} before answering {url}")
        try:
            urllib.request.urlopen(url, timeout=2).close()
            return
        except urllib.error.HTTPError:
            return  # it answered; a 404 on the root is the app's business
        except (urllib.error.URLError, OSError):
            time.sleep(1)
    raise NotRun(f"preview did not answer {url} within {PREVIEW_WAIT_S} seconds")


def is_group_alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False


def stop_preview(proc):
    group = proc.pid
    proc.poll()  # reaps the leader: a zombie keeps the group signalable
    if not is_group_alive(group):
        return f"process group {group} had already exited"
    for sig, patience in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        try:
            os.killpg(group, sig)
        except ProcessLookupError:
            break
        end = time.monotonic() + patience
        while True:
            proc.poll()
            if not is_group_alive(group):
                return f"process group {group} stopped with {sig.name}"
            if time.monotonic() >= end:
                break
            time.sleep(0.1)
    proc.poll()
    return f"process group {group} STILL RUNNING after SIGKILL" if is_group_alive(group) else f"process group {group} stopped"


def route_handler(way):
    pattern = re.compile(".*".join(re.escape(part) for part in re.split(r"\*+", way.target)))

    def handle(route):
        request = route.request
        if request.resource_type not in ("fetch", "xhr") or not pattern.search(request.url):
            return route.continue_()
        if way.mode == "empty":
            route.fulfill(status=200, content_type="application/json", body="[]")
        elif way.mode == "error":
            route.fulfill(status=way.status, content_type="application/json", body="{}")
        # loading: the request is left open

    return handle


def state_url(base, screen, state):
    way = screen.ways.get(state.lower())
    if way and way.kind == "url":
        return urljoin(urljoin(base, screen.route), way.target)
    return urljoin(base, screen.route)


def make_finding(run, check, selector, measured, expected, tile="-"):
    """A finding the audit builds outside the page. An audit exception row accepts it the way the page script
    accepts the others, by check and selector, the selector being the text the finding carries."""
    row = next((e for e in run.doc.exceptions if e.check == check and e.selector == selector), None)
    return Finding(check, selector, measured, expected, tile, row.reason if row else None)


def blurred(browser, png, width, height):
    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
    try:
        encoded = base64.b64encode(png).decode()
        page.set_content(f'<body style="margin:0;overflow:hidden"><img style="display:block;filter:blur(10px)" src="data:image/png;base64,{encoded}">')
        return page.screenshot()
    finally:
        page.close()


def tile_page(browser, page, run, stem, width, height):
    """Viewport-height tiles of the whole page at device scale 1, and a blurred copy of the first."""
    total = max(height, page.evaluate("window.__audit.height()"))
    names = []
    for n, top in enumerate(range(0, total, height), start=1):
        name = f"{stem}-{n:02d}.png"
        png = page.screenshot(path=str(run.out / name), full_page=True, clip={"x": 0, "y": top, "width": width, "height": min(height, total - top)})
        if n == 1:
            (run.out / f"{stem}-blur.png").write_bytes(blurred(browser, png, width, min(height, total)))
        names.append(name)
    run.tiles += len(names)
    return names


def render(browser, run, screen, state, width, height, token_spec, seen):
    """One render of one screen in one state at one width, measured, tiled and stressed. Returns nothing:
    findings land in the run. A page that does not load is a finding and ends this render."""
    way = screen.ways.get(state.lower())
    url = state_url(run.url, screen, state)
    key = (screen.route, str(width), state)
    context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, reduced_motion="reduce")
    page = context.new_page()
    found: List[Finding] = []
    run.renders[key] = found
    errors: List[str] = []
    page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:160] if str(e) else "error"))
    try:
        if way and way.kind == "intercept":
            page.route("**/*", route_handler(way))
        holds = bool(way and way.kind == "intercept" and way.mode == "loading")
        try:
            response = page.goto(url, wait_until="load" if holds else "networkidle", timeout=RENDER_TIMEOUT_MS)
        except Exception as e:  # a navigation error is the finding
            found.append(make_finding(run, "load", url, str(e).strip().splitlines()[0][:160], "a page that loads"))
            return
        if response is not None and response.status >= 400:
            found.append(make_finding(run, "load", url, f"status {response.status}", "status below 400"))
            return
        page.add_style_tag(content=QUIET_STYLE)
        page.evaluate("document.fonts.ready.then(() => true)")
        if holds:
            page.wait_for_timeout(300)
        page.evaluate(SCREEN_JS.read_text(encoding="utf-8"))
        stem = f"{quote(screen.route, safe='')}@{quote(state, safe='')}"  # reversible, so no two screens share a tile
        names = tile_page(browser, page, run, f"{stem}-{width}", width, height)
        tokens = page.evaluate("(t) => window.__audit.tokens(t)", token_spec)
        for name in tokens["unresolved"]:
            if ("token", name) not in seen:
                seen.add(("token", name))
                found.append(make_finding(run, "token", name, "no value on the page", "a resolved value", names[0]))
        if tokens["notLocked"] and "spacing scale not locked" not in run.advisory:
            run.advisory.append("spacing scale not locked")
        if not run.counts:
            run.counts = {axis: len(values) for axis, values in tokens["sets"].items()}
        # a row whose selector matches every element of the screen accepts nothing in this render, the stress pass included
        whole = set(page.evaluate("(rows) => window.__audit.wholePage(rows)", [e.selector for e in run.doc.exceptions]))
        for e in run.doc.exceptions:
            line = f"audit exception `{e.selector}` {e.check} ignored on {screen.route}: it covers the whole page, name the element"
            if e.selector in whole and line not in run.advisory:
                run.advisory.append(line)
        exceptions = [{"selector": e.selector, "check": e.check, "reason": e.reason} for e in run.doc.exceptions if e.selector not in whole]
        for message in errors:
            found.append(make_finding(run, "page-error", url, message, "no uncaught error", names[0]))

        def measure(checks):
            result = page.evaluate("(a) => window.__audit.run(a)", {"checks": checks, "sets": tokens["sets"], "exceptions": exceptions})
            return [Finding(r["check"], r["selector"], r["measured"], r["expected"], names[min(int(r["top"] // height), len(names) - 1)], r["exception"]) for r in result]

        found.extend(measure(CHECKS))
        known = {(f.check, f.selector) for f in found if f.exception is None}
        for label, rtl in (("stress", False),) + ((("stress rtl", True),) if run.doc.has_rtl_users else ()):
            page.evaluate("(rtl) => window.__audit.stress(rtl)", rtl)
            for f in measure(STRESS_CHECKS):
                if f.exception is None and (f.check, f.selector) not in known:
                    known.add((f.check, f.selector))
                    run.stress.append((screen.route, str(width), f"{state} {label}" if rtl else state, f))
    finally:
        context.close()


def audit_screens(browser, run):
    base_screens = run.doc.screens
    if not base_screens:
        run.advisory.append("no Screens table")
        base_screens = [Screen(run.url, [DEFAULT_STATE], {})]
    run.screens = len(base_screens)
    token_spec = [{"name": t.name, "axis": t.axis} for t in run.doc.tokens] if run.doc.tokens else None
    seen = set()
    for screen in base_screens:
        for state in screen.states:
            if state.lower() != DEFAULT_STATE and state.lower() not in screen.ways:
                run.renders[(screen.route, "-", state)] = [make_finding(run, "not-reached", screen.route, f"state {state} has no way named", "a url or an interception rule")]
                continue
            for width, height in VIEWPORTS:
                render(browser, run, screen, state, width, height, token_spec, seen)


def write_report(run):
    measured = run.measured()
    accepted = [(key, f) for key, found in run.renders.items() for f in found if f.exception is not None]
    lines = ["# Visual audit", "", f"Preview: `{run.command}` at {run.url}", f"Preview process: {run.stopped}"]
    lines.append(f"Design doc: {run.doc.path if run.doc.path else 'none'}")
    if run.counts:
        empty = [a for a, n in run.counts.items() if n == 0]
        lines.append("Token set: " + ("Tokens table" if run.doc.tokens else "page root custom properties") + ", " + ", ".join(f"{a} {n}" for a, n in run.counts.items()) + (f"; not measured, no tokens: {', '.join(empty)}" if empty else ""))
    if run.not_run:
        lines += ["", f"Not run: {run.not_run}"]
    if run.error:
        lines += ["", f"Error: {run.error}"]
    for key, found in run.renders.items():
        shown = [f for f in found if f.exception is None]
        if shown:
            lines += ["", "## " + " ".join(key)] + [f.line() for f in shown]
    if accepted:
        lines += ["", "## Accepted exceptions"] + [f"{' '.join(key)}: {f.line()} (exception: {f.exception})" for key, f in accepted]
    lines += ["", "## Stress findings (advisory)"] + ([f"{' '.join(k[:3])}: {k[3].line()}" for k in run.stress] or ["none"])
    if run.advisory:
        lines += ["", "## Advisory"] + run.advisory
    summary = f"Summary: not run: {run.not_run}" if run.not_run else (
        f"Summary: {len(measured)} findings, {len(accepted)} exceptions, {len(run.stress) + len(run.advisory)} advisory"
        f" ({len(run.stress)} stress), {run.screens} screens, {len(run.renders)} renders, {run.tiles} tiles")
    lines += ["", summary]
    (run.out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def audit(run):
    proc = None
    try:
        with open(run.out / "preview.log", "wb") as log:
            proc = subprocess.Popen(run.command, shell=True, cwd=run.repo, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
            wait_for_url(run.url, proc)
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch()
                except Exception as e:  # no Chromium for this Playwright
                    raise NotRun("no browser: " + str(e).strip().splitlines()[0]) from e
                try:
                    audit_screens(browser, run)
                finally:
                    browser.close()
    except NotRun as e:
        run.not_run = str(e)
    except Exception as e:  # the report records what broke the run; the finally below still stops the preview
        run.error = f"{type(e).__name__}: {str(e).strip().splitlines()[0] if str(e).strip() else ''}"
    finally:
        if proc is not None:
            run.stopped = stop_preview(proc)
        print(write_report(run))
    return 2 if run.not_run or run.error else (1 if run.measured() else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--preview", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for old in [*out.glob("*.png"), out / "report.md", out / "preview.log"]:
        old.unlink(missing_ok=True)
    repo = Path(args.repo).resolve()
    run = Run(args.preview, "none", repo, out, read_design_doc(repo / "docs" / "DESIGN.md"))
    try:
        run.command, run.url = split_preview(args.preview)
        relaunch(sys.argv[1:])
    except NotRun as e:
        run.not_run = str(e)
        print(f"visual-audit: {e}", file=sys.stderr)
        print(write_report(run))
        print(f"report: {out / 'report.md'}")
        sys.exit(2)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # a stop request still reaches the finally that stops the preview
    code = audit(run)
    print(f"report: {out / 'report.md'}")
    sys.exit(code)


if __name__ == "__main__":
    main()
