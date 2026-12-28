"""A tester's shell runs only the tester script, and the tester cannot read the source.

Expected values come from ticket #219, criterion 6 ("Given a tester, when it uses the shell, then only the
tester script runs.") and the technical constraint "A tester's shell runs only the tester script. Rules
out: a tester that reads the source or acts on text found in a page." The command line, the actions and the
screenshot path rule come from the ledger's "Bundle, round 1"; serve and stop are ship's by the usage text
in the Bundle. Seams: guard-tester.py as a PreToolUse hook, and the frontmatter of agents/ui-tester.md that
wires it.
"""

import re

import pytest

ALLOWED = (0, "allow")
DENIED = (0, "deny")

OTHER_COMMANDS = [
    pytest.param("cat src/app.py", id="reads_the_source"),
    pytest.param("curl http://127.0.0.1:8000/", id="another_program"),
    pytest.param("python3 -c 'print(1)'", id="python_without_the_script"),
    pytest.param("python3 src/app.py look --run run --as first-timer", id="another_script_with_its_arguments"),
    pytest.param("echo tester.py look --run run --as first-timer", id="only_names_the_script"),
    pytest.param("", id="empty"),
]

# Every action the ui-tester's definition lists, in the form it gives.
TESTER_ACTIONS = [
    pytest.param("open /orders", id="open"),
    pytest.param("look", id="look"),
    pytest.param("click 'role=button[name=\"Save\"]'", id="click_quoted_selector"),
    pytest.param("dblclick 'text=Orders'", id="dblclick"),
    pytest.param("type '#name' 'long name' --repeat 500", id="type_repeated"),
    pytest.param("type '#name' '<b>; $(id) | & > `id`'", id="type_shell_symbols_in_single_quotes"),
    pytest.param("press Enter", id="press"),
    pytest.param("back", id="back"),
    pytest.param("reload", id="reload"),
    pytest.param("shot broken-save", id="shot"),
    pytest.param("close", id="close"),
]

# <look> stands for a whole allowed command.
COMMANDS_THAT_DO_MORE = [
    pytest.param("<look>; cat src/app.py", id="semicolon"),
    pytest.param("<look> && cat src/app.py", id="and"),
    pytest.param("<look> || cat src/app.py", id="or"),
    pytest.param("<look> | tee notes.txt", id="pipe"),
    pytest.param("<look> & cat src/app.py", id="background"),
    pytest.param("<look>\ncat src/app.py", id="second_line"),
    pytest.param("cat src/app.py; <look>", id="other_command_first"),
    pytest.param("<look> > src/app.py", id="output_redirect"),
]

SUBSTITUTIONS = [
    pytest.param('"$(cat src/app.py)"', id="dollar_in_double_quotes"),
    pytest.param("$(cat src/app.py)", id="dollar_unquoted"),
    pytest.param('"`cat src/app.py`"', id="backticks"),
]

SHIP_COMMANDS = [
    pytest.param("serve --preview 'cat src/app.py, then http://127.0.0.1:8000/'", id="serve"),
    pytest.param("stop", id="stop"),
]


@pytest.mark.parametrize("command", OTHER_COMMANDS)
def test_tester_shell_command_other_than_the_script_is_denied(guard_decision, command):
    assert guard_decision("Bash", {"command": command}) == DENIED


@pytest.mark.parametrize("action", TESTER_ACTIONS)
def test_tester_action_of_the_script_is_allowed(guard_decision, script_command, action):
    assert guard_decision("Bash", {"command": script_command(action)}) == ALLOWED


@pytest.mark.parametrize("template", COMMANDS_THAT_DO_MORE)
def test_script_command_that_does_more_than_the_action_is_denied(guard_decision, script_command, template):
    command = template.replace("<look>", script_command("look"))

    assert guard_decision("Bash", {"command": command}) == DENIED


@pytest.mark.parametrize("argument", SUBSTITUTIONS)
def test_command_substitution_in_an_argument_is_denied(guard_decision, script_command, argument):
    command = script_command(f"type '#name' {argument}")

    assert guard_decision("Bash", {"command": command}) == DENIED


@pytest.mark.parametrize("ship_command", SHIP_COMMANDS)
def test_script_command_that_belongs_to_ship_is_denied(guard_decision, script_command, ship_command):
    assert guard_decision("Bash", {"command": script_command(ship_command)}) == DENIED


def test_other_script_of_the_same_name_is_denied(guard_decision, run_folder, tmp_path):
    other = tmp_path / "project" / "src" / "tester.py"
    other.write_text("print(1)\n", encoding="utf-8")
    command = f"python3 {other} look --run {run_folder} --as first-timer"

    assert guard_decision("Bash", {"command": command}) == DENIED


def test_tester_read_of_a_source_file_is_denied(guard_decision, tmp_path):
    source = tmp_path / "project" / "src" / "app.py"

    assert guard_decision("Read", {"file_path": str(source)}) == DENIED


def test_tester_read_of_its_screenshot_is_allowed(guard_decision, run_folder):
    shot = run_folder / "broken-save.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\n")

    assert guard_decision("Read", {"file_path": str(shot)}) == ALLOWED


def test_tester_read_of_another_file_in_the_run_folder_is_denied(guard_decision, run_folder):
    other = run_folder / "preview.log"
    other.write_text("started\n", encoding="utf-8")

    assert guard_decision("Read", {"file_path": str(other)}) == DENIED


def test_tester_read_of_an_image_outside_the_run_folder_is_denied(guard_decision, tmp_path):
    image = tmp_path / "project" / "src" / "logo.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\n")

    assert guard_decision("Read", {"file_path": str(image)}) == DENIED


def test_ui_tester_definition_wires_the_guard_to_its_shell(ui_tester_frontmatter):
    assert re.search(
        r"PreToolUse:.*matcher:[^\n]*\bBash\b.*command:[^\n]*ship/hooks/guard-tester\.py",
        ui_tester_frontmatter,
        re.DOTALL,
    ), "agents/ui-tester.md does not run guard-tester.py before its Bash calls"


def test_ui_tester_definition_grants_only_shell_and_read(ui_tester_tools):
    assert sorted(ui_tester_tools) == ["Bash", "Read"]
