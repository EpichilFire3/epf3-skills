"""A tester's page reaches local addresses only.

Expected values come from spec upstream-adoption, Failure 58 ("A tester's page that tries to reach an
address that is not local is refused the request.") and ticket #219, criterion 5. The host in every away
page ends in `elsewhere.invalid`, which never resolves: a request nobody refused fails at the name lookup
and is not printed as refused. The item excepts no kind of request, so a redirect, a WebSocket and a host
that only starts like a local address are cases of it (ledger ruling).
"""

import pytest

AWAY_PAGES = [
    pytest.param("/away-image.html", id="image"),
    pytest.param("/away-fetch.html", id="fetch"),
    pytest.param("/away-look-alike.html", id="host_that_starts_like_a_local_one"),
    pytest.param("/away-redirect.html", id="redirect"),
    pytest.param("/away-socket.html", id="web_socket"),
]


@pytest.mark.parametrize("path", AWAY_PAGES)
def test_request_to_an_address_that_is_not_local_is_refused(visit, lines_with, path):
    output = visit(path)

    assert lines_with(output, r"elsewhere\.invalid", r"refus|block") != [], (
        f"no line says the request was refused:\n{output}"
    )


def test_request_to_a_local_address_reaches_the_server(visit, shared_server):
    served_before = shared_server.served().count("/api/fine")

    visit("/sound.html")

    assert shared_server.served().count("/api/fine") == served_before + 1
