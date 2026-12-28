# Core test profile

Loaded on every `implement-tests` run, in every repo, before the stack profile. Twenty-nine
rules. Each carries the mistake it prevents, so a rule whose mistake has stopped happening can
be deleted. A rule the hygiene sensor or a linter enforces is listed there, not here. Read it
whole; it is short on purpose.

## Where the truth comes from

The group that matters most. The author cannot see the code, and these rules are what makes
that a strength instead of a handicap.

1. Every expected value is a literal taken from the spec or hand-derived from a bound the
   spec gives, written into the test as that literal. Never computed by a helper, never
   produced by calling the seam under test. Prevents: the mirror assertion that passes
   whatever the code does (measured: tests written with the code in view catch 14 percent of
   its faults; independent tests catch 25).
2. Before writing a test body, write in the matrix the production change that would make it
   fail. A test whose only failing change is an intentional decision (a constant's value, a
   message's wording, a private structure) is a change detector: test the behaviour that
   depends on the decision instead. Prevents: tests that fire on redesign and sleep through
   bugs.
3. Where the spec gives no value and no bound, assert only what it does say, and mark the
   matrix row `ambiguous` with the question. Never pick a plausible value. Prevents: a guess
   locked in as an oracle, which `run-tests` then defends against correct code.
4. Test at the seam the acceptance criterion observes: the route, the operation, the named
   contract. Never a helper, a private attribute, an internal class, or a call on a
   collaborator. Prevents: tests coupled to a shape the author imagined, which break on
   refactor and pass on bugs.
5. One behaviour per test, one action in the middle, one concept asserted. A test whose name
   needs "and" is two tests. Prevents: a failure that names three possible breaks.

## Doubles

6. No test double for anything the application owns: no mock of a service, a repository, a
   loader, a rules module, a mapper. The real app through the test client, the real database
   through the harness. Prevents: the test that verifies the mock (36 percent of agent
   commits add mocks, against 26 for humans; Google rewrote 50,000 mock tests to fakes and
   the suite got faster).
7. A double is legal only at an external boundary the surface bundle declares (an HTTP client
   to a third party, a queue, a file store, the clock), and it is a fake or a recorded
   response, never a bare mock returning whatever the assertion needs. Unhandled requests are
   errors. Its return values, errors and writes come from the surface bundle's contract or from a
   recorded response, never from a guess. When neither gives one, the matrix row reads `partial`
   and names the missing behaviour, and no test asserts on it. Prevents: a fake that accepts
   anything and verifies nothing.
8. The double earns no assertions. Never assert that a call happened, how many times, or with
   what, unless the spec states that side effect as behaviour (an email sent, a record
   written). Then assert the effect, not the call. Prevents: tests that fail when the mock is
   removed and never otherwise.
9. When a double must be built, it mirrors the complete real shape from the bundle, every
   field, not only the ones the test reads. Prevents: the partial mock that passes while
   integration breaks on a field the test omitted.

## Inputs

10. Every applicable section of `edge-cases.md` has a matrix row, and every `covered` row has
    a test. A criterion an earlier ticket's test already proves is an `existing` row citing
    that test, and gets no new test. The happy path is one row among many. Prevents: the happy-path suite (three
    quarters of missed defects are missed for want of the triggering input).
11. Edge cases go through a parametrised table with hand-written literal expectations and a
    readable id per row. No loop that computes expectations, no conditional in a test body.
    A table holds one case per equivalence partition plus the boundary values the spec gives,
    never one case per value. Factors cross only in the combinations the spec names: no
    stacked parametrise decorators or parametrised fixtures that multiply into a full cross.
    A test function over 16 cases cites a spec item for each combination past the partitions
    and boundaries. Prevents: logic in tests, which needs tests of its own; and the cartesian
    table (measured in one repo: 2048 of 3877 cases walked a path a sibling case already
    walked, from 36 stacked crosses).
12. Every failure item in the spec has a test that asserts the status, the error shape and the
    message content the spec states, and that the failure did not have the success's side
    effect. Prevents: "does not throw" and "returns 4xx" as the whole negative suite.
13. Where the spec states an invariant (round-trip, idempotence, order-independence, a
    reference computation), write it as a property test with the repo's library, a fixed
    seed, bounded generators, and the default example count. A library the repo lacks is a
    `blocked` line, not an install. Prevents: an invariant checked at one point.

## Assertions

14. Assert the specific value: equality on a literal for each field the ticket's spec items
    state, `raises` with a `match`, a status code and a body together. Never `toBeDefined`,
    `toBeTruthy`, `is not None`, "length is not zero", or a status code alone. Equality on a
    whole shape (every key of a body, every column, a table count, positional construction)
    belongs only to the ticket that owns that contract's freeze; elsewhere assert the named
    fields. Prevents: the assertion that passes for every wrong value, and the shape pin that
    breaks when a later ticket legitimately adds a field.
15. Comparing collections: assert order only when the spec states an order; otherwise compare
    sorted copies or sets. Prevents: the leading cause of flaky agent-written tests (63
    percent: reliance on an order nothing guarantees).
16. Floats through an approximate matcher at the spec's stated precision, never exact
    equality. Prevents: 0.1 + 0.2.
17. No snapshot assertions. A snapshot asserts "the same as last time", which a re-blessing
    command makes true of anything. Prevents: the assertion that absorbs every regression.
18. No assertion inside a try block, a callback that might not run, or after a conditional
    return. Async assertions are awaited. Prevents: the assertion that is never reached.

## Determinism and isolation

19. Time is pinned by the stack's tool in every test that reads the clock; randomness is
    seeded; the network is faked. Nothing sleeps, nothing polls a wall clock, nothing retries.
    Prevents: the test that passes on the second run.
20. Each test builds its own state and leaves none behind. No test depends on another's order,
    on a shared mutable fixture, or on data the previous run left. The harness's transaction
    rollback or per-test schema is the isolation, not a cleanup helper. Prevents: state
    pollution, and the suite that passes only in one order.
21. One invocation of the seam per test. A second call is a second test. Prevents: the test
    whose second assertion depends on the first call's side effect.

## Files and names

22. The suite lives in the top-level test directory, grouped by area, filed by behaviour:
    `test_<behaviour>.py`, `<behaviour>.e2e-spec.ts`. Never by ticket key; tickets are
    transient. Prevents: `test_cr_03.py`.
23. A test name is a sentence stating the scenario and the outcome, in the spec's vocabulary:
    `test_export_rejects_amount_above_balance`, `it('rejects an amount above the balance')`.
    No `should`, no `works`, no `test1`. Prevents: a failure whose name says nothing.
24. Fixtures and helpers live in the test directory beside their users, and move to the shared
    setup file only when a second file imports them. No helper reaches into an application
    module to build state; state is built through the seam or the harness. Prevents: a test
    helper that is a second implementation.
25. Match the two nearest sibling test files for layout, client construction, fixture names
    and the runner's conventions. Prevents: a test class the runner never collects (the
    formatting tests in one repo were silently uncollected until a commit converted them).

