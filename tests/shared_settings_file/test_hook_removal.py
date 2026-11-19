"""Hook removal through the shared helper: each installer removes only its own hook entries.

Spec merge-epf3-tools, Behaviour 28: one shared helper removes hook entries, each installer passing
its own test for which entries belong to it. Contract of strip_hooks(settings, is_ours) from the
surface bundle: remove every entry `is_ours` accepts, in place, and drop the groups, events and
`hooks` key that empties; entries of anyone else stay. A tool's entry is recognised by its marker
in the command string (MARKER: 'claude-wsl-notify', 'claude-input-cap').

Entry shapes follow the installed entries in the surface bundle (round 1): the skills installer's
SessionStart and SubagentStart entries, and the tool installers' entries with the home folder
written as /home/someone.
"""

import copy
import json

import pytest

WSL_NOTIFY = {
    "type": "command",
    "command": "python3 /home/someone/.local/share/claude-wsl-notify/notify.py 2>/dev/null || true",
    "async": True,
}
INPUT_CAP = {
    "type": "command",
    "command": "python3 /home/someone/.local/share/claude-input-cap/patch.py 2>/dev/null || true",
    "timeout": 15,
}
SKILLS_SESSION_BRIEF = {
    "type": "command",
    "command": '"python3" "$CLAUDE_PROJECT_DIR/.claude/skills/setup-skills/hooks/session-brief.py"',
    "timeout": 10,
}
SKILLS_JOURNAL = {
    "type": "command",
    "command": '"python3" "$CLAUDE_PROJECT_DIR/.claude/skills/recover/hooks/journal.py"',
    "timeout": 5,
}
OTHER = {"type": "command", "command": "/home/someone/bin/format-on-save.sh"}

SKILLS_MATCHER = "startup|resume|clear|compact"

# One settings file holding entries from the skills installer, from both tools and from another
# source (acceptance criterion 3).
MIXED = {
    "permissions": {"allow": ["Bash(ls)"]},
    "hooks": {
        "SessionStart": [
            {"matcher": SKILLS_MATCHER, "hooks": [SKILLS_SESSION_BRIEF, SKILLS_JOURNAL]},
            {"hooks": [INPUT_CAP]},
            {"matcher": "startup", "hooks": [OTHER]},
        ],
        "SubagentStart": [{"hooks": [SKILLS_JOURNAL]}],
        "Notification": [{"hooks": [WSL_NOTIFY]}],
        "PreToolUse": [
            {"matcher": "AskUserQuestion", "hooks": [WSL_NOTIFY]},
            {"matcher": "Bash", "hooks": [OTHER]},
        ],
        "Stop": [{"hooks": [WSL_NOTIFY]}],
    },
}


def _orderless(settings):
    """The settings with every group list and entry list sorted, since the spec states no order."""
    hooks = {
        event: sorted(
            (
                {**group, "hooks": sorted(group["hooks"], key=lambda e: json.dumps(e, sort_keys=True))}
                for group in groups
            ),
            key=lambda g: json.dumps(g, sort_keys=True),
        )
        for event, groups in settings.get("hooks", {}).items()
    }
    return {**settings, "hooks": hooks} if "hooks" in settings else settings


def test_strip_hooks_with_the_skills_test_removes_only_skills_entries(load_installer):
    setup = load_installer("skills")
    settings = copy.deepcopy(MIXED)

    setup.strip_hooks(settings, setup.is_our_hook)

    assert _orderless(settings) == _orderless(
        {
            "permissions": {"allow": ["Bash(ls)"]},
            "hooks": {
                "SessionStart": [
                    {"hooks": [INPUT_CAP]},
                    {"matcher": "startup", "hooks": [OTHER]},
                ],
                "Notification": [{"hooks": [WSL_NOTIFY]}],
                "PreToolUse": [
                    {"matcher": "AskUserQuestion", "hooks": [WSL_NOTIFY]},
                    {"matcher": "Bash", "hooks": [OTHER]},
                ],
                "Stop": [{"hooks": [WSL_NOTIFY]}],
            },
        }
    )


def test_wsl_notify_strip_ours_leaves_skills_input_cap_and_other_entries(load_installer):
    install = load_installer("wsl-notify")
    settings = copy.deepcopy(MIXED)

    result = install.strip_ours(settings)

    assert _orderless(result) == _orderless(
        {
            "permissions": {"allow": ["Bash(ls)"]},
            "hooks": {
                "SessionStart": [
                    {"matcher": SKILLS_MATCHER, "hooks": [SKILLS_SESSION_BRIEF, SKILLS_JOURNAL]},
                    {"hooks": [INPUT_CAP]},
                    {"matcher": "startup", "hooks": [OTHER]},
                ],
                "SubagentStart": [{"hooks": [SKILLS_JOURNAL]}],
                "PreToolUse": [{"matcher": "Bash", "hooks": [OTHER]}],
            },
        }
    )


