"""Diagnosis and devops ledger names line up with their readers.

Expected values come from spec epf3-root, Behaviour 11 ("A diagnosis ledger named by date and slug
is renamed to the ticket number when a ticket is filed for it, so ship's read of the diagnosis
ledger by ticket number finds it. This reverses diagnose's current rule that the ledger keeps its
first name."), Behaviour 12 ("devops ledgers are named `<yyyy-mm-dd>-<slug>` in the devops working
folder, release ledgers included (today a release ledger is named `release-<repo>-<date>`).
Kubernetes snapshots ... keeping their `before-<name>` names."), and ticket #178 criteria 11 and 12.

Seams, read as text: skills/diagnose/SKILL.md (`## Ledger` and Process step 5); ship's read of
`.epf3/diagnose/<n>.md` in skills/ship/SKILL.md; skills/devops/SKILL.md `## Ledger`;
skills/devops/release.md; skills/devops/kubernetes.md `## Snapshot before a prod change`.
"""

import re

RENAME = r"\brenam\w*|\bmv\b"
TICKET = r"\bticket\b"
NUMBER = r"\bnumber\b|<n>"
FIRST_NAME_RULE = re.compile(
    r"\bkeeps? (its|the) first name\b|\bnever renamed\b|\bis not renamed\b", re.IGNORECASE
)
DIAGNOSIS_LEDGER_READ = ".epf3/diagnose/<n>.md"
DATE_AND_SLUG = "<yyyy-mm-dd>-<slug>"
OLD_RELEASE_NAME = "release-<repo>-<date>"
SNAPSHOT_NAME = "before-<name>"


def test_diagnose_renames_its_ledger_to_the_ticket_number(diagnose_rename_units, unit_matches):
    assert unit_matches(diagnose_rename_units, RENAME, TICKET, NUMBER), (
        "diagnose's Ledger and Process step 5 do not rename the ledger to the ticket number"
    )


def test_diagnose_drops_the_rule_that_the_ledger_keeps_its_first_name(diagnose_text, prose_sentences_of):
    old_rule = [sentence for sentence in prose_sentences_of(diagnose_text) if FIRST_NAME_RULE.search(sentence)]

    assert (bool(diagnose_text.strip()), old_rule) == (True, []), old_rule


def test_ship_reads_the_diagnosis_ledger_by_ticket_number(ship_text):
    assert DIAGNOSIS_LEDGER_READ in ship_text


def test_devops_ledgers_are_named_by_date_and_slug(devops_ledger_raw):
    assert DATE_AND_SLUG in devops_ledger_raw, devops_ledger_raw


def test_devops_release_ledger_drops_the_release_repo_date_name(devops_release_text):
    assert (bool(devops_release_text.strip()), OLD_RELEASE_NAME in devops_release_text) == (True, False)


def test_kubernetes_snapshots_keep_their_before_names(kubernetes_snapshot_raw):
    assert SNAPSHOT_NAME in kubernetes_snapshot_raw, kubernetes_snapshot_raw
