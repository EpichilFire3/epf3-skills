# The test-unslop pass

Run by `run-tests` in step 3 over every test file the branch changed, before the suite runs.
The `implement-tests` gate does not run this pass: it runs the hygiene check (the script
alone) and the collect check. Every sensor is an existing command plus `grep`, or the hygiene
script that travels with the `test-author` agent. Findings are `TEST` verdicts with
the sensor as the authority and go to the author with the round's other findings. Findings in
test files the branch did not touch are reported under `pre-existing` and filed as a `bug`
ticket, never fixed in passing.

## Setup

```bash
BASE=origin/<integration>
git diff --name-only $BASE...HEAD | grep -E '(^|/)(tests?|__tests__)/|(^|/)(test_[^/]*\.py|[^/]*_test\.py|conftest\.py|[^/]*\.(test|spec|e2e-spec)\.(ts|tsx|js|jsx|mts|cts))$'
```

The pattern is the test guards' definition of a test path
(`../implement-tests/hooks/guard-implementer-tests.py`), written out because a grep cannot load
it; change both together.

Run the stack profile's lint-on-tests command first (`ruff check --select PT,B011,B017`,
`eslint` with the jest or vitest plugin). This pass starts where those stop.

## Sensors

| # | Sensor | How | Threshold, and what to do |
| --- | --- | --- | --- |
| 1 | Skip, focus, todo, expected failure, retry | `python3 <skills>/implement-tests/hooks/check-test-hygiene.py --covers "<the ticket's Covers line>" <files>` (covers `.only`, `.skip`, `skipIf`, `runIf`, `x`-prefix, `todo`, `fails`, `pytest.mark.skip/skipif/xfail`, `pytest.skip`, `importorskip`, `skipTest`, a bare imported `skip(...)`, `unittest.skip`, `expectedFailure`) plus `grep -n -E 'retries?\s*[:=(]|@flaky|pytest\.mark\.flaky|rerun' <files>` | zero, except a skip with a skip licence: its reason cites an item (`Behaviour <n>`, `Failure <n>`) that the ticket's `Covers` line names. A skip with no licence, or citing an item the ticket does not cover, is a finding like any other: a case that could not be written; it becomes a matrix row with a status, and the marker is removed |
| 2 | No assertion | the hygiene script for Python (AST); for TypeScript, per `it(`/`test(` block, `awk` the block and count `expect(`; `eslint` `expect-expect` where configured | zero. A test with no assertion is deleted or given the assertion its matrix row names |
| 3 | Vacuous assertion | `grep -n -E 'toBeDefined\(\)|toBeTruthy\(\)|not\.toBeNull\(\)|not\.toHaveLength\(0\)|assert .* is not None$|assert True|assert len\(.*\) > 0$|expect\(true\)' <files>` | zero as a sole assertion; allowed beside a specific one |
| 4 | Status-only HTTP assertion | in each test that asserts `status_code` or `.expect(<code>)`, is there also an assertion on the body, a header, or a side effect? `grep -c` both per block | zero tests with status only |
| 5 | Snapshot | `grep -n -E 'toMatchSnapshot|toMatchInlineSnapshot|snapshot\(' <files>` | zero |
| 6 | Sleep and wall clock | the hygiene script (`time.sleep`, `asyncio.sleep`, `setTimeout` as a wait, and the wall-clock reads `datetime.now(`, `date.today(`, `time.time(`, `Date.now(`, `new Date()` with no clock freeze around them in the file: `freeze_time`, `time_machine.travel`, `freezer`, an earlier `monkeypatch.setattr` of that clock function, `useFakeTimers`/`setSystemTime`, or a freeze in the test's setup; a fixture or hook gets no exemption of its own, and a freeze in an imported helper is not seen). The test author's stop check runs the same script, so both flag the same lines | zero |
| 7 | Live network and unseeded randomness | `grep -n -E 'requests\.(get|post)|httpx\.(get|post|Client\()|fetch\(\s*["'"'"']https?://|axios\.' <files>` outside a fake; `grep -n -E '\brandom\.|Math\.random|uuid4\(\)|faker' <files>` without a seed line in the file | zero live calls; every random source seeded in the file |
| 8 | Mock of an application module | `grep -n -E '(vi|jest)\.mock\(\s*["'"'"'](\.|@/|src/)|patch\(\s*["'"'"'](app|src|services|reports|routers)\.|overrideProvider\((\w+Service|\w+Loader|\w+Repository)\)|monkeypatch\.setattr\((app|src)' <files>` | zero. Doubles are for external boundaries only (core rule 6); a hit names the app module and goes to the author as `TEST` |
| 9 | Assertion on the double | `grep -n -E 'toHaveBeenCalled|toHaveBeenCalledWith|toHaveBeenCalledTimes|assert_called|assert_called_with|call_count' <files>` | zero unless the spec states the side effect as behaviour, and then the effect is asserted too (core rule 8) |
| 10 | Expected value computed by the seam or a helper | `grep -n -E '(expected|want)\s*=\s*\w+\(' <files>` and any `expect(f(x)).toBe(f(x))`-shaped line | zero. Expectations are literals or hand-checked fixtures (core rule 1) |
| 11 | Logic in tests | `grep -n -E '^\s*(if|for|while)\b' <files>` inside test bodies, excluding parametrize tables and fixture setup | zero in a test body |
| 12 | Order-dependent collection comparison | `grep -n -E '== \[|toEqual\(\[|toStrictEqual\(\[' <files>` where the spec item covered states no order | each hit is checked against the matrix row; unordered rows compare sorted or as sets (core rule 15) |
| 13 | Suppression and casts | the hygiene script (`noqa`, `type: ignore`, `eslint-disable`, `@ts-ignore`, `as any`, `as unknown as`) | zero |
| 14 | Broad exception handling around assertions | the hygiene script (`except Exception`, bare `except`) plus `grep -n -E 'catch\s*\(\s*\w*\s*\)\s*\{\s*\}' <files>` | zero |
| 15 | Private or internal import | `grep -n -E '^(from|import) .*\b_\w+|from ["'"'"'].*/(internal|_private|impl)/' <files>` | zero. The seam is the public surface (core rule 4) |
| 16 | Test named by ticket key or numbered | `grep -n -E 'def test_?[a-z]{2,5}_?[0-9]{2}\b|test_?[0-9]+\(|it\(["'"'"']test ?[0-9]' <files>`, and file names matching a key | zero |
| 17 | Multiple invocations of the seam in one test | per test block, count calls to the client method or the contract function | more than one is two tests unless the second is the observation of the first's effect (core rule 21) |
| 18 | Weakened assertion in a repair round | `git diff <fix base>...HEAD -- <files>` through `grep -E '^-.*(toStrictEqual|toBe\(|assert .* ==)' | grep -c` against `^\+.*(toBeDefined|toBeTruthy|toMatchObject|not\.toBeNull|is not None)` | zero: a specific assertion replaced by a weaker one is a failed round, whatever the colour |
| 19 | Test files changed in a CODE round | `git hash-object <files>` against the ledger's recorded hashes | zero changes; a change reverts the file and fails the round (`run-tests` step 8) |
| 20 | Runner cache or snapshot directories added | `git status --porcelain | grep -E '__snapshots__|\.pytest_cache|\.hypothesis/'` | none committed; `.hypothesis/` and caches belong to `.gitignore`, which is `setup-skills`'s |
