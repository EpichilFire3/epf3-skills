#!/usr/bin/env python3
"""tester: the one program a UI tester's shell runs. `ship` starts a server that holds the preview and one
browser; each tester drives its own page through the client commands. `testers.md` says when.

  tester.py serve --preview "<command>, then <url>" --run DIR [--repo DIR]   (ship, in the background)
  tester.py wait  --run DIR      (ship) until the server answers; exit 2 with the reason when it cannot
  tester.py stop  --run DIR      (ship) stops the browser and the preview
  tester.py <action> --run DIR --as NAME ...   (testers): open [path], look, click, dblclick,
             type <selector> <text> [--repeat N], press <key>, back, reload, shot <label>, close

Every action prints the page's address and what went wrong since the last one: an uncaught error, a console
error, a response of 400 or more, a failed request, a refused address. Only this machine's addresses and the
preview's own host are reachable. Screenshots go to DIR. The server ends by itself when idle or too old, so
a dropped ship run leaves nothing behind. The preview start and stop, the slot and the pinned Playwright are
visual-audit.py's.
"""
import argparse
import importlib.util
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import List, NamedTuple
from urllib.parse import urljoin, urlsplit

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
MAX_PAGES = 3
IDLE_S = 15 * 60
LIFE_S = 45 * 60
START_WAIT_S = 10 * 60  # the server may queue for a machine slot
ACTION_TIMEOUT_MS = 10000
SNAPSHOT_CHARS = 8000
ACTIONS = ("open", "look", "click", "dblclick", "type", "press", "back", "reload", "shot", "close")
CRASHED = "crashed: "  # opens a reply to a request the server could not carry out


class Request(NamedTuple):
    """One line a client sends the server."""

    action: str
    name: str = "tester"
    args: List[str] = []
    repeat: int = 1
    token: str = ""


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def is_local(url, own_host):
    parts = urlsplit(url)
    if parts.scheme in ("data", "blob", "about"):
        return True
    host = parts.hostname or ""
    return host in ("localhost", "::1", own_host) or host.endswith(".localhost") or re.fullmatch(r"127(\.\d+){3}", host) is not None


def check_machine(folder):
    """The laptop's real memory and disk, against preflight's own floors."""
    preflight = load("preflight", HERE.parent / "one-shot" / "preflight.py")
    reading = load("machine", HERE.parent / "setup-skills" / "hooks" / "machine.py").read_machine()
    wsl = preflight.is_wsl()
    # Under WSL both figures count, and the host's is the one the reason names when both are short.
    host_gb = preflight.read_host_memory_gb() if wsl else None
    if host_gb is not None and host_gb < preflight.MEM_FAIL_GB:
        return f"short of memory: {host_gb:.1f} GB free on Windows"
    # An unreadable /proc is not a reason to skip.
    if reading and reading.avail_mb / 1024 < preflight.MEM_FAIL_GB:
        return f"short of memory: {reading.avail_mb / 1024:.1f} GB available"
    drive_gb = preflight.read_host_drive_gb() if wsl else None
    if drive_gb is not None and drive_gb < preflight.DISK_FAIL_GB:
        return f"short of disk: {drive_gb:.1f} GB free on C: behind WSL's virtual disk"
    disk_gb = shutil.disk_usage(folder).free / 1e9
    if disk_gb < preflight.DISK_FAIL_GB:
        return f"short of disk: {disk_gb:.1f} GB free"
    return None


class Visitor:
    """One tester's page and what went wrong on it since its last action."""

    def __init__(self, browser, own_host):
        self.context = browser.new_context(viewport={"width": 1280, "height": 800}, service_workers="block")
        self.context.set_default_timeout(ACTION_TIMEOUT_MS)
        self.faults = []
        def check(r):
            if not is_local(r.url, own_host):
                self.faults.append(f"refused address: {r.url[:200]}")

        self.context.on("request", check)
        # A WebSocket is not a request: only its page reports it.
        self.context.on("page", lambda p: p.on("websocket", check))
        self.context.on("requestfailed", lambda r: self.faults.append(f"request failed: {r.url[:200]}") if is_local(r.url, own_host) else None)
        self.context.on("response", lambda r: self.faults.append(f"status {r.status}: {r.url[:200]}") if r.status >= 400 else None)
        self.context.on("weberror", lambda e: self.faults.append(f"page error: {str(e.error)[:200]}"))
        self.context.on("console", lambda m: self.faults.append(f"console error: {m.text[:200]}") if m.type == "error" else None)
        self.page = self.context.new_page()


