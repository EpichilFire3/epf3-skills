"""The testers' server: the machine check, the start and stop, the page limit and the screenshots.

Expected values come from ticket #219, criterion 2 ("At most three run at once, in one browser"), criterion
7 (a tester that fails reads `not run: <reason>`), criterion 9 ("Given a laptop short of memory or disk,
when testers are about to start, then the machine's real memory and disk are checked first"), criterion 4
(a screenshot with each finding), the technical constraint "Testers share the visual audit's preview start
and stop, its machine slot and its pinned Playwright", and the Bundle: `wait` exits 2 with the reason when
the server cannot answer, `stop` stops the browser and the preview, screenshots go to the --run folder.
"""

import os
import re

import pytest

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# A floor in GB above what any laptop has.
OUT_OF_REACH_GB = 1000000000

SHORT_MACHINES = [
    pytest.param({"mem_floor_gb": OUT_OF_REACH_GB}, r"\bmemory\b|\bRAM\b", id="memory"),
    pytest.param({"disk_floor_gb": OUT_OF_REACH_GB}, r"\bdisk\b", id="disk"),
]


@pytest.mark.parametrize("floors, reason", SHORT_MACHINES)
def test_serve_refuses_before_the_preview_when_the_machine_is_short(start_server, floors, reason):
    server = start_server(**floors)

    waited = server.wait()

    assert waited.returncode == 2, waited.output
    assert re.search(reason, waited.output, re.IGNORECASE), f"the reason names no shortage: {waited.output!r}"
    assert server.record("pgid") == "", "the preview was started on a machine that is short"


def test_wait_exits_two_with_the_reason_when_the_preview_exits(start_server):
    server = start_server("--exit-now")

    waited = server.wait()

    assert waited.returncode == 2, waited.output
    assert re.search(r"\bpreview\b", waited.output, re.IGNORECASE), f"no reason is given: {waited.output!r}"


def test_preview_runs_under_the_slot_wrapper(shared_server):
    slots = shared_server.record("slots")

    assert re.fullmatch(r"[1-9]\d*", slots), f"the preview saw EPF3_SLOTS={slots!r}"


def test_stop_ends_the_preview_process_group(start_server, needs_chromium):
    server = start_server()
    server.wait_until_ready()
    pgid = int(server.record("pgid"))

    server.command("stop")
    server.process.wait(timeout=120)

    with pytest.raises(ProcessLookupError):
        os.killpg(pgid, 0)


def test_three_testers_have_a_page_at_once(act, shared_server):
    act("first", "open", "/limit-a1.html")
    act("second", "open", "/limit-a2.html")

    act("third", "open", "/limit-a3.html")

    served = [path for path in shared_server.served() if path.startswith("/limit-a")]
    assert sorted(served) == ["/limit-a1.html", "/limit-a2.html", "/limit-a3.html"]


def test_fourth_tester_gets_no_page_while_three_are_open(act, shared_server):
    act("first", "open", "/limit-b1.html")
    act("second", "open", "/limit-b2.html")
    act("third", "open", "/limit-b3.html")

    act("fourth", "open", "/limit-b4.html")

    served = [path for path in shared_server.served() if path.startswith("/limit-b")]
    assert sorted(served) == ["/limit-b1.html", "/limit-b2.html", "/limit-b3.html"]


def test_shot_writes_a_png_into_the_run_folder(act, shared_server):
    act("visitor", "open", "/page-one.html")

    act("visitor", "shot", "broken-save")

    shots = [path.read_bytes()[:8] for path in shared_server.run.rglob("*broken-save*.png")]
    assert shots == [PNG_SIGNATURE]
