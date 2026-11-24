# Stack profile: TypeScript, React, Vite, TanStack Query, Tailwind

Loaded after `core.md` and `frontend.md` when `vite` is in `package.json` and `next` is not: the
repo, or the app directory the ticket touches, is a React frontend built with Vite. Otherwise skip
this profile. It carries only what this stack adds: the verify commands, the rules that split on the
tooling, the docs-first API list, and the shape of each recurring kind of file. Where it is silent,
`frontend.md` decides, then `core.md`; where all three are silent, the repo's majority pattern
decides.

There is no server here. Everything in this tree runs in the browser, so every rule in
`frontend.md` about what reaches the bundle applies to every file, not just to a marked subset.

## Verify

Read `package.json` scripts, the `tsconfig` files and `eslint.config.js` before running anything.
Run each command from the app's directory (`frontend/` when the app lives there). Run what the
repo has; say in the report what it lacks. Never add a config file or a script inside a ticket;
that is `setup-skills`'s.

| Step | Command | If absent |
| --- | --- | --- |
| format | `npx prettier --check <touched files>` | prettier not installed: skip, match the surrounding file by hand, report it |
| lint | `npx eslint --max-warnings 0 <touched files>` | never skipped. A warning fails, as it does in `npm run lint` |
| type check | `npx tsc -b` | never skipped. Not `npx tsc --noEmit`: in the Vite layout the root `tsconfig.json` has `"files": []` and only references `tsconfig.app.json` and `tsconfig.node.json`, so it exits 0 without reading a file. `-b` checks both projects, the Vite configs included |
| radius run | `python3 <skill dir>/../run-tests/radius.py --base <base> --head HEAD`, then the command it prints (`npx vitest related --run` over the changed files); the selector prints `all` with the reason for a change to `vite.config.ts`, `vitest.config.ts`, a `tsconfig`, `package.json`, the lockfile or a setup file: the wide run alone in a first verify, no wide run in a fix round; the block says why | Vitest, with each `*.test.ts` beside the module it covers under `src/`. No related test: say so in the report |
| named tests, fix rounds | `npx vitest run <the test files the findings name>` | no covering file: say so in the report |
| wide run | the command named by the `Wide-run command:` line of the repo's `## Agent workflow` block, run as written through `epf3-slot --`; no such line: the full command, `npm test`, through `epf3-slot` as `worker.md` step 6 says; once, after the radius run | a repo on this stack without a test script: `epf3-slot -- npm run build`, which is `tsc -b && vite build`, is the closest gate. Say that is what ran |
| generated files | none, unless the repo has a generator | `src/types/api.ts` is a hand-written mirror of the backend's OpenAPI document. See the contract rule below |

Where no CI runs before the merge, the commit and push hooks and `ship`'s run are the only gates
before a merge, and nothing else builds the app. So run `epf3-slot -- npm run build` before the
closing commit of any ticket that touches `vite.config.ts`, `index.html` or a dependency.

## Rules

The API contract

- The backend's committed OpenAPI document (`shared/openapi.json` in the backend repo) is the
  contract. `src/types/api.ts` is a hand-written mirror of it with no generator, and nothing
  compares the two when a commit lands, so drift goes unnoticed unless the copy is exact.
- Change `src/types/api.ts` only against the current document, name the schema you copied in the
  report, and copy it exactly: field names, optionality and nullability. Never adjust a type to
  make the frontend compile.
- Adding a generator is a Noticed item, not part of a feature ticket. Report it the first time
  a ticket makes you edit that file.

Data

- Every call to the backend goes through `apiGet` or `apiSend` in `src/lib/api.ts`. No `fetch` in
  a component, a page or a hook, and no second HTTP wrapper.
- Each backend area has one module under `src/api/` that exports query and mutation hooks and
  nothing else. Components import hooks, never raw request functions.
- Query keys and the invalidation they pair with live in that same module, so a mutation and the
  queries it refreshes are read together.
- A failed request surfaces as the repo's `ApiError` and is rendered from the query's own error
  flag.

State and navigation

