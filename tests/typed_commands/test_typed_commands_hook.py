"""Typed slash commands on any line after the first are handed to the model, in the order typed.

Ticket #172, criteria 1 to 5. The hook finds every line after the first that starts with
`/<name>`, where <name> is a skill installed under .claude/skills/, and adds context naming each
command and its arguments (the rest of that line) in the order typed. The first line is left out:
the harness already starts a command there. A /name that is not an installed skill, one
mid-sentence, or one inside a fenced code block is not listed. With none found, or with malformed
or empty input, the hook prints nothing and exits 0. find_commands' docstring: fence state runs
from the first line.

Ruling 2 (ledger): a command is listed when its literal `/<name> <args>` text appears in the
additionalContext; the order is the order those texts appear in it.
"""

import json

import pytest


def context_of(stdout):
    return json.loads(stdout)["hookSpecificOutput"]["additionalContext"]


def listed(stdout, candidates):
    """The candidate command lines the hook's context names, in the order the context names them."""
    context = context_of(stdout)
    return sorted((line for line in candidates if line in context), key=context.index)


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("a a b a\n/ship 160\n/ship 162", ["/ship 160", "/ship 162"]),
        ("a a b a\n/ship 162\n/ship 160", ["/ship 162", "/ship 160"]),
        ("go\n/ship 160 162 --dry-run", ["/ship 160 162 --dry-run"]),
        ("please run these\n/recover all\n/ship 160", ["/recover all", "/ship 160"]),
        ("a\n\n/ship 160\n\nthanks\n/ship 162", ["/ship 160", "/ship 162"]),
    ],
    ids=[
        "ticket_example",
        "reverse_typed_order",
        "arguments_are_the_rest_of_the_line",
        "two_skills",
        "blank_lines_between",
    ],
)
def test_typed_commands_after_the_first_line_are_named_in_typed_order(submit, prompt, expected):
    result = submit(prompt)

    assert listed(result.stdout, expected) == expected, result.stdout


def test_the_added_context_is_user_prompt_submit_hook_output(submit):
    result = submit("a a b a\n/ship 160")

    assert (result.returncode, json.loads(result.stdout)["hookSpecificOutput"]["hookEventName"]) == (
        0,
        "UserPromptSubmit",
    ), result.stderr


def test_a_typed_command_without_arguments_adds_context(submit):
    result = submit("a a b a\n/ship")

    assert (result.returncode, json.loads(result.stdout)["hookSpecificOutput"]["hookEventName"]) == (
        0,
        "UserPromptSubmit",
    ), result.stderr


def test_the_context_names_skill_md_as_the_fallback_to_follow(submit):
    result = submit("a a b a\n/ship 160")

    assert "SKILL.md" in context_of(result.stdout), result.stdout


@pytest.mark.parametrize(
    "prompt",
    [
        "a a b a",
        "a a b a\nnothing to run here",
        "/ship 160",
        "a a b a\n/notaskill 3",
        "a a b a\nplease /ship 170 now",
        "a a b a\n```\n/ship 170\n```",
        "",
        "  \n\t\n",
    ],
    ids=[
        "one_plain_line",
        "plain_lines",
        "command_only_on_the_first_line",
        "not_a_skill",
        "mid_sentence",
        "inside_fence",
        "empty_prompt",
        "whitespace_only_prompt",
    ],
)
def test_a_prompt_without_a_typed_command_prints_nothing_and_exits_0(submit, prompt):
    result = submit(prompt)

    assert (result.returncode, result.stdout) == (0, ""), result.stderr


@pytest.mark.parametrize(
    ("prompt", "candidates"),
    [
        ("a a b a\n/notaskill 3\n/ship 160", ["/notaskill 3", "/ship 160"]),
        ("a a b a\n/shipit 5\n/ship 160", ["/shipit 5", "/ship 160"]),
        ("a a b a\nplease /ship 170 now\n/ship 160", ["/ship 170", "/ship 160"]),
        ("a a b a\n```\n/ship 170\n```\n/ship 160", ["/ship 170", "/ship 160"]),
        ("a a b a\n```text\n/ship 170\n```\n/ship 160", ["/ship 170", "/ship 160"]),
        ("```\n/ship 170\n```\n/ship 160", ["/ship 170", "/ship 160"]),
    ],
    ids=[
        "not_a_skill",
        "skill_name_prefix",
        "mid_sentence",
        "inside_fence",
        "inside_fence_with_info_string",
        "fence_opened_on_first_line",
    ],
)
def test_a_line_that_is_not_a_typed_command_is_not_listed(submit, prompt, candidates):
    result = submit(prompt)

    assert listed(result.stdout, candidates) == ["/ship 160"], result.stdout


def test_a_command_on_the_first_line_is_not_listed(submit):
    result = submit("/ship 160\n/ship 162")

    assert listed(result.stdout, ["/ship 160", "/ship 162"]) == ["/ship 162"], result.stdout


@pytest.mark.parametrize(
    "stdin_text",
    [
        "",
        "not json",
        "[1, 2]",
        "{}",
        '{"prompt": null}',
        '{"prompt": 5}',
        '{"prompt": ["a", "/ship 160"]}',
        '{"prompt": "a a b a\\n/ship 160"',
    ],
    ids=[
        "empty_input",
        "not_json",
        "json_array",
        "prompt_missing",
        "prompt_null",
        "prompt_a_number",
        "prompt_a_list",
        "truncated_json",
    ],
)
def test_malformed_or_empty_hook_input_exits_0_with_no_output(run_hook, stdin_text):
    result = run_hook(stdin_text)

    assert (result.returncode, result.stdout) == (0, ""), result.stderr


def test_epf3_hooks_off_disables_the_hook(submit):
    result = submit("a a b a\n/ship 160", EPF3_HOOKS="off")

    assert (result.returncode, result.stdout) == (0, ""), result.stderr
