# Semantics to pin

Every row below is a place where two languages, or two runtimes of one language, disagree
silently. A spec that says "same as the original" for any of them has left the decision to
whichever idiom the implementer reaches for first, and the difference surfaces in production.

The documenter fills the table in the spec's `## Semantics` section: one line per row that
applies, the decision in the target's terms, and the fixture ids that prove it. A row that
does not apply says `n/a` and why in three words. No row is left blank, in either mode.

| Row | What to decide | Typical trap |
| --- | --- | --- |
| Integer width and overflow | the range of every integer the interface exposes, and what happens past it: wrap, saturate, error, or grow | Python integers never overflow; Go signed integers wrap by definition; Rust panics in debug builds and wraps in release; signed overflow in C is undefined, so the original's behaviour may be the compiler's |
| Integer division and modulo | rounding direction for negative operands | Python floors, C, Go, Rust and Java truncate: `-7 / 2` is `-4` in one and `-3` in the other |
| Floating point | precision, rounding mode, how floats print and parse, NaN and infinity handling, and whether results must be bit-identical or within a tolerance | shortest-round-trip printing differs by runtime; `0.1 + 0.2` prints differently; `float("nan")` comparisons |
| Strings | the unit a length and an index count (bytes, UTF-16 code units, code points, grapheme clusters), the encoding at every boundary, what happens to invalid input | Go strings are bytes, JavaScript and Java strings are UTF-16, Python strings are code points; fish kept UTF-32 strings in its Rust port and had to fork a regex library and port a printf to do it |
| Text comparison and case | case folding rules, locale, normalisation form | `"I".lower()` under a Turkish locale; NFC against NFD |
| Regular expressions | the dialect: lookaround, backreferences, Unicode classes, what `.` and `\w` match, anchoring, catastrophic backtracking | RE2-family engines (Go, Rust) have no backreferences or lookaround; PCRE and JavaScript differ on Unicode |
| Collections and ordering | the order every returned collection comes in, and whether it is part of the contract | Go randomises map iteration; Python dicts keep insertion order; a JSON object's key order |
| Equality and hashing | value or identity equality, what counts as equal for keys | floats as keys; case-insensitive keys; `NaN != NaN` |
| Absence | null, undefined, None, an empty value, a zero value: which the interface uses and whether they differ | Go's zero values make "unset" and "zero" indistinguishable unless the spec says otherwise |
| Errors | which conditions are errors, how each surfaces (exception, error value, result type, panic, exit code), and which are recoverable | mechanically translating asserts into `unwrap()` was a main source of bugs in fish's port |
| Resource cleanup | what is released when, on success and on every error path | destructors, `defer`, `finally`, context managers and garbage collection run at different times |
| Concurrency | what may be called from several threads or tasks at once, what is atomic, what order concurrent effects appear in | a GIL-protected sequence is a race under real threads; async and threads mix differently in every runtime |
| Time | clock source, timezone handling, leap seconds, resolution, formatting | naive against aware datetimes; millisecond against nanosecond timestamps |
| Locale and environment | which behaviour depends on locale, environment variables, the working directory, the platform's line endings or path separator | the original may read an environment variable its docs never mention |
| Randomness | the source, whether seeded output must reproduce, and across which versions | different generators give different sequences for the same seed |
| Numbers in text | how numbers print and parse at every text boundary: thousands separators, exponent form, leading zeros, trailing zeros | `str(1e16)` differs between Python, JavaScript and Go |
| Limits | recursion depth, maximum sizes, stack use, timeouts | a recursive descent parser that was safe on one runtime's stack overflows on another's |
| Memory and aliasing | whether returned values may be mutated by the caller and whether they share storage with inputs | a slice or view that aliases the input buffer |

## Checking the table

Each decided row names at least one fixture that fails if the decision is broken, and the
documenter writes that fixture by running the original on an input chosen to sit on the edge:
the value one past the integer range, the string with a combining mark, the negative divisor,
the map with enough keys that order shows. Where the target deliberately differs from the
original, the fixture carries the target's expected output and the row says so; that row is
also a Rejected option.

Where the original's own behaviour is undefined (C overflow, unspecified ordering), record what
the original did on the documenter's build, then decide what the target guarantees. Never pin
the target to an accident.

## Verifying the port as a whole

Beyond the fixtures, the cheapest strong check is the original's own test suite and any public
conformance suite. In port mode, port the tests too and run them. In either mode, a conformance
suite a third party publishes (test262 for JavaScript, html5lib-tests for HTML, a format's
reference vectors) is fair game on both sides, because it belongs to neither.
