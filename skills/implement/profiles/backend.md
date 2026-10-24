# Goal profile: backend

Loaded after `core.md`, before the stack profile, on any ticket whose change runs on a server.
Otherwise skip it. Thirty-three rules. It carries what backend work adds and what no single stack
profile can state once: who is allowed to see a row, where the transaction begins, what a migration
may do during a rollout, what the published contract promises, and what happens when the same
request arrives twice. Each rule carries the mistake it prevents, so a rule whose mistake has
stopped happening can be deleted.

A rule that is true of all code belongs in `core.md`; a rule that is one framework's idiom belongs
in that stack profile; a rule a linter enforces belongs in neither. Where a stack profile is more
specific about shape or idiom, it wins: it says where a log line goes, which exception type is
raised and what a route returns, and a stack profile that says logging is added only when a ticket
asks for it governs when. This file governs what the event contains when there is one, and where
it states a security or correctness rule no framework convention overrides it. Where all three are
silent, the repo's majority pattern decides.

## Authorization and exposure

1. Put the authorization check on the object after it is loaded, in the function that loads it,
   never on the id in the request and never only on the route. Prevents: changing an id in the URL
   and getting another customer's record.
2. Derive the tenant, company or owner scope from the authenticated principal and apply it to
   every read and every write, never from a body field or a query parameter. Prevents: a caller
   passing someone else's companyId and receiving their rows.
3. Assign the permitted fields by name when building a write. Never spread or unpack client input
   into a model, an update statement or an entity constructor, and reject any client-supplied
   value for a field the server owns: id, timestamps, owner, tenant, status, totals, role, and
   anything money. Prevents: a request that sets its own `role`, and a response model
   round-tripped back as an input and trusted.
4. Shape the response type to what this caller may see, rather than serialising the whole row and
   leaving the client to hide fields. Prevents: the internal cost column shipping to the browser.
5. Read every secret from configuration. Never a literal key, token, password, connection string
   or webhook secret in source, in a test fixture, or as a parameter default. Prevents: the
   credential committed as a fallback default, which ships in whatever bundle imports it.
6. Never log a credential, a token, a key, the body of an auth request, or personal data beyond a
   stable pseudonymous id. Prevents: the access token in the error log, which turns a log store
   into a breach.

## Data access and concurrency

7. Open the transaction once at the outermost unit of work and commit once. Never commit per row
   or inside a loop. Prevents: a half-applied write that leaves a parent without its children.
8. Never hold a transaction or a pooled connection open across a network call, an external API
   call, a queue publish or a sleep. Prevents: pool exhaustion, where the API times out while the
   database looks idle.
9. Never run a query inside a loop over rows already fetched. Load the related set in one query,
   an eager or select-in load, or a batch. Prevents: the 50-row list that issues 51 queries and
   dies at 5000 rows.
10. Do the filtering, sorting, aggregation and limiting in the query. Never fetch rows in order to
    count, filter or sum them in application code. Prevents: loading a table to compute a total
    the database would have returned.
11. Replace read-then-write with one conditional statement or a row lock taken in the same
    transaction, wherever two requests can touch the same row. Prevents: the lost update, where
    the second writer silently discards the first.
12. Enforce uniqueness with a database constraint and handle the violation. Never with a select
    that checks before the insert. Prevents: two concurrent requests both passing the check and
    both inserting.

## Schema change

13. Write every migration so the currently deployed code keeps working after it runs, and split
    any destructive change across two releases: expand and backfill now, drop only once the code
    that used the old shape is gone. Prevents: a rollout where the old process is still serving
    and its column no longer exists.
14. Add a column nullable or with a default, and add the not-null constraint in a later migration
    after the backfill. Prevents: a constraint scanning a populated table under an exclusive lock
    and blocking writes.
15. Create indexes concurrently and set a lock timeout, so a migration aborts rather than blocking
    the table. Prevents: a routine release locking the busiest table for minutes.
16. Never edit a migration that has run anywhere other than your own machine. Correct it with a
    new one. Prevents: environments whose schemas diverge with identical migration history.

## The published contract

17. Treat a published contract as additive only. Adding a required input, removing or renaming an
    output field, narrowing a type, changing a status code and tightening validation are all
    breaking, whatever the client currently does with them. Prevents: a small field rename that
    breaks every deployed client.
18. Give every list endpoint a default page size and a hard maximum, and use a keyset or cursor
    for anything that grows or is sorted by a mutable column. Prevents: the endpoint that returns
    the whole table once the table grows, and rows appearing on two pages under concurrent writes.
19. Accept only an allowlisted set of sort and filter fields, mapped to columns by literal lookup.
    Never interpolate a client string into an order-by or a where clause. Prevents: order-by
    injection, which parameter binding cannot protect against.
20. Give every error response the same shape across the service, and add detail as members of that
    object rather than as a second shape. Prevents: four error formats and a frontend that
    special-cases each endpoint.
21. Never put an exception message, a stack trace, a query fragment or an internal identifier in
    an error response. Prevents: leaking the schema and the file layout to the caller.

## Delivery and retries

22. Make every write handler a client may retry idempotent, by a stored idempotency key that
    replays the first response or by a natural unique key. Prevents: the double charge, the double
    order, the double invitation.
23. Treat every consumer, job and inbound webhook as at-least-once and deduplicate on a stable
    event id before performing the side effect. Prevents: a duplicate delivery sending the mail
    twice.
24. Never publish an event or enqueue a job inside a transaction that can still roll back. Write
    the intent in the same transaction and publish after it commits. Prevents: a job that reads a
    row the transaction rolled back.
25. Retry only timeouts, connection failures and 429 or 5xx, with exponential backoff, jitter and
    a bounded attempt count. Never retry a 4xx. Prevents: hammering a service with a request it
    has already rejected, which turns a partial outage into a total one.
26. Verify an inbound webhook's signature with a constant-time comparison and reject a stale
    timestamp before parsing the body or touching the database. Prevents: acting on a forged or
    replayed webhook.

## Background work

27. Keep anything slow, external or retryable out of the request path: mail, file and image
    processing, third-party calls, report generation, fan-out. Prevents: an endpoint that inherits
    a third party's latency and availability.
28. Pass jobs ids and primitives only, never a loaded row or a serialised model, and make every
    job re-runnable: re-read current state, check whether the work is already done, exit cleanly
    if it is. Prevents: a retry after a worker crash doing the side effect twice, and a payload
    that cannot be deserialised after a deploy.

## Operating it

29. Emit one structured event at the end of each unit of work, with the outcome, the duration and
    the ids needed to find the affected rows. Prevents: an incident with no way to tell which
    requests failed, or on what.
30. Propagate a correlation id from the inbound request into jobs, outbound calls, log lines and
    error reports. Prevents: a failed background job that cannot be tied to the request that
    caused it.
31. Set an explicit timeout on every outbound call, including the database, the cache, the queue
    and HTTP. Prevents: one slow dependency consuming every worker and taking down an unrelated
    endpoint.
32. Include everything that varies in a cache key, the tenant and the principal among it.
    Prevents: one tenant being served another tenant's cached response.

## In the plan and the report

33. Name the transaction boundary, the authorization check and the behaviour on a second delivery
    in the plan before the first edit, and in the report afterwards. Prevents: the three things
    measured studies show agents skip most often being skipped invisibly.