def test_input_cap_strip_ours_leaves_skills_wsl_notify_and_other_entries(load_installer):
    install = load_installer("input-cap")
    settings = copy.deepcopy(MIXED)

    result = install.strip_ours(settings)

    assert _orderless(result) == _orderless(
        {
            "permissions": {"allow": ["Bash(ls)"]},
            "hooks": {
                "SessionStart": [
                    {"matcher": SKILLS_MATCHER, "hooks": [SKILLS_SESSION_BRIEF, SKILLS_JOURNAL]},
                    {"matcher": "startup", "hooks": [OTHER]},
                ],
                "SubagentStart": [{"hooks": [SKILLS_JOURNAL]}],
                "Notification": [{"hooks": [WSL_NOTIFY]}],
                "PreToolUse": [
                    {"matcher": "AskUserQuestion", "hooks": [WSL_NOTIFY]},
                    {"matcher": "Bash", "hooks": [OTHER]},
                ],
                "Stop": [{"hooks": [WSL_NOTIFY]}],
            },
        }
    )


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            {"hooks": {"Notification": [{"matcher": "", "hooks": [WSL_NOTIFY]}]}},
            {},
        ),
        (
            {
                "permissions": {"allow": ["Bash(ls)"]},
                "hooks": {"Notification": [{"matcher": "", "hooks": [WSL_NOTIFY]}]},
            },
            {"permissions": {"allow": ["Bash(ls)"]}},
        ),
        (
            {"hooks": {"Stop": [{"matcher": "", "hooks": [WSL_NOTIFY, OTHER]}]}},
            {"hooks": {"Stop": [{"matcher": "", "hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "Notification": [
                        {"matcher": "permission_prompt", "hooks": [OTHER]},
                        {"matcher": "", "hooks": [WSL_NOTIFY]},
                    ]
                }
            },
            {"hooks": {"Notification": [{"matcher": "permission_prompt", "hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "Notification": [{"matcher": "", "hooks": [WSL_NOTIFY]}],
                    "Stop": [{"matcher": "", "hooks": [WSL_NOTIFY]}],
                    "PostToolUse": [{"matcher": "Edit", "hooks": [OTHER]}],
                }
            },
            {"hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [OTHER]}]}},
        ),
        (
            {"permissions": {"allow": ["Bash(ls)"]}},
            {"permissions": {"allow": ["Bash(ls)"]}},
        ),
        (
            {},
            {},
        ),
        (
            {"hooks": {"Stop": [{"matcher": "", "hooks": [OTHER]}]}},
            {"hooks": {"Stop": [{"matcher": "", "hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "SessionStart": [{"matcher": "", "hooks": [INPUT_CAP]}],
                    "Notification": [{"matcher": "", "hooks": [WSL_NOTIFY]}],
                }
            },
            {"hooks": {"SessionStart": [{"matcher": "", "hooks": [INPUT_CAP]}]}},
        ),
    ],
    ids=[
        "only_ours_drops_hooks_key",
        "keeps_other_top_level_keys",
        "mixed_group_keeps_other_entry",
        "event_keeps_other_group",
        "ours_in_several_events",
        "no_hooks_key_unchanged",
        "empty_settings_unchanged",
        "only_others_unchanged",
        "input_cap_entry_stays",
    ],
)
def test_wsl_notify_strip_ours_removes_only_its_entries(load_installer, given, expected):
    install = load_installer("wsl-notify")
    settings = copy.deepcopy(given)

    result = install.strip_ours(settings)

    assert result == expected


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            {"hooks": {"SessionStart": [{"matcher": "", "hooks": [INPUT_CAP]}]}},
            {},
        ),
        (
            {"hooks": {"SessionStart": [{"matcher": "", "hooks": [OTHER, INPUT_CAP]}]}},
            {"hooks": {"SessionStart": [{"matcher": "", "hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "SessionStart": [
                        {"matcher": "", "hooks": [INPUT_CAP]},
                        {"matcher": "startup", "hooks": [OTHER]},
                    ]
                }
            },
            {"hooks": {"SessionStart": [{"matcher": "startup", "hooks": [OTHER]}]}},
        ),
        (
            {
                "hooks": {
                    "SessionStart": [{"matcher": "", "hooks": [INPUT_CAP]}],
                    "Notification": [{"matcher": "", "hooks": [WSL_NOTIFY]}],
                }
            },
            {"hooks": {"Notification": [{"matcher": "", "hooks": [WSL_NOTIFY]}]}},
        ),
    ],
    ids=[
        "only_ours_drops_hooks_key",
        "mixed_group_keeps_other_entry",
        "event_keeps_other_group",
        "wsl_notify_entry_stays",
    ],
)
def test_input_cap_strip_ours_removes_only_its_entries(load_installer, given, expected):
    install = load_installer("input-cap")
    settings = copy.deepcopy(given)

    result = install.strip_ours(settings)

    assert result == expected
