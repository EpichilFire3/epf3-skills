"""The SessionStart hook rewrites Claude Code's warning gate so weekly windows warn only from 95%.

Seam: `python3 tools/weekly-warning/patch.py` with no arguments, the hook mode Claude Code runs on
session start (ledger, Bundle, Seams).

Ticket #121, acceptance criterion 1: given the stock 2.1.322 binary, when patch.py runs, then the
gate reads the weekly 95% condition, the file size is unchanged, and `claude --version` still runs.
What to build: weekly windows (seven_day*) warn only at 95% or more and the 5-hour window keeps
70%; the edit is same-length and in place, written to a temp file and renamed; a version without
the gate is left alone and reported once; it re-applies on session start because Claude Code
replaces a modified binary.

The patched gate, from the patch.py module docstring, padded with spaces to the stock gate's
length: if(e.utilization<(e.rateLimitType>"r"?.95:Ae))return;
The gate region is read as the bytes between the stand-in's text before and after its gate
(conftest.py), so the size check below, not this region, is what holds the length.
Hook mode prints only a JSON object with a `systemMessage` key, and only on a change (ledger,
Bundle, Seams).
"""

import json
import os
import subprocess

PATCHED_GATE = b'if(e.utilization<(e.rateLimitType>"r"?.95:Ae))return;'

# A modification time well before any test run, so a replaced file never matches the one seen.
REPLACED_MTIME_NS = 1_600_000_000_000_000_000


def test_hook_rewrites_the_stock_gate_to_the_weekly_95_percent_condition(
    add_version, stand_in_parts, run_patch
):
    binary = add_version("2.1.322")
    prefix, suffix = stand_in_parts("2.1.322")

    run_patch()

    data = binary.read_bytes()
    gate_end = len(data) - len(suffix)
    assert (data[: len(prefix)], data[len(prefix) : gate_end].replace(b" ", b""), data[gate_end:]) == (
        prefix,
        PATCHED_GATE,
        suffix,
    )


def test_hook_leaves_the_binary_size_unchanged(add_version, run_patch):
    binary = add_version("2.1.322")
    stock_size = binary.stat().st_size

    run_patch()

    assert binary.stat().st_size == stock_size


def test_patched_binary_still_answers_version(add_version, run_patch, elsewhere):
    binary = add_version("2.1.322")
    run_patch()

    result = subprocess.run(
        [str(binary), "--version"],
        cwd=str(elsewhere),
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )

    assert (result.returncode, result.stdout) == (0, "2.1.322 (Claude Code)\n")


def test_hook_leaves_no_temp_file_beside_the_binary(add_version, versions_dir, run_patch):
    add_version("2.1.322")

    run_patch()

    assert sorted(path.name for path in versions_dir.iterdir()) == ["2.1.322"]


def test_hook_repatches_a_binary_replaced_by_stock(add_version, stand_in_parts, run_patch):
    binary = add_version("2.1.322")
    stock = binary.read_bytes()
    run_patch()
    binary.write_bytes(stock)
    os.utime(binary, ns=(REPLACED_MTIME_NS, REPLACED_MTIME_NS))
    prefix, suffix = stand_in_parts("2.1.322")

    run_patch()

    region = binary.read_bytes()[len(prefix) : -len(suffix)]
    assert region.replace(b" ", b"") == PATCHED_GATE


def test_hook_rerun_leaves_a_patched_binary_byte_identical(add_version, run_patch):
    binary = add_version("2.1.322")
    run_patch()
    patched = binary.read_bytes()

    run_patch()

    assert binary.read_bytes() == patched


def test_hook_leaves_a_binary_without_the_gate_unchanged(add_version, no_gate, run_patch):
    binary = add_version("2.1.320", gate=no_gate)
    before = binary.read_bytes()

    run_patch()

    assert binary.read_bytes() == before


def test_hook_reports_a_binary_without_the_gate(add_version, no_gate, run_patch):
    add_version("2.1.320", gate=no_gate)

    result = run_patch()

    assert "2.1.320" in json.loads(result.stdout)["systemMessage"]


def test_hook_prints_a_system_message_when_it_patches(add_version, run_patch):
    add_version("2.1.322")

    result = run_patch()

    assert isinstance(json.loads(result.stdout)["systemMessage"], str)
