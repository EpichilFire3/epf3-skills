"""The preview command of the tester tests: a local server of small pages with planted faults.

  preview.py --port P --record DIR [--exit-now]

--record    a folder outside the repo: `pgid` (this process group), `slots` (the EPF3_SLOTS this command
            sees, `<unset>` without it) and `requests` (one served path per line)
--exit-now  exit with status 3 after recording, never serving

Any path not listed in PAGES or handled below is a plain page with no fault.
"""

import argparse
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# A name under .invalid never resolves, so a request that was not refused fails at the name lookup.
AWAY = "elsewhere.invalid"

ACTS = """
<button id="twice">Save</button>
<input id="box" aria-label="Name">
<script>
document.querySelector("#twice").addEventListener("dblclick", () => console.error("planted-double-click-fault"));
document.querySelector("#box").addEventListener("input", (event) => {
  if (event.target.value.length === 5000) console.error("planted-long-input-fault");
});
if (sessionStorage.getItem("seen")) console.error("planted-reload-fault");
sessionStorage.setItem("seen", "yes");
</script>
"""

PAGES = {
    "/throws.html": '<script>throw new Error("planted-uncaught-fault")</script>',
    "/console.html": '<script>console.error("planted-console-fault")</script>',
    "/rejected.html": '<script>fetch("/api/rejected")</script>',
    "/dropped.html": '<script>fetch("/api/hangs-up").catch(() => {})</script>',
    "/sound.html": '<script>fetch("/api/fine")</script>',
    "/acts.html": ACTS,
    "/away-image.html": f'<img alt="" src="http://{AWAY}/pixel.png">',
    "/away-fetch.html": f'<script>fetch("http://{AWAY}/data").catch(() => {{}})</script>',
    "/away-look-alike.html": f'<script>fetch("http://127.0.0.1.{AWAY}/data").catch(() => {{}})</script>',
    "/away-socket.html": f'<script>new WebSocket("ws://{AWAY}/socket")</script>',
}


class Handler(BaseHTTPRequestHandler):
    record = None
    lock = threading.Lock()

    def answer(self, status, kind, body, **headers):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        with Handler.lock, (Handler.record / "requests").open("a", encoding="utf-8") as log:
            log.write(path + "\n")
        if path == "/api/hangs-up":
            self.close_connection = True
        elif path == "/api/rejected":
            self.answer(400, "application/json", "{}")
        elif path == "/api/fine":
            self.answer(200, "application/json", "{}")
        elif path == "/away-redirect.html":
            self.answer(302, "text/plain", "", Location=f"http://{AWAY}/landing")
        else:
            body = PAGES.get(path, "<p>Nothing is wrong here.</p>")
            page = f'<!doctype html><html lang="en"><title>Fixture</title><h1>Fixture</h1>{body}</html>'
            self.answer(200, "text/html; charset=utf-8", page)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--record", type=Path, required=True)
    parser.add_argument("--exit-now", action="store_true")
    args = parser.parse_args()

    args.record.mkdir(parents=True, exist_ok=True)
    (args.record / "pgid").write_text(str(os.getpgid(0)), encoding="utf-8")
    (args.record / "slots").write_text(os.environ.get("EPF3_SLOTS", "<unset>"), encoding="utf-8")
    if args.exit_now:
        sys.exit(3)
    Handler.record = args.record
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
