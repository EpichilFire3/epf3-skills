"""A fake gh for the scope block runs: one issue, held in the JSON file named by FAKE_GH_STATE.

The external boundary the scope block crosses (ledger, Bundle, Externals, and Bundle round 1 (1)):

- `gh issue view <n> --json <fields> [--jq <filter>]`: the issue object with the named fields; a
  --jq filter is run with `jq -r` over that object, as gh prints a string result raw.
- `gh issue edit <n> --body-file <file>`: the file's text (stdin for `-`) becomes the body.

Every other call, option or issue number is an error, exit 2, named on stderr.
"""

import json
import os
import subprocess
import sys

FIELDS = ("number", "title", "state", "body", "labels")
VALUE_OPTIONS = {"--json": "json", "--jq": "jq", "-q": "jq", "--body-file": "body-file", "-F": "body-file"}


def fail(message):
    sys.stderr.write("fake gh: " + message + ": gh " + " ".join(sys.argv[1:]) + "\n")
    sys.exit(2)


def parse(args):
    positional = []
    options = {}
    index = 0
    while index < len(args):
        arg = args[index]
        if arg.startswith("--") and "=" in arg:
            name, value = arg.split("=", 1)
            if name not in VALUE_OPTIONS:
                fail("unknown option " + name)
            options[VALUE_OPTIONS[name]] = value
        elif arg in VALUE_OPTIONS:
            if index + 1 >= len(args):
                fail("option without a value " + arg)
            options[VALUE_OPTIONS[arg]] = args[index + 1]
            index += 1
        elif arg.startswith("-") and arg != "-":
            fail("unknown option " + arg)
        else:
            positional.append(arg)
        index += 1
    return positional, options


def view(issue, options):
    if set(options) - {"json", "jq"} or "json" not in options:
        fail("unhandled view call")
    requested = [field.strip() for field in options["json"].split(",") if field.strip()]
    unknown = [field for field in requested if field not in FIELDS]
    if unknown:
        fail("unknown --json field " + ",".join(unknown))
    selected = {field: issue[field] for field in requested}
    if "jq" not in options:
        sys.stdout.write(json.dumps(selected) + "\n")
        return 0
    done = subprocess.run(
        ["jq", "-r", options["jq"]],
        input=json.dumps(selected).encode("utf-8"),
        capture_output=True,
        check=False,
        timeout=60,
    )
    sys.stdout.buffer.write(done.stdout)
    sys.stderr.buffer.write(done.stderr)
    return done.returncode


def edit(issue, options, state_path):
    if set(options) != {"body-file"}:
        fail("unhandled edit call")
    source = options["body-file"]
    if source == "-":
        text = sys.stdin.buffer.read().decode("utf-8")
    else:
        with open(source, "rb") as handle:
            text = handle.read().decode("utf-8")
    issue["body"] = text
    with open(state_path, "w", encoding="utf-8") as handle:
        json.dump(issue, handle)
    sys.stdout.write("https://github.com/owner/name/issues/" + str(issue["number"]) + "\n")
    return 0


def main():
    state_path = os.environ["FAKE_GH_STATE"]
    with open(state_path, encoding="utf-8") as handle:
        issue = json.load(handle)
    positional, options = parse(sys.argv[1:])
    if len(positional) != 3 or positional[0] != "issue":
        fail("unhandled call")
    command, number = positional[1], positional[2].lstrip("#")
    if number != str(issue["number"]):
        fail("no such issue " + number)
    if command == "view":
        return view(issue, options)
    if command == "edit":
        return edit(issue, options, state_path)
    fail("unhandled call")
    return 2


if __name__ == "__main__":
    sys.exit(main())
