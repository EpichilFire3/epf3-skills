"""`patch.py --check` reports each installed version's state and changes nothing.

Seam: `python3 tools/weekly-warning/patch.py --check` (ledger, Bundle, Seams).

Ticket #121, acceptance criterion 2: given a patched binary, when `patch.py --check` runs, then it
reports `patched`; given stock, `stale`; given a binary without the gate, `unsupported`. Demo:
`patch.py --check` lists each installed version and its state. patch.py module docstring:
`--check` reports each version's state and changes nothing.

The output layout is not specified (ledger, Rulings), so a version's state is read as the set of
the three state words on the one output line that names the version.
"""

import re

STATE_WORD = re.compile(r"\b(patched|stale|unsupported)\b")


def states_by_version(stdout, versions):
    """version -> the state words on each output line naming it, one set per line."""
    return {
        version: [set(STATE_WORD.findall(line)) for line in stdout.splitlines() if version in line]
        for version in versions
    }


def test_check_reports_a_patched_binary_as_patched(add_version, run_patch):
    add_version("2.1.322")
    run_patch()

    result = run_patch("--check")

    assert states_by_version(result.stdout, ["2.1.322"]) == {"2.1.322": [{"patched"}]}


def test_check_reports_a_stock_binary_as_stale(add_version, run_patch):
    add_version("2.1.322")

    result = run_patch("--check")

    assert states_by_version(result.stdout, ["2.1.322"]) == {"2.1.322": [{"stale"}]}


def test_check_reports_a_binary_without_the_gate_as_unsupported(add_version, no_gate, run_patch):
    add_version("2.1.320", gate=no_gate)

    result = run_patch("--check")

    assert states_by_version(result.stdout, ["2.1.320"]) == {"2.1.320": [{"unsupported"}]}


def test_check_lists_every_installed_version_with_its_state(add_version, no_gate, run_patch):
    add_version("2.1.322")
    run_patch()
    add_version("2.1.321")
    add_version("2.1.320", gate=no_gate)

    result = run_patch("--check")

    assert states_by_version(result.stdout, ["2.1.320", "2.1.321", "2.1.322"]) == {
        "2.1.320": [{"unsupported"}],
        "2.1.321": [{"stale"}],
        "2.1.322": [{"patched"}],
    }


def test_check_leaves_a_stock_binary_unchanged(add_version, run_patch):
    binary = add_version("2.1.322")
    stock = binary.read_bytes()

    run_patch("--check")

    assert binary.read_bytes() == stock
