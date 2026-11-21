"""The pytest-xdist check before the full run, and the full run it chooses.

Expected values come from spec test-time-budget, Behaviour 1, 2 and 5, the technical constraint that
the skills change no product repo's dependencies, and ticket TTB-02 criteria 1, 2 and 6. Before the
full run, run-tests checks whether pytest-xdist is available, using the same interpreter and runner
prefix that the full run's command uses, once per run-tests run. Available: the full run declares N
slots and runs with `-n`. Not available: the full run is serial, as today. Nothing adds pytest-xdist
to the repo.

The seams are skills/implement-tests/profiles/python-pytest.md (the whole profile) and the Process
section of skills/run-tests/SKILL.md. The condition and the prefix may be stated in either, so the
units of both are searched together; the check's place and its once-only rule are run-tests'.
"""

import re

XDIST_OR_PLUGIN = r"\bxdist\b|\bplugin\b"
NOT_AVAILABLE = (
    r"\bnot available\b|\bunavailable\b|\bmissing\b|\babsent\b|\black\w*\b|\bwithout\b"
    r"|\bno (pytest-)?xdist\b|\bnot installed\b"
)
PARALLEL = r"--slots|\bN slots\b|(?<![\w-])-n\b|\bparallel\w*|EPF3_SLOTS"
SERIAL = r"\bserial\w*|\bas (it is )?today\b"
ONCE = (
    r"\bonce (per|a|each|in|for) (the |this |a |one |each )?(run-tests )?(run|ticket)\b"
    r"|\b(only|just|exactly) once\b|\bfirst full run\b"
)
CHECK_SUBJECT = r"\bxdist\b|\bplugin\b|\bthe check\b"
ADD_XDIST = r"\b(add|install|pip install|uv add|uv pip install)\s+`?(pytest-)?xdist\b"
NEGATION = r"\bnot\b|\bnever\b|\bno\b|n't"


def test_plugin_check_runs_through_the_full_commands_runner_prefix(python_full_run_units, unit_matches):
    assert unit_matches(python_full_run_units, XDIST_OR_PLUGIN, r"\b(prefix|interpreter)\b", r"\bfull\b"), (
        "neither the pytest profile nor run-tests Process runs the xdist check through the full "
        "command's interpreter and runner prefix"
    )


def test_full_run_goes_parallel_only_when_xdist_is_available(python_full_run_units, unit_matches):
    assert unit_matches(python_full_run_units, XDIST_OR_PLUGIN, r"\bavailable\b", PARALLEL), (
        "neither the pytest profile nor run-tests Process makes the parallel full run depend on "
        "xdist being available"
    )


def test_full_run_is_serial_when_xdist_is_not_available(python_full_run_units, unit_matches):
    assert unit_matches(python_full_run_units, XDIST_OR_PLUGIN, NOT_AVAILABLE, SERIAL), (
        "neither the pytest profile nor run-tests Process keeps the full run serial when xdist is "
        "not available"
    )


def test_run_tests_process_checks_the_plugin_before_the_full_run(run_tests_process_text, sentence_matches):
    assert sentence_matches(run_tests_process_text, XDIST_OR_PLUGIN, r"\bcheck", r"\bfull\b"), (
        "run-tests Process does not check the parallel plugin for the full run"
    )


def test_plugin_check_runs_once_per_run_tests_run(run_tests_process_text, sentence_matches):
    assert sentence_matches(run_tests_process_text, CHECK_SUBJECT, ONCE), (
        "run-tests Process does not run the plugin check once per run-tests run"
    )


def test_skills_never_tell_the_repo_to_add_pytest_xdist(python_full_run_units):
    adding = [
        unit
        for unit in python_full_run_units
        if re.search(ADD_XDIST, unit, re.IGNORECASE) and not re.search(NEGATION, unit, re.IGNORECASE)
    ]

    assert adding == [], "the pytest profile or run-tests Process adds pytest-xdist to the repo"
