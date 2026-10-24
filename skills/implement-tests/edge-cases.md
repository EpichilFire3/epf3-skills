# Black-box edge cases

The checklist the evidence matrix is built from. For every input the seam takes and every
state the criterion depends on, walk the applicable rows. A row that applies and has no test is
`missing`; a row the spec gives no behaviour for is `ambiguous`, with the question written out.
Rows are chosen by the shape of the input, not by what the code might do with it.

The measured fact behind this file: three quarters of the defects agent-written tests miss are
missed because no test supplied the input that triggers them, not because the assertions were
wrong.

## Partitions and boundaries

- One representative per valid class and per invalid class the spec names.
- For every bound the spec gives: the bound, one below, one above. A bound given as "up to
  N" gets N and N+1; "at least N" gets N-1 and N; "between A and B" gets all six.
- Off-by-one on every count: zero items, one item, the limit, the limit plus one.

## Numbers

- 0, -0, -1, 1, the largest and smallest the type allows, and 2^53 where JavaScript is on
  either side of the boundary.
- NaN and infinity where a float can arrive; 0.1 + 0.2 where equality is asserted.
- A decimal where an integer is expected; a negative where only positive makes sense; a
  numeric string where a number is expected.
- Sums that overflow the field, and rounding at the spec's stated precision.

## Strings

- Empty, one space, whitespace only, leading and trailing whitespace.
- At the length limit, one over, and very long (thousands of characters).
- Accented, CJK, right-to-left, combining characters, emoji with joiners, zero-width
  characters, the two normal forms of the same accented character.
- Newline, carriage return, tab, null byte, quotes, backslashes.
- Payloads that would matter if interpolated: SQL fragments, HTML tags, format specifiers.
  The test asserts they are stored and returned as data, not that they are "sanitised".
- The literal strings `null`, `undefined`, `None`, `true`, `0`.

## Absence and nullness

- Key missing, key present with null, key present with an empty value. Three cases, not one.
- Zero, false and the empty string where the spec means "present": they are values, not
  absence.
- An optional field omitted on create and then omitted on update: unchanged or cleared, the
  spec decides.

## Collections

- Empty, one element, duplicates, the maximum the spec allows, one over.
- Already sorted, reverse sorted, all equal. Ties in a sort the spec says is stable.
- Order of the result: asserted only when the spec states an order; otherwise compare as sets
  or sort both sides first.
- Nested empties: an object whose list is empty, a list whose objects are empty.

## Types at the boundary

- Wrong runtime type for each field: string for number, number for boolean, array for object,
  object for array.
- Extra unknown fields: rejected, ignored, or stored, per the spec.
- Missing required fields, one at a time.
- Enum values in the wrong case, and one that does not exist.
- The expected outcome is a validation error with a body (422 or the GraphQL error shape),
  never a 500, and never silent coercion unless the spec says so.

## Time

- Leap day, the thirtieth of February, the thirty-first of a thirty-day month.
- Midnight, the daylight-saving gap and the repeated hour, a timezone the server is not in.
- Epoch zero, the year 2038, far past and far future.
- Naive against aware datetimes; a date given as a string in the wrong format.
- Month arithmetic from the thirty-first; a clock that moved backwards; a timeout that
  elapses.
- Time is pinned in every test that reads it; nothing sleeps.

## Errors and failures

- Every failure the spec's `### Failure and edge behaviour` section names, one row each,
  asserting the status, the error shape and the message content the spec states.
- An upstream that times out, returns 5xx, returns malformed data, refuses the connection.
- A failure mid-batch: what was committed, what was rolled back, what the response says.
- The error type and location, not just the message string.

## Authorisation

- Unauthenticated; authenticated but forbidden; expired and malformed credentials.
- Another tenant's or another user's resource: the spec says 403 or 404, and the test asserts
  that one.
- Each role at the boundary the spec draws.

## Idempotency, retries, concurrency

- The same create sent twice: one effect, and the same response both times, when the spec
  says so; a conflict when it says that.
- The same update or delete twice: the same end state.
- N identical writes in parallel: exactly one effect where a uniqueness rule exists.
- Read-modify-write races where the spec states a consistency guarantee.

## State and lifecycle

- Create, read, update, delete each entity the ticket names; read after delete; update a
  missing one; delete twice.
- Pagination: first page, last page, empty page, limit zero, offset past the end, negative
  or oversized limit.
- Invalid state transitions the spec forbids.

## Size and limits

- A payload at the size limit and over it.
- The rate limit the spec states, at and over.
- A request with the maximum number of items, and one more.

## Files and paths, where the seam takes one

- Missing, already exists, read-only, empty, corrupted, a name over 255 characters,
  traversal with `..`, a name with unicode and spaces.

## What is not on this list

Cases the spec rules out of scope, cases the seam cannot receive (a typed language's compiler
already rejects them), and cases that only a private helper could distinguish. A matrix full
of rows the seam cannot reach is padding; the author writes the applicable ones and says in
the report which sections did not apply.
