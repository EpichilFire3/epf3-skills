# Stack profile: TypeScript, Next.js App Router, React, Apollo GraphQL, CSS Modules

Loaded after `core.md` and `frontend.md` when `next` is in `package.json` dependencies: the repo, or
the app directory the ticket touches, is a Next.js frontend. Otherwise skip this profile. It carries
only what this stack adds: the verify commands, the rules that split on the framework, the
docs-first API list, and the shape of each recurring kind of file. Where it is silent, `frontend.md`
decides, then `core.md`; where all three are silent, the repo's majority pattern decides.

## Verify

Read `package.json` scripts, `tsconfig.json`, `eslint.config.mjs` and `codegen.ts` before running
anything. Run what the repo has; say in the report what it lacks. Never add a config file or a
script inside a ticket; that is `setup-skills`'s.

| Step | Command | If absent |
| --- | --- | --- |
| format | `npx prettier --check <touched files>` | prettier is not a dependency and there is no config: skip, match the surrounding file by hand, report it |
| lint | `npx eslint <touched files>` | `next lint` was removed in Next 16; call `eslint` directly against the flat config |
| type check | `npx tsc --noEmit` | never skipped. Where it is not wired as a script, run it by hand; `epf3-slot -- next build` is the only other thing that surfaces a type error |
| radius run | `python3 <skill dir>/../run-tests/radius.py --base <base> --head HEAD`, then the command it prints (`npx jest --findRelatedTests` or `npx vitest related --run` over the changed files); the selector prints `all` with the reason for a change to the runner's configuration, a `tsconfig`, `package.json`, the lockfile or a setup file: the wide run alone in a first verify, no wide run in a fix round; the block says why | no runner and no test files: say so in the report, and do not add one inside a ticket |
| named tests, fix rounds | the repo's runner on the tests the findings name | same |
| wide run | the command named by the `Wide-run command:` line of the repo's `## Agent workflow` block, run as written through `epf3-slot --`; no such line: the full command, the repo's test script, through `epf3-slot` as `worker.md` step 6 says; once, after the radius run | absent: `epf3-slot -- npm run build` is the closest gate. Say that is what ran |
| generated files | `npm run codegen` after any GraphQL document change | never hand-edit `src/services/Gql/generated.ts`. `NEXT_PUBLIC_GRAPHQL_URL` is the schema source and takes a file path as well as a URL, so with no backend up, point it at the backend checkout's committed schema: `NEXT_PUBLIC_GRAPHQL_URL=../<backend-repo>/src/database/schema.gql npm run codegen` |

The type check runs with the repo's current flags. Do not turn a compiler flag on inside a ticket;
that is a sized ticket of its own.

## Rules

The server and client boundary

- `'use client'` goes on the smallest leaf that needs state, an effect or a browser API, never on
  a page or a layout. Server-rendered content reaches it through `children`.
- A client-only third-party component is wrapped in a one-line `'use client'` re-export of its
  own, rather than marking the page that uses it.
- Only the fields a client component renders cross the boundary. Never a whole row or a whole API
  response, because everything sent is readable in the payload.
- Any module that touches a secret, the database or `process.env` imports `server-only`.
- `await` for request data stays as deep in the tree as it can, and every uncached async read
  sits inside a suspense boundary.
- Providers wrap `{children}` in the deepest layout that needs them, never `<html>`.
- `metadata` and `generateMetadata` are server-only, one of the two per segment. Adding
  `'use client'` to a page that exports metadata loses it silently.

Server actions and route handlers

- A server action re-authenticates and re-authorises, ownership of the specific record included.
  The page's own check does not extend to it, and the action is a public endpoint.
- An action takes an id and the change, then re-reads the rest through the session. It never
  takes the whole entity from the client, and schema validation does not make that safe.
- An action returns what the UI renders, never a raw record.
- Reads, webhooks, third-party callers and streaming or binary responses are route handlers, not
  actions.
- Server actions dispatch one at a time. Do not gather them with `Promise.all` and expect
  parallelism.
- Nothing mutates during render: no cookie written, no revalidation, no write.

Data

- One data mechanism per kind of data. Where a repo runs Apollo and SWR side by side, new work
  goes through the generated Apollo hooks, and every SWR call site you meet is a Noticed
  item, not a pattern to copy.
- Per-request server loaders are wrapped in React's `cache()` so a page, its children and
  `generateMetadata` share one query.
- Every query is bounded. A large `limit` that exists to avoid paging is a Noticed item, and
  joining two result sets in the browser is a sign the query was the wrong shape.

Types and imports

- Types for anything the API returns come from `src/services/Gql/generated.ts`. Do not hand-write
  a type the schema already describes; it is the only local description of the schema, generated
  from the backend's committed schema file (`src/database/schema.gql`). What a field means, which
  date and which money field to use, is in `src/services/Gql/README.md`.
- Components are `function` declarations, not arrow functions assigned to a `const`.
- Named exports everywhere except the App Router files the framework requires to default-export:
  `page`, `layout`, `error`, `loading`, `not-found`, `template`.
- Import from the module that defines the symbol. No directory barrels over `utils`,
  `components`, `features`, `hooks` or the services; adding one is a regression. A component's own
  `index.ts` is not a barrel; it is part of the component's shape.

Styling

