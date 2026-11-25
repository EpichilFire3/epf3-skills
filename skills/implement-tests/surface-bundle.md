# The surface bundle

The only thing the test-author knows about the code. Built by the orchestrator, written into
the ledger under `## Bundle`, and rebuilt on every `needs surface`. The rule that makes the
design work: **nothing in the bundle is a statement.** Signatures, types, decorators,
docstrings, schemas and config. Never a body, never a description of what a function does
beyond its own docstring, never a line from a commit or a ledger.

Every command below is an existing tool. There is no wrapper script.

## What the bundle carries

| Section | Content | Source |
| --- | --- | --- |
| Seams | for each acceptance criterion, the route (method, path, request and response schema, status codes) or the operation (GraphQL type, args, result) or the exported contract (name, module, signature) that the criterion observes | the ticket's criteria, resolved against the map |
| HTTP contract | the slice of `openapi.json` for the seam's paths, or the slice of `schema.gql` for its operations, verbatim | the repo's generated contract, regenerated first |
| Signatures | the stub of each module the seams import from: signatures, type annotations, class attributes, docstrings, decorators | `stubgen` or `tsc --emitDeclarationOnly` |
| Models | the pydantic or DTO classes the seams take and return, as stubs | same |
| Harness | the test runner config file verbatim; the list of fixtures and helpers in the test directory with their signatures; the app factory or bootstrap signature; the settings model stub; the database fixture, if one exists, with its signature | the test directory and the stubs |
| Externals | each third-party boundary the seams cross (an HTTP client, a queue, a file store), as the adapter's signature, so the author knows where a fake is legal | the stubs, narrowed by the map |
| Runner | the exact radius-run, wide-run and full-run commands from the stack profile, the wide and full ones with their `epf3-slot --` wrapper | the profile plus the repo's scripts and its `Wide-run command:` line |

Each section names the file each entry came from, because the author needs import paths.

## What the bundle never carries

- A function body, a branch, a loop, a return statement, an assignment, a query.
- A description of behaviour that is not the code's own docstring. "Retries three times",
  "falls back to the default", "validates before saving" are all leaks.
- The implementer's ledger, its commits, its report, its rulings, or the diff.
- Existing tests outside the test directory. The author reads the test directory itself.
- Any file at the repo root, any config other than the test runner's.

## Building it

**1. Find the seams.** For each acceptance criterion, name the boundary it observes. Read
`docs/ARCHITECTURE.md` and `.epf3/recon/index.md` per `recon`'s read rules; dispatch `Explore` with the
criterion text and the question "which route, resolver or exported function does this
observation reach, and in which files" when the map does not settle it in a couple of reads.
`Explore` returns paths and names. It does not return what the code does.

**2. Regenerate the contracts.** Python: the repo's OpenAPI export (`make openapi` or the
profile's command) into its usual path; slice by the seam's paths with `python3 -c` over
`json`. TypeScript: the repo's schema emit (`npm run db:sync`, or boot-time emit); slice
`schema.gql` by type and operation name with `sed -n '/^type X/,/^}/p'`.

**3. Emit the stubs.** Only for the files step 1 named plus the models they import.

Python, mypy's stubgen with docstrings:

```bash
python3 -m mypy.stubgen --include-docstrings -o .epf3/implement-tests/stubs <file>...
```

When mypy is not installed, `python3 -m pydoc <module>` renders signatures and docstrings and
no bodies; paste its output. When neither runs, the fallback is `Explore` transcribing
signatures under this file's no-statement rule, and the report says the bundle was transcribed.

TypeScript, declaration emit:

```bash
npx tsc --declaration --emitDeclarationOnly --outDir .epf3/implement-tests/stubs <file>...
```

With a `tsconfig` the repo's flags apply; pass `-p` plus `--emitDeclarationOnly --outDir`.
Decorators are not in `.d.ts`; for NestJS routes and resolvers, add the decorator lines with
`grep -n -E '@(Get|Post|Put|Patch|Delete|Query|Mutation|ResolveField|Resolver|Controller)\(' <file>`,
which prints decorators and nothing below them.

**4. Inventory the harness.** `find <test dir> -name 'conftest.py' -o -name '*.setup.*' -o
-name 'jest.config*' -o -name 'vitest.config*' -o -name 'pytest.ini' -o -name 'setup.cfg'`, the
`[tool.pytest.ini_options]` block of `pyproject.toml`, and the stubs of every fixture and
helper module in the test directory. The author can read these files itself; the inventory is
so it knows they exist.

**5. Write the bundle** into the ledger, one section per row of the table above, each entry
prefixed by its source path. The first line under `## Bundle` is `Bundle at: <sha>`, the output of
`git rev-parse HEAD` as the bundle is written. Every refresh range starts there.

**6. Check it.** Before handing over, run over the bundle text:

```bash
grep -n -E '^\s*(return|if|for|while|try|with|await|raise|throw|const|let|var|yield)\b' <ledger>
grep -n -E '=\s*[^=>]' <ledger> | grep -v -E '(def |: .*=|\?: |= \.\.\.|Field\(|Query\(|= None|default)'
```

The first must print nothing under `## Bundle`. The second prints assignments; each hit is
either a default value in a signature (fine) or a leak (rebuild). A stub with a body
(`stubgen` emits `...`, `tsc` emits nothing) never trips the first grep; a transcription
might, and that is what the grep is for.

## Refreshing it after a code change

Before any test-author dispatch that follows a code change (a `run-tests` round after a `CODE`
dispatch, a `ship` fix wave), rebuild the entries for the source files changed since the bundle
was last built or refreshed. Every caller uses one range, `git diff --name-only <sha>..HEAD`,
where `<sha>` is the ledger's `Bundle at:` line (step 5). A bundle written before step 5 recorded
that line starts the range at the ledger's `Base:`, the head the bundle was built from. Keep the
changed files the bundle's entries came from, then run steps 3 and 6 above for those files only,
replacing their old entries under `## Bundle, round <k>`. A public signature that changed in that
range shows its new form before the author starts. The result is names, signatures and stubs,
never a body: the check of step 6 runs over the refreshed entries and a hit is rebuilt. Once it
passes, rewrite the `Bundle at:` line to `git rev-parse HEAD`, so the next refresh starts there;
a range that touches none of the bundle's files changes that line and nothing else.

The `surface` names a triager returns for a `TEST` or `HARNESS` verdict are resolved the same
way: each name to its stub, appended under `## Bundle, round <k>`.

## Extending it on `needs surface`

The author names a symbol, a route, a fixture or a shape. Resolve it with the map and
`Explore`, emit its stub with the same commands, append under `## Bundle, round <k>`, re-run the
check, resume the author with the names. Never answer the question in prose in the resume
message; the bundle is the only channel.

Three rounds on one ticket means the seam the ticket describes is not reachable from a black
box with the surface the code exposes. That is a finding about the code's interface, not about
the author: report `blocked`, and say which criterion and which missing surface.
