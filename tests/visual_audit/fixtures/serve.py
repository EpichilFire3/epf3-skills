"""The preview command of the visual audit tests: Python's own HTTP server over the current folder.

  serve.py --port P [--delay S] [--record DIR] [--grandchild] [--exit-now]

--delay       seconds to wait before binding the port, so the audit has to poll for the URL
--record      a folder outside the repo: `pgid` (this process group) and `slots` (the EPF3_SLOTS this
              command sees, `<unset>` without it) are written there before anything else
--grandchild  start a sleeping child in this process group, its pid in DIR/grandchild
--exit-now    exit with status 3 after recording, never serving

Special paths, all others served from the folder:
  /bad.html          answers 400
  /flaky.html        answers 500 the first time, the file afterwards
  /hangup.html       closes the connection without a response
  /api/items*        served after one second
"""

import argparse
import os
import subprocess
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SLEEPER = "import time\ntime.sleep(3600)\n"


class Handler(SimpleHTTPRequestHandler):
    flaky_lock = threading.Lock()
    flaky_seen = False

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/bad.html":
            self.send_error(400, "Bad Request")
            return
        if path == "/flaky.html":
            with Handler.flaky_lock:
                first = not Handler.flaky_seen
                Handler.flaky_seen = True
            if first:
                self.send_error(500, "Internal Server Error")
                return
        if path == "/hangup.html":
            self.close_connection = True
            return
        if path.startswith("/api/items"):
            threading.Event().wait(1)
        super().do_GET()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--delay", type=float, default=0)
    parser.add_argument("--record")
    parser.add_argument("--grandchild", action="store_true")
    parser.add_argument("--exit-now", action="store_true")
    args = parser.parse_args()

    if args.record:
        record = Path(args.record)
        record.mkdir(parents=True, exist_ok=True)
        (record / "pgid").write_text(str(os.getpgid(0)), encoding="utf-8")
        (record / "slots").write_text(os.environ.get("EPF3_SLOTS", "<unset>"), encoding="utf-8")
        if args.grandchild:
            child = subprocess.Popen(
                [sys.executable, "-c", SLEEPER],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            (record / "grandchild").write_text(str(child.pid), encoding="utf-8")
    if args.exit_now:
        sys.exit(3)
    threading.Event().wait(args.delay)
    handler = partial(Handler, directory=os.getcwd())
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
