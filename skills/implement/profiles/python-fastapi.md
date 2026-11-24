# Stack profile: Python, FastAPI, SQLAlchemy 2.0, Alembic, Postgres

Loaded after `core.md` when `fastapi` is in `requirements.txt` or `pyproject.toml`: the repo, or the
app directory the ticket touches, is a Python FastAPI backend. Otherwise skip this profile. It
carries only what this stack adds: the verify commands, the rules that split on language or
framework, the docs-first API list, and the shape of each recurring kind of file. Where it is
silent, `core.md` decides; where both are silent, the repo's majority pattern decides.

## Verify

Read the `Makefile`, `pyproject.toml`, `ruff.toml`, `setup.cfg` and the test README before
running anything. Run what the repo has; say in the report what it lacks. Never add a config
file inside a ticket; that is `setup-skills`'s.

| Step | Command | If absent |
| --- | --- | --- |
| format | `ruff format <touched files>` | no config: run with ruff defaults on touched files only and say so |
| lint | `ruff check --fix <touched files>` | same |
| type check | `pyright <touched files>` or `mypy <touched files>` per the repo's config | none configured: skip, report it |
| radius run | `python3 <skill dir>/../run-tests/radius.py --base <base> --head HEAD`, then the pytest command it prints | a repo whose tests do not run on pytest, or a selector that fails: `all`, so the wide run alone in a first verify and no wide run in a fix round; the block says why |
| named tests, fix rounds | the repo's runner on the tests the findings name (`python -m unittest test.test_x` or `pytest tests/test_x.py`) | say what exists and what covers the change |
| wide run | the command named by the `Wide-run command:` line of the repo's `## Agent workflow` block, run as written through `epf3-slot --`; no such line: the full command, through `epf3-slot` as `worker.md` step 6 says (parallel where xdist is available); once, after the radius run | a suite that cannot pass for reasons outside the ticket: say so, do not fix it |
| generated files | `make openapi` after any route or schema change | never hand-edit `shared/openapi.json` |

Line length is whatever the repo's config says; with no config, do not reflow lines you did not
touch (core rule 21).

## Rules

Routes and sessions

- A route is plain `def` unless it awaits something. A blocking call inside `async def` freezes
  the event loop, and the session is sync SQLAlchemy. CPU-bound work in an async route goes
  through `run_in_threadpool`.
- The session is a `yield` dependency with `try/finally`, injected with `Depends`, never built in
  a handler.
- Functions that take a `session` do not commit. The route commits, once, at the end.
- Every route declares `response_model` and `status_code`. The OpenAPI export is the frontend's
  contract, so an undeclared shape is a contract bug.
- Routers carry no `prefix`; the prefix is applied once where routers are included. A new router
  is added to that list.

Types and schemas

- `X | None`, `list[X]`, `dict[str, X]`. Never `Optional`, `List`, `Dict`.
- Annotate every parameter and return on a function you write or touch. Do not annotate
  functions you did not touch.
- Pydantic `BaseModel` for every request body and response. Fields published to the frontend are
  camelCase; the schema file's naming lint is ignored for that reason and that reason only.
- ORM rows never leave the loader that fetched them. A dataclass crosses the internal boundary; a
  pydantic model crosses the HTTP boundary; a bare dict crosses nothing (core rule 23).
- Validation belongs in the pydantic model (`Field` constraints, `Literal`, validators), not in
  hand-written `if` chains in the route.

Errors

- `HTTPException` is raised only through the router's small get-or-404 helper, with a detail
  that names the thing that was missing. Nothing below a router raises an HTTP error.
- Coercers return `None` on anything unrecognised. They never raise and never guess.
- `except Exception` only at an HTTP boundary that must answer JSON, and only with the exception
  class name in the response. `raise ... from err` when re-raising. No bare `except`, no
  `except ...: pass`; a swallowed coercion gets one log line.
- No custom exception hierarchy until a third router needs the same domain error.
- No `assert` in application code.

Where logic lives

- Routers do web work only: validate, call, map to a status code. A route that runs several
  queries and assembles a nested response is a service function waiting to be moved; do not add
  a second one.
