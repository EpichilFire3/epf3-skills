# Core profile

Loaded on every `implement` run, in every repo, before the stack profile. Thirty rules. Each
carries the mistake it prevents, so a rule whose mistake has stopped happening can be deleted. A
rule a linter enforces does not belong here; a rule that only one stack needs belongs in that
stack's profile. Read it whole; it is short on purpose.

## Read and extend

The group that matters most. Every rule below it is cheaper to follow once these hold.

1. Before writing, open the two nearest sibling files of every kind you will touch and match
   their layout, error shape, logger and injection. Prevents: a second way of doing what the
   repo already does one way.
2. Search for an existing helper, by name and in the shared folders, before writing one. If you
   write one anyway, the report names the existing one you checked and why it did not fit.
   Prevents: the duplicate formatter with a different default.
3. Add a method to the existing module before adding a file. A new file is for a new kind or a
   new entity, in the folder's existing shape. Prevents: parallel implementations.
4. One way per thing. No second logger, error type, loader, formatter, HTTP client or config
   reader. Prevents: divergent copies that disagree.
5. Never write against code you have not opened, and never import a package or call an API you
   have not seen in the repo or its docs. Prevents: invented signatures.

## Scope

6. Only what the ticket asks or clearly needs. A bug fix does not tidy its neighbours; a feature
   does not gain configurability. Prevents: the 400-line fix.
7. Something else worth fixing is a fold-in only when tiny, otherwise a Noticed item
   (manage-tickets, Discovered work), never a wider edit. Prevents: diffs nobody can review.
8. Do not delete code the ticket did not ask you to delete. Prevents: removing a fix you cannot
   see.
9. When a shape changes, change every caller in the same commit and delete the old one. No
   wrapper, re-export or alias unless a published contract requires it. Prevents: compatibility
   shims that never leave.
10. Add no flag, option, environment variable, parameter, stub or enum the ticket did not ask
    for. A switch the ticket asks for gets its removal ticket as a `propose ticket` Noticed
    item in your report. Prevents: the parameter seven
    endpoints accept and nothing reads.

## Density

11. Minimise the diff. Fewer lines beat elegant boilerplate. Prevents: volume, which predicts
    decay.
12. Extract only when the extracted form is shorter than the copies: a three-line body needs
    three callers, a two-line body five, a one-liner never. Two exceptions: a name that is a
    business rule, and an invariant that must not diverge. Prevents: functions that are all
    signature.
13. Write it inline first, then compress what exists. The abstraction is never written before
    its second instance. Prevents: the abstract base with one subclass.
14. A helper lives beside its callers. It moves to a shared folder when a second feature imports
    it. No `utils` or `helpers` dumping ground. Prevents: three hundred lines nobody imports.
15. No `Base*`, `Abstract*`, `*Manager`, `*Helper`, `*Util`, `*Utils`, `Generic*` unless the
    second implementation is in this diff. Prevents: speculation with a name.
16. Invert before you extract: guard clauses and early return first. Extract only when inversion
    has run out, and then a nameable piece, not a position in its parent. Prevents: `doStepTwo`.
17. Do not grow a file that is already the largest of its kind; put a new kind in a new module;
    never split a file unasked. Prevents: the 900-line service, and the unasked split.
18. Name length follows the distance from declaration to use. A name never repeats its container
    or its type. No `Data`, `Info`, `Object`, `Value`, `Helper`, `Manager`, `Process`, `Perform`,
    `Do` as filler. Functions start with a verb; booleans with `is`, `has`, `can`. Hard cap 30
    characters; over 24 needs a reason in the report. Prevents:
    `manageEntityRelationsAdditionDeletion`.

## Comments

19. Comment why, never what: the failure that forced the shape, the measured number, the
    document that broke the naive version, the invariant a later reader would "fix". A comment
    must say something the reader cannot recover from the code. Prevents: `// build where
    clauses` above the where clauses.
20. No step labels, no banner dividers, no commented-out code, no comment about the change you
    are making, no `TODO` without a ticket number. Prevents: comments addressed to this session.
21. Do not add docstrings, comments or type annotations to code you did not change. Prevents:
    fifty functions of churn in a one-function ticket.
22. When a comment claims a constraint, encode it as a type, a test or a lint rule and delete the
    comment. Prevents: the "do not remove" that gets removed.

## Types and errors

23. Data that crosses a function boundary is a class, a dataclass, a model or a named type. A map
    crosses only when its keys are open and its values are one type. No `any`, `Any`,
    `dict[str, Any]` or `Record<string, any>` at a boundary; foreign data is parsed into a type at
    the edge. Prevents: shapes that live in a README.
24. Validate at the boundary only: the request model, the schema, the database write. Inside,
    trust the types. No null check on a value that cannot be null. Prevents: guards that hide the
    invariant.
25. No catch or except block that does not change behaviour. Let it propagate. When wrapping,
    attach the cause; never rebuild the message by string concatenation. Prevents: swallowed
    errors, the fastest-growing defect in agent-written code.
26. Framework idioms for lifecycle, configuration, dependency injection, migrations, auth and
    middleware come from the installed version's docs, never from memory. Check the version, then
    the docs (Context7's `resolve-library-id` and `query-docs` when present, else the docs site).
    Prevents: the deprecated startup hook.
27. No suppression: `eslint-disable`, `@ts-ignore`, `# noqa`, `# type: ignore`, `as any`. When
    one is unavoidable it names the exact rule, carries a reason on the same line, and appears in
    the report. Prevents: six suppressions in a repo with no linter.

## Done means

28. Never edit, skip or delete a test to make a suite pass. A wrong test is a divergence.
    Prevents: green by deletion.
29. Run the formatter, the linter, the type check and the focused tests before reporting. Report
    the command and what it printed, never that it worked. Prevents: claimed success.
30. Never hand-edit a generated file; regenerate it in the same commit. No new file at the repo
    root; no notes, plans or summaries written as files; scratch deleted before the commit;
    `.gitignore` is not yours. Prevents: four root markdown files describing code that does not
    exist.
