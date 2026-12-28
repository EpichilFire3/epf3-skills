"""Shows the status board's page in Chromium and prints what it shows and what it posts.

Run by conftest.py through uv with the pinned Playwright. The job, JSON on stdin: `html`, `data` (what the
extension posts to the page), `select` (text of a row to click), `pick` (text of an option to click after
it), `press_all`. The result, JSON on stdout: `text`, the page's visible text once the row is selected, and
`posted`, the messages the page sent the extension apart from its `ready`.

The page's controls have no names in the ticket or the spec, so `press_all` presses every one of them, each
on a fresh page, and gathers all that was posted (ledger, Rulings).
"""

import json
import sys

from playwright.sync_api import sync_playwright

ADDRESS = "http://board.test/"

# acquireVsCodeApi is what the editor gives a webview; the clock is pinned for any age the page shows.
EDITOR = """
window.posted = [];
Date.now = () => 1800000000000;
window.acquireVsCodeApi = () => {
  let state;
  return {
    postMessage: (message) => { window.posted.push(JSON.parse(JSON.stringify(message))); },
    getState: () => state,
    setState: (next) => { state = next; return next; },
  };
};
"""

# The page's own listener was added first, so it has drawn the data when this one runs.
SHOW = """(data) => new Promise((resolve) => {
  window.addEventListener('message', () => requestAnimationFrame(() => requestAnimationFrame(resolve)), {once: true});
  window.postMessage(data, '*');
})"""

SETTLE = "() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
CONTROLS = "main :is(button, input, a, summary, [role=button], [tabindex])"


def open_page(browser, job):
    """A fresh page showing the data, with the row selected and the option picked when the job names them."""
    page = browser.new_page(viewport={"width": 400, "height": 900})
    page.set_default_timeout(15000)
    page.add_init_script(EDITOR)
    page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=job["html"]))
    page.goto(ADDRESS)
    page.evaluate(SHOW, job["data"])
    for text in (job["select"], job["pick"]):
        if text is not None:
            page.locator("main").get_by_text(text).first.click()
            page.evaluate(SETTLE)
    return page


def posted(page):
    return [message for message in page.evaluate("() => window.posted") if message.get("type") != "ready"]


def main():
    job = json.load(sys.stdin)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = open_page(browser, job)
        result = {"text": page.locator("main").inner_text(), "posted": posted(page)}
        count = page.locator(CONTROLS).count() if job["press_all"] else 0
        page.close()
        for index in range(count):
            page = open_page(browser, job)
            page.locator(CONTROLS).nth(index).evaluate("(control) => control.click()")
            page.evaluate(SETTLE)
            result["posted"] += posted(page)
            page.close()
        browser.close()
    json.dump(result, sys.stdout)


main()
