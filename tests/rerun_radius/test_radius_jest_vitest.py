"""Radius selection for jest and vitest repos: the runner's own related-test selection.

Seam: `python3 skills/run-tests/radius.py --base REV --head REV`, run inside a throwaway git
repository holding a small jest or vitest project (ledger 154, Bundle, Seams). The selector never
runs node, jest or vitest; it prints the command. The related-tests command is the stdout line
naming `jest ... --findRelatedTests` or `vitest related ... --run`; a file is handed to the runner
when that line names its repo path. "All" is the line `Selection  all  <reason>` (bundle, the
script's help).

Spec rerun-radius, Behaviour 13 (for jest and vitest repos the selector is the runner's own
related-test selection, `jest --findRelatedTests <files>`, `vitest related <files> --run`; a change
to the runner's configuration, the TypeScript configuration, the package manifest, the lockfile or a
setup file selects all), Behaviour 8's last line (behaviour 13 wins over the data file rule for the
files it names, so a test file here names every configuration file), Behaviour 15 (the radius block:
base and head, each changed file with its rule and count) and Behaviour 1 (the same diff gives the
same output). Ticket RR-04 criteria 1 and 2. The help: the Changed line counts the files handed to
the runner, not tests.
"""

import re

import pytest

RUNNERS = ["jest", "vitest"]

RELATED = {
    "jest": r"\bjest\b.*(?<![\w-])--findRelatedTests(?![\w-])",
    "vitest": r"\bvitest\s+related\b.*(?<![\w-])--run(?![\w-])",
}

PRICE = "src/price.ts"

CANDIDATES = [
    "src/price.ts",
    "src/cart.ts",
    "test/price.test.ts",
    "test/cart.test.ts",
    "test/config-names.test.ts",
]

PRICE_BASE = """
export function price(): number {
  return 10;
}
"""

PRICE_HEAD = """
export function price(): number {
  return 11;
}
"""

CART = """
import { price } from "./price";

export function total(count: number): number {
  return price() * count;
}
"""

JEST_PACKAGE = """
{
  "name": "shop",
  "version": "0.1.0",
  "private": true,
  "scripts": { "test": "jest" },
  "devDependencies": { "jest": "^29.7.0", "ts-jest": "^29.1.0", "typescript": "^5.4.0" }
}
"""

JEST_PACKAGE_HEAD = """
{
  "name": "shop",
  "version": "0.2.0",
  "private": true,
  "scripts": { "test": "jest" },
  "devDependencies": { "jest": "^29.7.0", "ts-jest": "^29.1.0", "typescript": "^5.4.0" }
}
"""

JEST_CONFIG = """
module.exports = {
  preset: "ts-jest",
  setupFiles: ["<rootDir>/test/jest.setup.ts"],
};
"""

JEST_CONFIG_HEAD = """
module.exports = {
  preset: "ts-jest",
  setupFiles: ["<rootDir>/test/jest.setup.ts"],
  testTimeout: 10000,
};
"""

VITEST_PACKAGE = """
{
  "name": "shop",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": { "test": "vitest" },
  "devDependencies": { "vitest": "^2.1.0", "typescript": "^5.4.0" }
}
"""

VITEST_PACKAGE_HEAD = """
{
  "name": "shop",
  "version": "0.2.0",
  "private": true,
  "type": "module",
  "scripts": { "test": "vitest" },
  "devDependencies": { "vitest": "^2.1.0", "typescript": "^5.4.0" }
}
"""

VITEST_CONFIG = """
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    setupFiles: ["./test/vitest.setup.ts"],
  },
});
"""

VITEST_CONFIG_HEAD = """
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    setupFiles: ["./test/vitest.setup.ts"],
    testTimeout: 10000,
  },
});
"""

TSCONFIG = """
{
  "compilerOptions": { "strict": true }
}
"""

TSCONFIG_HEAD = """
{
  "compilerOptions": { "strict": true, "noEmit": true }
}
"""

LOCKFILE = """
{
  "name": "shop",
  "version": "0.1.0",
  "lockfileVersion": 3,
  "requires": true,
  "packages": {}
}
"""

LOCKFILE_HEAD = """
{
  "name": "shop",
  "version": "0.2.0",
  "lockfileVersion": 3,
  "requires": true,
  "packages": {}
}
"""

