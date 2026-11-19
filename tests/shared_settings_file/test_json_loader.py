"""load_json(path, default=None, strict=False), the one JSON loader the installers share.

Contract from the surface bundle (skills/setup-skills/shared/settings_file.py): the parsed file, or
`default` when it is missing or not valid JSON (an editor's settings.json allows comments);
`strict` raises ValueError for invalid JSON instead. Spec merge-epf3-tools, Behaviour 28.
"""

import importlib.util
from pathlib import Path

import pytest

SHARED_MODULE = (
    Path(__file__).resolve().parents[2] / "skills" / "setup-skills" / "shared" / "settings_file.py"
)
_spec = importlib.util.spec_from_file_location("epf3_shared_settings_file_loader", SHARED_MODULE)
settings_file = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(settings_file)

FALLBACK = {"fallback": True}

INVALID_JSON = [
    '{\n  // editor comment\n  "theme": "dark"\n}\n',
    '{"theme": "dark",}\n',
    "",
    "   \n\t\n",
    '{"hooks": {"Stop": [',
]
INVALID_IDS = ["line_comment", "trailing_comma", "empty_file", "whitespace_only", "truncated"]


def _write(tmp_path, text):
    path = tmp_path / "settings.json"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_load_json_returns_the_parsed_file(tmp_path):
    path = _write(tmp_path, '{"hooks": {}, "theme": "dark", "count": 3}')

    result = settings_file.load_json(path, default=FALLBACK)

    assert result == {"hooks": {}, "theme": "dark", "count": 3}


@pytest.mark.parametrize(
    ("text", "expected"),
    [("[]", []), ("{}", {}), ("0", 0), ("false", False), ("null", None), ('""', "")],
    ids=["empty_list", "empty_object", "zero", "false", "null", "empty_string"],
)
def test_load_json_returns_a_falsy_parsed_value_rather_than_the_default(tmp_path, text, expected):
    path = _write(tmp_path, text)

    result = settings_file.load_json(path, default=FALLBACK)

    assert (type(result), result) == (type(expected), expected)


def test_load_json_returns_none_for_a_missing_file_without_a_default(tmp_path):
    path = str(tmp_path / "absent.json")

    result = settings_file.load_json(path)

    assert result is None


def test_load_json_returns_the_default_for_a_missing_file(tmp_path):
    path = str(tmp_path / "absent.json")

    result = settings_file.load_json(path, default={"fallback": True})

    assert result == {"fallback": True}


@pytest.mark.parametrize("text", INVALID_JSON, ids=INVALID_IDS)
def test_load_json_returns_the_default_for_invalid_json(tmp_path, text):
    path = _write(tmp_path, text)

    result = settings_file.load_json(path, default={"fallback": True})

    assert result == {"fallback": True}


@pytest.mark.parametrize("text", INVALID_JSON, ids=INVALID_IDS)
def test_load_json_strict_raises_value_error_for_invalid_json(tmp_path, text):
    path = _write(tmp_path, text)

    with pytest.raises(ValueError):
        settings_file.load_json(path, default={"fallback": True}, strict=True)


def test_load_json_strict_returns_the_default_for_a_missing_file(tmp_path):
    path = str(tmp_path / "absent.json")

    result = settings_file.load_json(path, default={"fallback": True}, strict=True)

    assert result == {"fallback": True}


def test_load_json_strict_returns_the_parsed_file(tmp_path):
    path = _write(tmp_path, '{"permissions": {"allow": ["Bash(git status)"]}}')

    result = settings_file.load_json(path, default={"fallback": True}, strict=True)

    assert result == {"permissions": {"allow": ["Bash(git status)"]}}
