# Goal profile: frontend

Loaded after `core.md`, before the stack profile, on any ticket whose change runs in a browser.
Otherwise skip it. Thirty-three rules. It carries what frontend work adds and what no single stack
profile can state once: where state lives, who fetches, what a form promises, what reaches the
bundle, and what a keyboard and a screen reader can still do afterwards. Each rule carries the
mistake it prevents, so a rule whose mistake has stopped happening can be deleted.

A rule that is true of all code belongs in `core.md`; a rule that is one framework's idiom belongs
in that stack profile; a rule a linter enforces belongs in neither, and a great deal is now
linted: `eslint-plugin-react-hooks` v6 enables seventeen rules by default, including the
compiler-powered `set-state-in-effect` and `set-state-in-render`, and `jsx-a11y` carries
thirty-four. Dependency arrays, conditional hooks, mutated props, alt text, labels and ARIA
validity are theirs, not this file's. Where a stack profile is more specific about shape or idiom,
it wins. Where this file states a security or accessibility rule, no framework convention
overrides it. Where all three are silent, the repo's majority pattern decides.

## State and effects

1. Never fetch data in an effect. Fetch on the server, or through the project's query client.
   Prevents: a race between two responses, a waterfall, a double fetch under StrictMode, and no
   cache, dedupe or server rendering for any of it. The linter's `set-state-in-effect` catches
   only the synchronous case, so this one is yours.
2. Compute derived values during render. Never mirror a prop or another piece of state into
   `useState` and keep it in step with an effect. Prevents: two copies of one value that disagree
   for a render, and an extra pass to fix it.
3. Never copy a query result into local state. Read it where it is, or transform it through the
   data layer's own selector. Prevents: the cache updating while the screen shows the snapshot
   taken when the component mounted.
4. Put logic that runs because the user did something in the event handler, and logic that runs
   because the component was displayed in an effect. Reset state by changing the component's
   `key`, not by clearing fields. Prevents: requests sent from effects, effects that exist to
   notify a parent, and a growing list of reset-this-too lines that drift apart.
5. Key a list by a stable id from the data, never by the array index, wherever rows can reorder,
   filter or splice. Prevents: React reusing the wrong node, so typing in one row's input moves
   it to another.
6. Keep context for values that change rarely, the theme, the locale, the session, an injected
   client. Anything that changes on interaction belongs in local state or a store consumers can
   select from. Prevents: every consumer of the context re-rendering on every keystroke.
7. Subscribe to a browser or external store with `useSyncExternalStore`, and do application
   initialisation at module scope. Neither belongs in a mount effect. Prevents: tearing and
   hydration mismatch on things like online status and media queries, and initialisation running
   twice in development.

## Data and the server

8. Use one mechanism per kind of data across the repo, the one already there. Prevents: three
   caching layers with three invalidation stories, where no one can say which is authoritative.
9. Build cache keys from the feature's key factory, never as a literal at the call site.
   Prevents: a mutation invalidating a key no query uses, so the save succeeds and the screen
   never changes.
10. Start independent requests together and await them together. Await in sequence only when the
    second genuinely needs the first's result. Prevents: a waterfall where three independent
    calls take three round trips.
11. Fetch a collection once, where the list is. Never let each rendered row fetch for itself.
    Prevents: the client-side N+1, fifty requests for a fifty-row table.
12. End every mutation by invalidating or updating the exact entries it affected. Prevents: a
    successful save that leaves the old value on screen.
13. Render loading and error states from the data layer's own flags, or from a suspense boundary
    and an error boundary. Never a second hand-rolled loading flag beside them. Prevents: the
    spinner that never clears, and the error nobody surfaces.

## Forms and contracts

14. Define one schema per payload, derive the TypeScript type from it, and validate with that
    same schema on the server. Client validation is there for the person filling the form and
    proves nothing about the request. Prevents: a schema and an interface that drift, and a
    server that trusts a form because the form looked happy.
15. Take error state, dirty and touched flags, and submit-in-flight from the project's form
    library. Prevents: eighty lines of bespoke form state that mishandles reset and lets the
    button be pressed twice.
16. Keep a field controlled or uncontrolled for its whole life, and never let its value become
    undefined. Prevents: React's controlled-to-uncontrolled warning, and keystrokes that vanish.
17. Take request and response types from the generated client and regenerate it. Never hand-write
    or re-declare a type the generator owns. Prevents: a hand-maintained mirror of the API that
    is correct on the day it is written and silently wrong after the next backend ticket.

## What reaches the browser

18. Never put a secret in a variable with the public prefix the bundler exposes. Anything so
    prefixed is public source code after the build, and so is any literal beside it. Prevents:
    an API key or a signing secret shipped in the bundle, readable by anyone who opens the page.
19. Sanitise HTML where it is produced, before anything sets it as raw markup. Prevents: stored
    cross-site scripting, which React's own documentation calls trivial to introduce this way.
20. Keep an auth token in an httpOnly, Secure, SameSite cookie, or in memory. Never in
    `localStorage` or `sessionStorage`. Prevents: any one scripting flaw escalating to a full
    account takeover.
21. Validate every value arriving from a route segment, a query string, a form or a header
    against a schema before acting on it. Prevents: authorisation decided by a query parameter
    the caller typed.

## Accessibility

Automated checks reach roughly a third of the criteria that matter. These six are the ones they
do not reach.

22. Reach for the native element first: a button, a link with an href, an input with a label, a
    dialog. Rebuild one from a div and a role only when nothing native fits. Prevents: a control
    that passes the linter because its role is correct and is still inert to a keyboard.
23. Take any modal, menu, tab set, combobox or tooltip from the project's headless primitive
    library. Never hand-roll its keyboard and focus behaviour. Prevents: no arrow keys, no
    Escape, no focus trap, no focus restored on close.
24. Move focus deliberately when a dialog opens, when it closes, and when route content is
    replaced. Prevents: the least detectable failure in a single-page app, where the keyboard is
    left at the top of a page that is no longer there.
25. Tie every field error to its field, and announce anything that arrives asynchronously in a
    live region. Prevents: a screen reader user submitting a form and hearing nothing at all.
26. Never remove a focus outline without putting back one that is visible against its background.
    Prevents: the single most common failure measured in component-library audits.
27. Honour reduced-motion preferences in any animation you add. Prevents: motion that makes some
    people ill, which nothing in the toolchain will flag.

## Bundle and rendering cost

28. Import from the module that defines the symbol, never through an index that re-exports a
    whole directory, and do not add such an index. A folder's own index re-exporting its single
    component is the file shape, not a barrel. Prevents: the whole library arriving because one
    icon was imported, and build times measured in multiples.
29. Load anything heavy and off the first paint path on demand: editors, charts, maps, locale
    data. Prevents: a charting library in the opening bundle of a page whose chart is below the
    fold.
30. Virtualise any list that can reach a few hundred rows, sooner when a row is expensive.
    Prevents: thousands of live nodes and a table that stops responding as the data grows.
31. Where the compiler handles memoisation, neither add memoisation for referential stability nor
    remove what is already there. Prevents: memo noise on every component, and the opposite
    mistake, since removing existing memoisation can change what the compiler emits.

## Components and the design system

32. Read a component's own type definition or source before passing it a prop. Prevents: props
    borrowed from a similar library that this one has never had, which fail at runtime or, worse,
    are ignored.
33. Build from the design system's tokens for spacing, colour, radius and type. No arbitrary
    values, no inline style objects, no raw hex. Prevents: the one-off variant that looks right
    in one theme and breaks in the other. Where the token set comes from, and every other visual
    rule, is in `frontend-visual.md`.