SETUP = """
process.env.TZ = "UTC";
"""

SETUP_HEAD = """
process.env.TZ = "UTC";
process.env.LANG = "C";
"""

JEST_TESTS = {
    "test/price.test.ts": """
        import { price } from "../src/price";

        test("price is positive", () => {
          expect(price()).toBeGreaterThan(0);
        });
        """,
    "test/cart.test.ts": """
        import { total } from "../src/cart";

        test("two items cost twice one", () => {
          expect(total(2)).toBe(20);
        });
        """,
    "test/config-names.test.ts": """
        const CONFIG_NAMES = ["jest.config.js", "tsconfig.json", "package.json", "package-lock.json", "test/jest.setup.ts"];

        test("names five configuration files", () => {
          expect(CONFIG_NAMES).toHaveLength(5);
        });
        """,
}

VITEST_TESTS = {
    "test/price.test.ts": """
        import { expect, test } from "vitest";
        import { price } from "../src/price";

        test("price is positive", () => {
          expect(price()).toBeGreaterThan(0);
        });
        """,
    "test/cart.test.ts": """
        import { expect, test } from "vitest";
        import { total } from "../src/cart";

        test("two items cost twice one", () => {
          expect(total(2)).toBe(20);
        });
        """,
    "test/config-names.test.ts": """
        import { expect, test } from "vitest";

        const CONFIG_NAMES = ["vitest.config.ts", "tsconfig.json", "package.json", "package-lock.json", "test/vitest.setup.ts"];

        test("names five configuration files", () => {
          expect(CONFIG_NAMES).toHaveLength(5);
        });
        """,
}

CART_TEST_HEAD = {
    "jest": """
        import { total } from "../src/cart";

        test("three items cost three times one", () => {
          expect(total(3)).toBe(30);
        });
        """,
    "vitest": """
        import { expect, test } from "vitest";
        import { total } from "../src/cart";

        test("three items cost three times one", () => {
          expect(total(3)).toBe(30);
        });
        """,
}

PROJECTS = {
    "jest": {
        "package.json": JEST_PACKAGE,
        "jest.config.js": JEST_CONFIG,
        "tsconfig.json": TSCONFIG,
        "package-lock.json": LOCKFILE,
        "test/jest.setup.ts": SETUP,
        "src/price.ts": PRICE_BASE,
        "src/cart.ts": CART,
        **JEST_TESTS,
    },
    "vitest": {
        "package.json": VITEST_PACKAGE,
        "vitest.config.ts": VITEST_CONFIG,
        "tsconfig.json": TSCONFIG,
        "package-lock.json": LOCKFILE,
        "test/vitest.setup.ts": SETUP,
        "src/price.ts": PRICE_BASE,
        "src/cart.ts": CART,
        **VITEST_TESTS,
    },
}

ALL_CHANGES = [
    pytest.param("jest", {"jest.config.js": JEST_CONFIG_HEAD}, id="jest-runner-configuration"),
    pytest.param("jest", {"tsconfig.json": TSCONFIG_HEAD}, id="jest-typescript-configuration"),
    pytest.param("jest", {"package.json": JEST_PACKAGE_HEAD}, id="jest-package-manifest"),
    pytest.param("jest", {"package-lock.json": LOCKFILE_HEAD}, id="jest-lockfile"),
    pytest.param("jest", {"test/jest.setup.ts": SETUP_HEAD}, id="jest-setup-file"),
    pytest.param("vitest", {"vitest.config.ts": VITEST_CONFIG_HEAD}, id="vitest-runner-configuration"),
    pytest.param("vitest", {"tsconfig.json": TSCONFIG_HEAD}, id="vitest-typescript-configuration"),
    pytest.param("vitest", {"package.json": VITEST_PACKAGE_HEAD}, id="vitest-package-manifest"),
    pytest.param("vitest", {"package-lock.json": LOCKFILE_HEAD}, id="vitest-lockfile"),
    pytest.param("vitest", {"test/vitest.setup.ts": SETUP_HEAD}, id="vitest-setup-file"),
]

_NUMBER = re.compile(r"(?<![\w.])\d+(?![\w.])")


def _path_token(path):
    """A repo path as a whole token, with or without a leading `./`."""
    return r"(?<![\w./:-])(?:\./)?" + re.escape(path) + r"(?![\w./-])"