- Anything with arithmetic follows the reports split: a pure loader returning dataclasses,
  rules in one rules module, a pure `build(rows) -> table` per report. Report modules never see a
  session and never do arithmetic of their own.
- Never a second loader over the same tables. Extend the one that exists.
- Company and date filtering happen where the existing loader does them; do not move the
  boundary.

Comments and docstrings

- Module docstring on every module. A function docstring only where the function encodes a
  judgement call, and then it says why and cites the evidence. Never a docstring that restates a
  typed signature. Types go in the signature, never in an `Args:` section.
- A decision that cannot be resolved in code goes into the repo's decision log
  (`docs/SCHEMA-GAPS.md` where it exists) and is cited from the code, never guessed.

Logging

- None until a ticket needs it. Then stdlib `logging` at the router boundary, one logger per
  module, never sprinkled through loaders. No `print` outside `scripts/`.

Imports and layout

- Follow the package's majority: relative inside the app package, absolute in scripts and tests.
- Imports at the top of the file. Helpers defined above their first caller.
- `__init__.py` re-exports only what is genuinely public.

## Docs first

Check the installed version, then the docs, before writing any of these (core rule 26):

- FastAPI startup and shutdown: the `lifespan` parameter with an `asynccontextmanager`; the
  `@app.on_event` style is deprecated and is silently ignored once a `lifespan` exists.
- `Depends` with `yield`, dependency scope, `BackgroundTasks`, exception handlers, middleware.
- Pydantic v2: `model_config` with `ConfigDict`, `field_validator`, `model_validator`,
  `model_dump`; never the v1 `class Config`, `@validator`, `.dict()`.
- SQLAlchemy 2.0: `Mapped`, `mapped_column`, `select()`, `Session.execute`; never the legacy
  `Query` API. `Mapped[date | None]` takes the Python type, not the SQLAlchemy column type.
- Alembic `op` API, and the repo's own migration convention below, which disables autogenerate.
- `pydantic-settings` for configuration.

## Kinds and their shapes

The shape of each kind is stated here, and the nearest sibling is the reference. A sibling
that contradicts a line below is a Noticed item (manage-tickets, Discovered work), not a
pattern to copy.

**Router** (`routers/<area>.py`). One `APIRouter` per area, no prefix, tags set. A short comment
line `# VERB /path - purpose` above each decorator where the repo does that, or a route
`summary`; not both. The role guard is a dependency, bound to `_` unless its value is used.

**Endpoint**. `def`, fully annotated, `response_model` and `status_code` on the decorator, query
params bounded with `Query(...)`, session from `Depends(get_db)`. Twenty lines: validate, call,
map. Commits once, at the end, on a write.

**Dependency** (`db.py`, `security.py`). A `yield` dependency for the session; a factory
returning a dependency for role checks.

**Schema** (`schemas.py`). Pydantic models grouped by area under a short section comment where
the file already has them, camelCase fields, `Literal` for closed vocabularies, `Field` for
bounds.

**Model** (`models.py`). SQLAlchemy 2.0 declarative, `Mapped[...] = mapped_column(...)` one line
per column, relationships `viewonly` unless written through.

**Loader** (`reports/loader.py`, `aggregates.py`). Takes a session and filters, runs the queries,
returns dataclasses with derived figures as properties. The only module that touches ORM rows.

**Rule** (`reports/rules.py`). Pure functions over plain values, `float | None` in, one docstring
per rule stating the business decision and its evidence. Imported under its own name everywhere
it is used; never re-implemented.

**Report builder** (`reports/<name>.py`). A `COLUMNS` tuple and a pure `build(bills) -> table`.
No session, no arithmetic outside `rules`.

**Migration** (`alembic/versions/NNNN_<slug>.py`). Next zero-padded id as both filename and
`revision`; a docstring paragraph saying why; body is `op.execute` of raw SQL with
`IF NOT EXISTS` and `IF EXISTS`; `downgrade` is the exact inverse. The schema file in `db/` is
updated in the same commit. Autogenerate is off on purpose.

**Settings** (`config.py`). One `pydantic-settings` class behind a cached `get_settings()`. Every
new setting has a default and an `.env.example` line in the same commit.

**Script** (`scripts/*.py`). The only place `print` belongs. Absolute imports.
