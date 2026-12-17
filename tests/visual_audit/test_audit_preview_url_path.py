"""A preview URL with a path, and no Screens table: the audit renders that URL as its one screen.

Expected values come from spec frontend-visual-suite Failure 11 (a repo with a preview command and no
Screens table gets one screen: the audit renders the preview URL as one screen in its default state and
reports "no Screens table").

Run (conftest.py): path_url_run. The preview URL is /app/landing.html, the only place the page carrying
#app-marker is served; that page's one measured value is a 13 px padding on #app-marker, off the fixture
theme's space scale (4, 8, 12, 16, 32 px), so a padding finding naming app-marker shows the page at that
path was the one rendered. The server root holds no index page.
"""


def test_audit_renders_the_page_at_the_preview_url_path(path_url_run):
    assert path_url_run.naming("padding", "app-marker") != [], path_url_run.describe()


def test_audit_with_a_path_url_still_reports_no_screens_table(path_url_run):
    assert "no screens table" in path_url_run.report.lower(), path_url_run.describe()
