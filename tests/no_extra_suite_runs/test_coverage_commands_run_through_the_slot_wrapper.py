"""Every skill line that names a coverage command runs it through epf3-slot, like any suite.

Expected value comes from ticket #184, criterion 6 ("Given every skill file that names a coverage
command, then the command runs through `epf3-slot`"): the list of offending lines is empty.

Seam: the Markdown and Python files under skills/ and docs/, scanned as text (conftest
coverage_commands_outside_the_slot_wrapper, which says what counts as a coverage command).
"""


def test_every_coverage_command_in_the_skills_and_docs_runs_through_epf3_slot(
    coverage_commands_outside_the_slot_wrapper,
):
    assert coverage_commands_outside_the_slot_wrapper == []