- Context is split across two files because the fast-refresh boundary requires it: the context
  object and its `use<Name>()` reader in `<name>Store.ts`, the provider component in
  `<Name>Context.tsx`. Keep the split when you add one.
- A draft being edited lives in a hook that owns the clone and its dirty flag, and adjusts state
  during render rather than in an effect.
- Where navigation is a state switch, not a router, a screen has no URL. Do not add a second
  navigation mechanism or a router alongside it inside a feature ticket; either is a Noticed
  item.

Styling

- Tailwind v4, configured in CSS. The tokens are the `@theme` block in `src/index.css`; there is
  no `tailwind.config.js` and adding one is not part of a ticket.
- Classes come from those tokens. No arbitrary bracket values, no inline style objects, no raw
  hex.
- Icons come from the installed icon set. Do not add a second one.

Mocks

- Handlers live in `src/mocks/` and start only when `VITE_USE_MOCKS` is `true`. A fixture is
  data, never a fallback a component silently falls back to when a request fails.
- A new endpoint used by the UI gets its handler in the same commit, so the tree still runs with
  the backend down.

## Docs first

Check the installed version, then that version's own docs, before writing any of these (core rule
26). The major versions here are recent and several of them renamed their public surface.

- TanStack Query v5: the single-object signatures, `isPending` against the old `isLoading`, and
  the current invalidation and `select` APIs.
- Tailwind v4: the CSS-first `@theme` configuration, and which v3 configuration file and
  directives no longer apply.
- React 19: `ref` as a plain prop, `useActionState`, `use`, and the context value shorthand. Do
  not write `forwardRef`, `useFormState` or `<Context.Provider>`.
- Vite: environment variable prefixing and `import.meta.env`, and which files the build inlines.
- MSW: the current handler and lifecycle API.
- `recharts`, and any hand-rolled primitive's own props, from their type definitions.

## Kinds and their shapes

The shape of each kind is stated here, and the nearest sibling is the reference. A sibling
that contradicts a line below is a Noticed item (manage-tickets, Discovered work), not a
pattern to copy.

**Entry** (`src/main.tsx`). Starts mocks conditionally, then mounts the root. Nothing else.

**Page** (`src/pages/<area>/<Name>.tsx`). A named export function. The query hook at the top, an
early return for loading and for error, then the layout. Around a hundred and thirty lines is the
established size; past two hundred it is holding more than one component and they get their own
files.

**API module** (`src/api/<area>.ts`). The queries, the mutations and the invalidation they share,
for one backend area. Sixty to eighty lines. It imports types from `src/types/api.ts` and never
declares its own shape for a response.

**HTTP layer** (`src/lib/api.ts`). One `apiGet`, one `apiSend`, one `ApiError`, one place the
auth token is attached. There is exactly one of these and no ticket adds a second.

**Context** (`src/context/<name>Store.ts` and `src/context/<Name>Context.tsx`). The reader throws
outside its provider.

**Draft hook** (`src/pages/<area>/use<Name>Draft.ts`). Owns the cloned draft, the dirty flag and
the reset. Derived values are computed during render.

**Table** (`src/components/TableCard.tsx` and its callers). The card shell, then a plain table
with a stable key on each row. Column definitions sit beside the page that uses them.

**UI primitive** (`src/components/<Name>.tsx`). One file, one named export, the props interface
directly above the component, token classes inline. No sub-folder and no index file.

**Chart** (`src/components/charts/<Name>.tsx`). A thin wrapper over the charting library that
takes already-shaped data. No fetching and no arithmetic inside it.

**Types** (`src/types/api.ts`). The mirror of the backend contract, one interface per schema, each
carrying the schema name it mirrors. Nothing else is declared here.

**Mocks** (`src/mocks/handlers.ts`, `src/mocks/fixtures.ts`). Handlers reference fixtures;
fixtures are plain data.

**Util** (`src/lib/<name>.ts`, `src/constants/<name>.ts`). Pure functions and constants. A rule
that encodes a business decision states it once, here, and is imported everywhere it applies.