## Honesty on disk

26. No focus, expected-failure, todo, retry or quarantine marker, ever, and no skip without a
    skip licence: a reason citing the spec item (`Behaviour <n>`, `Failure <n>`) that requires
    it. A case that cannot be written is a matrix row with a status and a reason. The Stop hook enforces this;
    the rule is here so the reason is known. Prevents: green by exclusion.
27. No suppression comment, no `any` cast, no broad `except`, no `# noqa`. A type error in a
    test is a surface fact for the gate. Prevents: the suppressed error that hid the wrong
    import.
28. Never edit, delete or weaken a test that exists to make a new one fit. A repair dispatch
    edits only the test its finding names, re-derives its expectation from the quoted spec
    line, and records the change. Prevents: the assertion adjusted to the observed value.

## Size of inputs

29. Use the smallest input that fails when the code is wrong. Never a whole real document or the
    real corpus, whatever the criterion. A criterion stated about real data (a median, a share, a
    count over the corpus) is a claim only a recorded run measures; the test checks the code that
    produces it on the smallest fixture that fails when the code is wrong. Prevents: a suite that
    spends minutes parsing documents where a three-line input proves the same behaviour. A very
    slow test is a defect, not a cost to accept: make its input or setup smaller before finishing.

## The mutation check, before finishing

For each seam, mentally mutate the implementation the author cannot see and confirm a test in
the matrix would fail: a wrong constant or bound; a wrong branch taken; a missing side effect;
an empty or default return; validation dropped for zero, empty, null, unauthorised or malformed
input. A mutation no row catches is a `partial` row with the mutation named. This check is the
cheap stand-in for mutation tooling until `setup-skills` installs it.
