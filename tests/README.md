# tests

pytest tests of the skills' scripts, hooks and text, one directory per area. The repo has no
project file, so uv supplies pytest and pytest-xdist for each run.

Full run:

```bash
uv run --no-project --with pytest --with pytest-xdist python -m pytest -q -ra tests
```

Add `-n <workers>` to run it in parallel; run-tests and ship add it themselves.
