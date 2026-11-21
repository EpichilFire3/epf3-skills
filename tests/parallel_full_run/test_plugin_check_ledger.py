"""The plugin check's result lives in the run-tests ledger and nowhere in the report.

Expected values come from spec test-time-budget, Behaviour 1 and 5, and ticket TTB-02 criteria 1
and 2. The check's result (available or not) is written to the ticket's run-tests ledger. When the
plugin is not available the full run is serial, with no message in the run-tests report beyond the
ledger's check result.

The seams are the Ledger and Report sections of skills/run-tests/SKILL.md.
"""

import re

XDIST_OR_PLUGIN = r"\bxdist\b|\bplugin\b"
NEGATION_OR_POINTER = r"\bnot\b|\bnever\b|\bno\b|n't|\bonly\b"


def test_run_tests_ledger_records_the_plugin_check_result(run_tests_ledger_units, unit_matches):
    assert unit_matches(run_tests_ledger_units, XDIST_OR_PLUGIN, r"\bavailable\b"), (
        "the run-tests Ledger section has no line for the plugin check's result, available or not"
    )


def test_run_tests_report_carries_no_plugin_message(run_tests_report_units):
    messages = [
        unit
        for unit in run_tests_report_units
        if re.search(XDIST_OR_PLUGIN, unit, re.IGNORECASE)
        and not re.search(NEGATION_OR_POINTER, unit, re.IGNORECASE)
    ]

    assert messages == [], "the run-tests Report section carries a plugin message beyond the ledger"