def related_command(stdout, runner):
    """The stdout line or lines carrying the runner's related-tests command."""
    return "\n".join(line for line in stdout.splitlines() if re.search(RELATED[runner], line))


def files_on(command, candidates):
    """The candidates, in their given order, that `command` names."""
    return [path for path in candidates if re.search(_path_token(path), command)]


def rule_text(stdout, path):
    """The first non-command stdout line naming `path`, with the path and bare numbers cut out,
    whitespace collapsed; empty when there is none."""
    for line in stdout.splitlines():
        if any(re.search(pattern, line) for pattern in RELATED.values()):
            continue
        if re.search(_path_token(path), line):
            rest = _NUMBER.sub(" ", re.sub(_path_token(path), " ", line))
            return " ".join(rest.split())
    return ""


@pytest.mark.parametrize("runner", RUNNERS)
def test_one_changed_source_file_goes_to_the_related_tests_command(base_and_head, run_radius, runner):
    base, head = base_and_head(PROJECTS[runner], {PRICE: PRICE_HEAD})

    done = run_radius(base, head)

    assert files_on(related_command(done.stdout, runner), CANDIDATES) == [PRICE], done.stdout


@pytest.mark.parametrize("runner", RUNNERS)
def test_changed_source_and_test_file_both_go_to_the_related_tests_command(base_and_head, run_radius, runner):
    base, head = base_and_head(
        PROJECTS[runner],
        {PRICE: PRICE_HEAD, "test/cart.test.ts": CART_TEST_HEAD[runner]},
    )

    done = run_radius(base, head)

    assert files_on(related_command(done.stdout, runner), CANDIDATES) == [PRICE, "test/cart.test.ts"], done.stdout


@pytest.mark.parametrize("runner", RUNNERS)
def test_changed_source_file_line_counts_the_one_file_handed_to_the_runner(
    base_and_head, run_radius, first_line_naming, runner
):
    base, head = base_and_head(PROJECTS[runner], {PRICE: PRICE_HEAD})

    done = run_radius(base, head)

    line = first_line_naming(done.stdout, PRICE)
    assert re.search(r"(?<![\w.])1(?![\w.])", line.replace(PRICE, " ")), (
        f"the line for {PRICE} does not count 1 file handed to the runner: {line!r}\n{done.stdout}"
    )


def test_changed_source_file_and_typescript_configuration_are_named_by_different_rules(base_and_head, run_radius):
    base, head = base_and_head(PROJECTS["jest"], {PRICE: PRICE_HEAD, "tsconfig.json": TSCONFIG_HEAD})

    done = run_radius(base, head)

    source_rule = rule_text(done.stdout, PRICE)
    config_rule = rule_text(done.stdout, "tsconfig.json")
    assert (source_rule != "", config_rule != "", source_rule != config_rule) == (True, True, True), (
        f"the source rule {source_rule!r} and the configuration rule {config_rule!r} are not two named "
        f"rules:\n{done.stdout}"
    )


@pytest.mark.parametrize(("runner", "head_files"), ALL_CHANGES)
def test_runner_setup_and_package_files_select_all(base_and_head, run_radius, selection_line, runner, head_files):
    base, head = base_and_head(PROJECTS[runner], head_files)

    done = run_radius(base, head)

    assert re.fullmatch(r"Selection all \S.*", selection_line(done.stdout)), done.stdout


def test_jest_block_shows_the_base_and_the_head(base_and_head, run_radius):
    base, head = base_and_head(PROJECTS["jest"], {PRICE: PRICE_HEAD})

    done = run_radius(base, head)

    assert (base[:7] in done.stdout, head[:7] in done.stdout) == (True, True), done.stdout


def test_same_jest_diff_run_twice_prints_identical_output(base_and_head, run_radius):
    base, head = base_and_head(
        PROJECTS["jest"],
        {PRICE: PRICE_HEAD, "test/cart.test.ts": CART_TEST_HEAD["jest"]},
    )
    first = run_radius(base, head)

    second = run_radius(base, head)

    assert (first.raw != b"", second.raw == first.raw) == (True, True), (
        f"first run:\n{first.stdout}\nsecond run:\n{second.stdout}"
    )
