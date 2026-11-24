"""Experiment and research remove their working data at the step where it becomes garbage.

Expected values come from spec epf3-root, Behaviour 27 ("experiment removes its experiment subrepo
in the same step that writes the experiment record."), Behaviour 28 ("research keeps any generated
data under its scratch folder, which is deleted before the run ends. Only the dossier and index
stay."), and the policy listing them (ticket #178 criterion 1).

Seams, read as text: skills/experiment/SKILL.md `## Record`; skills/research/SKILL.md, whole.
"""

REMOVE = r"\bremov\w*|\bdelet\w*|\brm\b"


def test_experiment_record_step_removes_the_subrepo(experiment_record_units, unit_matches):
    assert unit_matches(experiment_record_units, r"\bsubrepos?\b", REMOVE), (
        "experiment's Record section does not remove the experiment subrepo"
    )


def test_research_deletes_its_scratch_before_the_run_ends(research_units, unit_matches):
    assert unit_matches(research_units, r"\bscratch\b", REMOVE), "research does not delete its scratch folder"


def test_research_keeps_only_the_dossier_and_index(research_units, unit_matches):
    assert unit_matches(
        research_units, r"\bdossier\b", r"\bindex\b", r"\bstays?\b|\bkeeps?\b|\bkept\b|\bremains?\b"
    ), "research does not say the dossier and index are what stays"