class Server:
    def __init__(self, browser, url, run):
        self.browser, self.url, self.run = browser, url, run
        self.host = urlsplit(url).hostname
        self.visitors = {}

    def act(self, req):
        name, action = req.name, req.action
        if action == "close":
            visitor = self.visitors.pop(name, None)
            if visitor:
                visitor.context.close()
            return "closed"
        if name not in self.visitors:
            if action != "open":
                return "no page yet: run open first"
            if len(self.visitors) >= MAX_PAGES:
                return f"refused: {MAX_PAGES} pages are already open; close one first"
            self.visitors[name] = Visitor(self.browser, self.host)
        visitor = self.visitors[name]
        out = []
        try:
            out += self.step(visitor.page, name, action, req)
        except Exception as e:  # a selector that matches nothing is news for the tester, not a crash
            out.append(f"failed: {str(e).strip()[:400]}")
        visitor.page.wait_for_timeout(300)  # lets the page react and the listeners report
        out = [f"url: {visitor.page.url}"] + out + visitor.faults
        visitor.faults.clear()
        return "\n".join(out)

    def step(self, page, name, action, req):
        args = req.args
        if action == "open":
            target = urljoin(self.url, args[0] if args else "")
            if urlsplit(target).scheme not in ("http", "https") or not is_local(target, self.host):
                return [f"refused address: {target}"]
            page.goto(target, wait_until="load")
        elif action == "look":
            return [f"title: {page.title()}", page.locator("body").aria_snapshot()[:SNAPSHOT_CHARS]]
        elif action in ("click", "dblclick"):
            getattr(page, action)(args[0])
        elif action == "type":
            page.fill(args[0], args[1] * req.repeat)
        elif action == "press":
            page.keyboard.press(args[0])
        elif action == "back":
            page.go_back()
        elif action == "reload":
            page.reload()
        elif action == "shot":
            path = self.run / f"{name}-{re.sub(r'[^A-Za-z0-9_-]', '-', args[0])[:40]}.png"
            page.screenshot(path=str(path))
            return [f"screenshot: {path}"]
        return []


def listen(server, sock, token):
    born = time.monotonic()
    sock.settimeout(IDLE_S)
    while time.monotonic() - born < LIFE_S:
        try:
            conn, _ = sock.accept()
        except socket.timeout:
            return
        with conn, conn.makefile("rw", encoding="utf-8") as stream:
            conn.settimeout(30)
            try:
                req = Request(**json.loads(stream.readline()))
                if req.token != token:
                    continue
                stop = req.action == "stop"
                stream.write("stopped" if stop else server.act(req))
                stream.flush()
                if stop:
                    return
            except Exception as e:  # one bad request never ends the other testers' pages
                reason = f"{type(e).__name__}: {str(e).strip()[:400]}"
                print(f"tester: {reason}", file=sys.stderr)
                with suppress(OSError):  # a client that has gone needs no reply
                    conn.sendall((CRASHED + reason).encode())


def serve(args, argv):
    run = Path(args.run).resolve()
    run.mkdir(parents=True, exist_ok=True)
    audit = load("visual_audit", HERE / "visual-audit.py")
    proc = None
    try:
        command, url = audit.split_preview(args.preview)
        audit.relaunch(argv, __file__)
        short = check_machine(run)
        if short:
            raise audit.NotRun(short)
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        with open(run / "preview.log", "wb") as log:
            proc = subprocess.Popen(command, shell=True, cwd=Path(args.repo).resolve(), stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        audit.wait_for_url(url, proc)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            # Everything but loopback and the preview's host goes to a proxy that is not there: this holds
            # for redirects and websockets too, which request routing does not see. `<-loopback>` drops
            # Chromium's implicit bypasses, link-local addresses among them; it must come first, so the
            # entries after it still apply.
            host = urlsplit(url).hostname
            browser = p.chromium.launch(args=[
                "--proxy-server=http://127.0.0.1:9",
                f"--proxy-bypass-list=<-loopback>;localhost;*.localhost;127.0.0.1/8;[::1];{host}",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            ])
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                sock.listen()
                token = secrets.token_hex(16)
                (run / "tester.json").write_text(json.dumps({"port": sock.getsockname()[1], "token": token}))
                print("tester: ready", flush=True)
                listen(Server(browser, url, run), sock, token)
            browser.close()
    except Exception as e:
        reason = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
        (run / "not-run.txt").write_text(reason + "\n")
        print(f"tester: not run: {reason}", file=sys.stderr)
        return 2
    finally:
        (run / "tester.json").unlink(missing_ok=True)
        if proc is not None:
            print(audit.stop_preview(proc))
    return 0


def wait(run):
    deadline = time.monotonic() + START_WAIT_S
    while time.monotonic() < deadline:
        if (run / "tester.json").is_file():
            print("ready")
            return 0
        if (run / "not-run.txt").is_file():
            print("not run: " + (run / "not-run.txt").read_text().strip())
            return 2
        time.sleep(1)
    print("not run: the tester server did not start in time")
    return 2


def send(run, request):
    try:
        server = json.loads((run / "tester.json").read_text())
        with socket.create_connection(("127.0.0.1", server["port"]), timeout=120) as conn:
            conn.sendall((json.dumps(request._replace(token=server["token"])._asdict()) + "\n").encode())
            reply = b"".join(iter(lambda: conn.recv(65536), b""))
    except (OSError, ValueError) as e:
        print(f"tester: no server answers: {e}", file=sys.stderr)
        return 2
    text = reply.decode()
    if not text or text.startswith(CRASHED):
        print(f"tester: {text or 'the server closed without a reply'}", file=sys.stderr)
        return 2
    print(text)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("action", choices=("serve", "wait", "stop") + ACTIONS)
    ap.add_argument("args", nargs="*")
    ap.add_argument("--run", required=True)
    ap.add_argument("--as", dest="name", default="tester")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--preview", default="")
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()
    run = Path(args.run).resolve()
    if args.action == "serve":
        for old in [*run.glob("*.png"), run / "not-run.txt", run / "tester.json"]:
            old.unlink(missing_ok=True)
        sys.exit(serve(args, sys.argv[1:]))
    if args.action == "wait":
        sys.exit(wait(run))
    sys.exit(send(run, Request(args.action, args.name, args.args, max(1, min(args.repeat, 100000)))))


if __name__ == "__main__":
    main()
