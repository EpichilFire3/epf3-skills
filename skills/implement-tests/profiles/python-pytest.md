# Stack profile: Python, pytest, FastAPI, SQLAlchemy 2.0, Postgres

Loaded after `core.md` when `fastapi` is in `requirements.txt` or `pyproject.toml`: the repo, or the
app directory the ticket touches, is a Python FastAPI backend. Otherwise skip this profile, except
that `run-tests` and `ship` read its Commands table for the radius, wide and full run rows and the
xdist check in any repo whose tests run on pytest. It
carries only what this stack adds: the commands the orchestrator runs, the rules that split on
language or framework, the docs-first API list, and the shape of each recurring kind of test. Where
it is silent, `core.md` decides; where both are silent, the nearest sibling test file decides.

The standard is pytest. A repo whose existing tests are `unittest.TestCase` keeps them (pytest
collects them); new tests are pytest functions. The cleanup that converts the rest is a ticket,
not this skill's.

## Commands, run by the orchestrator, never by the author

| Step | Command | If absent |
| --- | --- | --- |
| collect gate | `python3 -m pytest --collect-only -q <new test files>` | pytest not installed: say so, skip the gate, report it |
| hygiene | `python3 <skill dir>/hooks/check-test-hygiene.py <new test files>` | always available |
| lint on tests | `ruff check --select PT,B011,B017 <new test files>` | no ruff: skip, report it |
| surface stubs | `python3 -m mypy.stubgen --include-docstrings -o .epf3/implement-tests/stubs <files>` | no mypy: `python3 -m pydoc <module>`, then `Explore` transcription, per `surface-bundle.md` |
| contract | the repo's OpenAPI export (`make openapi`), sliced with `python3 -c` over `json` | no export target: the route decorators via `grep -n -E '@router\.(get|post|put|patch|delete)\('` |
| radius run, for `run-tests` | `python3 -m pytest <selection> -p no:cacheprovider -q -ra --durations=0`, `<selection>` being the test ids of the radius block's Selection | |
| xdist check, for `run-tests` and `ship`, once per run | the full command's runner, up to and including `pytest`, then `--help`, piped to `grep -q -- --numprocesses`; exit 0 is available; any other result, including a check that itself errors, is not available | a full command whose runner cannot be read off it (a Makefile target or script that hides it): not available |
| full run, for `run-tests` and `ship`, xdist available | `epf3-slot --slots <N> -- sh -c '<full command> -n "$EPF3_SLOTS"'` | |
| full run, for `run-tests` and `ship`, xdist not available | `epf3-slot -- <the command in the test README or `Makefile`>`; else `epf3-slot -- python3 -m pytest -q -ra` | |
| wide run, for `run-tests` and `ship` | the command named by the `Wide-run command:` line of the repo's `## Agent workflow` block, run as written; no such line: the full run above | |
| flake probe, for `run-tests` | `python3 -m pytest <test id> -q --count 3` with `pytest-repeat`, else three plain runs | |

The full command is the command in the test README or `Makefile`, else `python3 -m pytest -q -ra`.
The xdist check runs the same interpreter and runner prefix as that command, because a tool that
builds its own environment does not see a system-wide xdist. Take the command's runner up to and
including `pytest` and add `--help | grep -q -- --numprocesses`: pytest lists that option only when
xdist loads in that environment, and `-p <plugin> --version` exits 0 even for a plugin that does not
exist, so it proves nothing: `python3 -m pytest --help | grep -q -- --numprocesses`, `uv run pytest --help |
grep -q -- --numprocesses`, `poetry run pytest --help | grep -q -- --numprocesses`, `.venv/bin/pytest --help |
grep -q -- --numprocesses`. `<N>` is the `slots` figure of `epf3-slot --status`: the
machine's slot count, which the wrapper caps at anyway. The worker count is `$EPF3_SLOTS`, which
the wrapper sets to the slots the command runs with, never `-n auto`; a command that got no slot
runs with 1. A full command that reaches pytest through a Makefile target or script is not available and runs
serial, so no `-n` is ever appended to it. A check that itself errors reads the same way: not available, the full
run serial, and the check's error line goes to the ledger beside the checked command. Radius runs never
get `-n`. The skills never add xdist or edit the repo's pytest options.

Every full run also records its timing (`../run-tests/SKILL.md`, step 4): a full command whose runner can be read gets `--durations=25`
(one that reaches pytest through a Makefile target or script runs unchanged, with no flag appended), and the
runner's `in <seconds>s` summary line is what the history script reads.

`-ra` prints the short summary of every non-pass. `--strict-markers` and `xfail_strict` belong
to the repo's config, which is `setup-skills`'s; the hygiene sensor bans the markers
anyway.

## Rules

Layout and collection

- Files `tests/<area>/test_<behaviour>.py`, functions `test_<scenario>_<outcome>`, no test
  classes unless the siblings use them. A `tests/__init__.py` follows the repo's majority;
  never add one to a repo that has none.
- Shared fixtures go in the nearest `conftest.py`; a fixture used by one file stays in that
  file. `autouse` only for the isolation fixture.
- Every custom marker must already be registered in the repo's config. Do not add markers.

Fixtures and the harness

- The app fixture builds the app through its factory or imports the module-level app named in
  the bundle; the client is `httpx.AsyncClient(transport=ASGITransport(app=app),
  base_url="http://test")` for async tests and `fastapi.testclient.TestClient` for sync ones.
  `ASGITransport` does not run lifespan; when the bundle shows a `lifespan`, wrap with
  `asgi_lifespan.LifespanManager` if the repo has it, else say so in a `partial` row.
- Async tests use whichever of `pytest.mark.anyio` or `pytest-asyncio` the siblings use, never
  both. With neither present and async routes to test, the fixture uses `TestClient`, which
  drives async routes synchronously.
- The database fixture is the repo's. Where the repo has none and the bundle shows a
  `get_db` dependency and an engine, build one from the SQLAlchemy 2.0 external-transaction
  recipe: `connection.begin()`, `Session(bind=connection, join_transaction_mode=
  "create_savepoint")`, rollback in teardown, override `get_db` through
  `app.dependency_overrides` and clear it in teardown. The engine URL comes from the settings
  stub's test setting; with no such setting, `blocked` naming it.
- Never an in-memory SQLite stand-in for a Postgres app unless the siblings already do it: it
  masks type affinity, JSON operators, timezone handling and constraint behaviour.
- `app.dependency_overrides` replaces only external dependencies (an auth provider, a
  third-party client). Never override a service or a loader the application owns.
- Time through `time_machine.travel` or `freezegun.freeze_time`, whichever the repo has; with
  neither, `monkeypatch` the clock function at the name where the seam looks it up, per the
  bundle. Outbound HTTP through `respx` with `assert_all_called` and `assert_all_mocked` at
  their defaults, or `monkeypatch` of the adapter's method when respx is absent.

Assertions

- Plain `assert` on literals; `pytest.raises(ExcType, match=r"...")` with only the raising
  call inside the block; `pytest.approx` for floats.
- A validation failure asserts `response.status_code == 422` and the `loc` and `type` of
  each error in `response.json()["detail"]`, not a substring of the whole body.
- Response bodies asserted key by key on the fields the ticket's spec items state. A whole
  body against a literal dict only in the ticket that owns that contract's freeze (core
  rule 14).