- CSS Modules, one `.module.css` beside the component, class names in PascalCase (`.Button`,
  `.ButtonPrimary`) reached through the imported `styles` object. No inline style objects, no
  utility-class framework such as Tailwind.
- Icons are SVG components from `react-icons/lia`, the Line Awesome set, never its webfont:
  `<LiaReceiptSolid />`, not `<i className="las la-receipt" />`. They render at
  1em in `currentColor`, so size and colour come from the parent's CSS, and a CSS rule that styles
  one selects `svg`.
- In `src/styles/css/color.css`, `--clr-<name>` is a hex colour and `--clr-<name>-rgb` is a bare
  triple (`30, 64, 175`). Only the `-rgb` form goes inside `rgb()` or `rgba()`:
  `rgba(var(--clr-primary-rgb), 0.5)`, but `var(--clr-danger)`. `rgb(var(--clr-danger))` is
  invalid, so the browser drops the declaration without a warning, and an error border silently
  never renders.

## Docs first

Check the installed version, then that version's own docs, before writing any of these (core rule
26). Next ships its docs inside the installed package, and pointing at them rather than writing
from memory is the single best-measured intervention on this stack: on the framework's own
evaluations it is worth thirteen to sixteen points of pass rate. Assume nothing here from an
earlier major version.

- Request data: `cookies`, `headers`, `draftMode`, `params` and `searchParams` are asynchronous in
  Next 16. The synchronous forms were removed, not deprecated.
- Caching: `'use cache'`, `cacheLife`, `cacheTag`, `revalidateTag` and its profile argument,
  `updateTag`, and what is no longer cached implicitly.
- Request middleware: the file the installed version reads, and which runtimes it supports.
- `next/image` and `next/font`: the current props, and which ones are deprecated.
- Metadata and route segment config.
- React 19: `ref` as a plain prop, `useActionState`, `use`, and the context value shorthand. Do
  not write `forwardRef`, `useFormState` or `<Context.Provider>`.
- Apollo Client 4 and `@graphql-codegen` client preset, including the import shapes a
  post-codegen fixer script, where the repo has one, exists to correct.
- `nuqs` for URL state, and `react-aria-components` props, from their own type definitions.
  Booleans are `is*` (`isDisabled`, `isOpen`, `isSelected`), and `Button` and `Link` take
  `onPress`, not `onClick`. An `onClick` on them bypasses react-aria's press handling.

## Kinds and their shapes

The shape of each kind is stated here, and the nearest sibling is the reference. A sibling
that contradicts a line below is a Noticed item (manage-tickets, Discovered work), not a
pattern to copy.

**Route page** (`src/app/<segment>/page.tsx`). A re-export of the implementation and nothing else,
`.tsx` even when the body is one line.

**Page implementation** (`src/pages_lib/<Name>Page/`). `<Name>Page.tsx` with `.types.ts`,
`.module.css` and `index.ts` beside it. The page composes features and hooks; it holds no query
and no arithmetic. Past about two hundred lines it is several components sharing a file, and the
next kind down is where they belong.

**Layout** (`src/app/layout.tsx`). One root layout. `<html>` is the outermost element, with
providers inside it around `{children}`. Fonts come through `next/font` at module scope; no
stylesheet is linked from a third-party origin. The global stylesheets are imported in this
order, each overriding the one before it: `reset.css`, `global.css`, `color.css`,
`custom-bootstrap.min.css`.

**Route handler** (`src/app/api/<name>/route.ts`). An exported `GET` or `POST` taking
`NextRequest`, returning `NextResponse.json`, with the auth check first. Twenty to forty lines:
validate, call, map to a status. A handler that assembles a nested response is a service function
waiting to be moved.

**Data hook** (`src/services/<area>/hooks/data/use<Name>.ts`). `'use client'`, the filter object
built with `useMemo`, the generated Apollo hook, the transform in a second `useMemo`, returning
the repo's `DataHookResult` shape. One query per hook. A hook that fetches, then fetches again
from the first result, is two hooks or one server query.

**Context provider** (`src/services/<area>/<Name>.context.tsx`). `createContext`, the provider,
and the `use<Name>()` reader in one file. The reader throws when it is used outside its provider;
a default object of no-op functions hides the bug instead of reporting it.

**UI primitive** (`src/components/<Name>/`). `<Name>.tsx`, `<Name>.types.ts`,
`<Name>.module.css`, `index.ts`, and a `.config.ts` or `.loading.tsx` only where the component
needs one. One exported component per file. Keyboard and focus behaviour comes from
`react-aria-components`, not from hand-written key handlers. A primitive that wraps a react-aria
component keeps its prop names: disabled styling reads `isDisabled`, never a `disabled` prop of
its own, or a disabled button looks enabled.

**Feature** (`src/features/<Name>/`). A primitive composed with data and layout for one screen
area. It may use a hook; it does not define one.

**API client** (`src/api/<area>/<name>.service.ts`). A class with private fields behind the area's
interface. It is the only place a fetch to a non-GraphQL endpoint is written.

**Generated GraphQL** (`src/services/Gql/generated.ts`). Never edited, never partially copied. It
is committed, and it is regenerated in the same commit as any document change.

**Util** (`src/utils/<name>.ts`). One named export per concern, re-exported from the existing
index. A util that generates example or placeholder data does not belong in the shipped tree.