- `@pytest.mark.parametrize` with `ids=` for every edge-case table; `pytest.param` never
  carries a marker.

Properties

- `hypothesis` with `@given`, `@settings(derandomize=True)` or a fixed `seed`, `max_examples`
  at the default, `@example` for each boundary from the matrix. Only where the spec states an
  invariant. Absent from the repo: a `blocked` line.

## Docs first

The bundle carries versions. Before writing any of these, check the installed version's docs
(Context7 when present, else the docs site), because the API moved:

- `pytest-asyncio` mode and `loop_scope`; the `event_loop` fixture is gone in 1.0.
- `httpx.ASGITransport` and lifespan handling.
- FastAPI `dependency_overrides`, `TestClient` as a context manager for lifespan.
- SQLAlchemy 2.0 `Session` with `join_transaction_mode`.
- Pydantic v2 `ValidationError.errors()` shape (`type`, `loc`, `msg`, `input`).

## Kinds and their shapes

**Route test** (`tests/<area>/test_<behaviour>.py`). Module docstring naming the seam and the
spec items covered. The client fixture from conftest. One function per matrix row, arrange
through the seam or the database fixture, one request, assertions on status and body, then on
the observable side effect through a second seam or a read query on the session fixture.

**Contract test** (same directory, `test_<contract>.py`). For a named pure function or rules
module in the spec's constraints: parametrised table of literal inputs and outputs from the
spec, one call per row, and the property test where an invariant is stated.

**Failure test** (in the route test file, a second parametrised table). Each spec failure item
as one row: the input, the status, the error location and type, and the assertion that the
success side effect did not happen.

**Conftest** (`tests/conftest.py`). Only when the siblings have none: the app fixture, the
client fixture, the database fixture with rollback, the dependency override and its teardown.
Nothing else. No fixture imports an application module other than the app factory, the
settings and the session dependency named in the bundle.
