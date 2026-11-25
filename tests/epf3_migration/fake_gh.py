"""A fake gh for the migration tests: the tracker is the JSON file named by FAKE_GH_STATE.

The external boundary the migration crosses (ledger, Bundle, Externals: issue list, issue edit,
issue create; Ruling on the fake gh). The state is {"issues": [...], "next_number": n}; each issue
holds number, title, body, state ("OPEN" or "CLOSED") and labels (names). Calls answered as gh
answers them:

- issue list [--state open|closed|all] [--limit n] [--label l] [--search q] [--json f] [--jq x]:
  the issues in that state, open by default. --search is GitHub's index, which the fake does not
  hold: it answers every issue in the state, a superset the caller filters by body.
- issue view <n> [--json f] [--jq x]
- issue edit <n> [--body-file file | --body text] [--add-label l] [--remove-label l] [--title t]
- issue create --title t (--body text | --body-file file) [--label l] [--assignee a]: prints the
  new issue's URL, as gh does.
- issue close <n> [--comment text] [--reason r]; issue comment <n> (--body text | --body-file file)
- label create <name> [--color c] [--description d] [--force]; repo view [--json f] [--jq x];
  auth status

`-R`/`--repo` is taken and ignored on every call. Every other call or option is an error, exit 2,
named on stderr: the real gh is never reached and an unhandled call is never answered.
"""

import json
import os
import subprocess
import sys

URL = "https://github.com/example-owner/example-repo"

VALUE_OPTIONS = {
    "--state": "state",
    "-s": "state",
    "--limit": "limit",
    "-L": "limit",
    "--label": "label",
    "-l": "label",
    "--search": "search",
    "-S": "search",
    "--json": "json",
    "--jq": "jq",
    "-q": "jq",
    "--body-file": "body-file",
    "-F": "body-file",
    "--body": "body",
    "-b": "body",
    "--title": "title",
    "-t": "title",
    "--add-label": "add-label",
    "--remove-label": "remove-label",
    "--assignee": "assignee",
    "-a": "assignee",
    "--comment": "comment",
    "-c": "comment",
    "--reason": "reason",
    "-r": "reason",
    "--color": "color",
    "--description": "description",
    "-d": "description",
    "--repo": "repo",
    "-R": "repo",
}
FLAG_OPTIONS = {"--force": "force", "-f": "force"}
REPEATED = {"label", "add-label", "remove-label", "assignee"}

ISSUE_FIELDS = (
    "assignees",
    "author",
    "body",
    "closed",
    "closedAt",
    "comments",
    "createdAt",
    "id",
    "labels",
    "milestone",
    "number",
    "state",
    "stateReason",
    "title",
    "updatedAt",
    "url",
)
REPO_FIELDS = ("defaultBranchRef", "name", "nameWithOwner", "owner", "url", "isPrivate", "visibility")


def fail(message):
    sys.stderr.write("fake gh: " + message + ": gh " + " ".join(sys.argv[1:]) + "\n")
    sys.exit(2)


def parse(args):
    positional = []
    options = {}
    index = 0
    while index < len(args):
        arg = args[index]
        name, value = arg, None
        if arg.startswith("--") and "=" in arg:
            name, value = arg.split("=", 1)
        if name in FLAG_OPTIONS:
            options[FLAG_OPTIONS[name]] = True
        elif name in VALUE_OPTIONS:
            if value is None:
                if index + 1 >= len(args):
                    fail("option without a value " + name)
                value = args[index + 1]
                index += 1
            key = VALUE_OPTIONS[name]
            if key in REPEATED:
                options.setdefault(key, []).append(value)
            else:
                options[key] = value
        elif arg.startswith("-") and arg != "-":
            fail("unknown option " + arg)
        else:
            positional.append(arg)
        index += 1
    options.pop("repo", None)
    return positional, options


def allow(options, *names):
    extra = set(options) - set(names)
    if extra:
        fail("unhandled option " + ",".join(sorted(extra)))


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save(path, state):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(state, handle)


def issue_object(issue):
    closed = issue["state"] == "CLOSED"
    return {
        "assignees": [],
        "author": {"login": "example-owner"},
        "body": issue["body"],
        "closed": closed,
        "closedAt": "2026-01-02T00:00:00Z" if closed else None,
        "comments": [],
        "createdAt": "2026-01-01T00:00:00Z",
        "id": "I_fake" + str(issue["number"]),
        "labels": [{"name": name, "description": "", "color": "ededed"} for name in issue["labels"]],
        "milestone": None,
        "number": issue["number"],
        "state": issue["state"],
        "stateReason": "COMPLETED" if closed else "",
        "title": issue["title"],
        "updatedAt": "2026-01-01T00:00:00Z",
        "url": URL + "/issues/" + str(issue["number"]),
    }


def select(value, options, fields):
    requested = [field.strip() for field in options["json"].split(",") if field.strip()]
    unknown = [field for field in requested if field not in fields]
    if unknown:
        fail("unknown --json field " + ",".join(unknown))
    if isinstance(value, list):
        return [{field: item[field] for field in requested} for item in value]
    return {field: value[field] for field in requested}


def emit(value, options, fields, plain):
    if "json" not in options:
        if "jq" in options:
            fail("--jq without --json")
        sys.stdout.write(plain)
        return 0
    selected = select(value, options, fields)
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


def read_body(options):
    if "body" in options:
        return options["body"]
    source = options["body-file"]
    if source == "-":
        return sys.stdin.buffer.read().decode("utf-8")
    with open(source, "rb") as handle:
        return handle.read().decode("utf-8")


def find(state, number):
    for issue in state["issues"]:
        if str(issue["number"]) == number.lstrip("#"):
            return issue
    fail("no such issue " + number)
    return None


def issue_list(state, positional, options):
    allow(options, "state", "limit", "label", "search", "json", "jq")
    if len(positional) != 2:
        fail("unhandled list call")
    wanted = options.get("state", "open").lower()
    if wanted not in ("open", "closed", "all"):
        fail("unknown state " + wanted)
    issues = [issue for issue in state["issues"] if wanted == "all" or issue["state"].lower() == wanted]
    for label in options.get("label", []):
        issues = [issue for issue in issues if label in issue["labels"]]
    issues = issues[: int(options.get("limit", "30"))]
    plain = "".join(f"{issue['number']}\t{issue['state']}\t{issue['title']}\n" for issue in issues)
    return emit([issue_object(issue) for issue in issues], options, ISSUE_FIELDS, plain)


def issue_view(state, positional, options):
    allow(options, "json", "jq")
    if len(positional) != 3:
        fail("unhandled view call")
    issue = find(state, positional[2])
    plain = "title:\t" + issue["title"] + "\nstate:\t" + issue["state"] + "\n--\n" + issue["body"] + "\n"
    return emit(issue_object(issue), options, ISSUE_FIELDS, plain)


def issue_edit(state, positional, options, path):
    allow(options, "body", "body-file", "add-label", "remove-label", "title")
    if len(positional) != 3:
        fail("unhandled edit call")
    issue = find(state, positional[2])
    if "body" in options or "body-file" in options:
        issue["body"] = read_body(options)
    if "title" in options:
        issue["title"] = options["title"]
    issue["labels"] = [name for name in issue["labels"] if name not in options.get("remove-label", [])]
    issue["labels"] += [name for name in options.get("add-label", []) if name not in issue["labels"]]
    save(path, state)
    sys.stdout.write(URL + "/issues/" + str(issue["number"]) + "\n")
    return 0


def issue_create(state, positional, options, path):
    allow(options, "title", "body", "body-file", "label", "assignee")
    if len(positional) != 2 or "title" not in options:
        fail("unhandled create call")
    if "body" not in options and "body-file" not in options:
        fail("create without a body")
    number = state["next_number"]
    state["next_number"] = number + 1
    state["issues"].append(
        {
            "number": number,
            "title": options["title"],
            "body": read_body(options),
            "state": "OPEN",
            "labels": list(options.get("label", [])),
        }
    )
    save(path, state)
    sys.stdout.write(URL + "/issues/" + str(number) + "\n")
    return 0


def issue_close(state, positional, options, path):
    allow(options, "comment", "reason")
    if len(positional) != 3:
        fail("unhandled close call")
    issue = find(state, positional[2])
    issue["state"] = "CLOSED"
    save(path, state)
    return 0


def issue_comment(state, positional, options):
    allow(options, "body", "body-file")
    if len(positional) != 3 or ("body" not in options and "body-file" not in options):
        fail("unhandled comment call")
    issue = find(state, positional[2])
    read_body(options)
    sys.stdout.write(URL + "/issues/" + str(issue["number"]) + "#issuecomment-1\n")
    return 0


def label_create(positional, options):
    allow(options, "color", "description", "force")
    if len(positional) != 3:
        fail("unhandled label call")
    return 0


def repo_view(positional, options):
    allow(options, "json", "jq")
    if len(positional) != 2:
        fail("unhandled repo view call")
    repo = {
        "defaultBranchRef": {"name": "main"},
        "name": "example-repo",
        "nameWithOwner": "example-owner/example-repo",
        "owner": {"login": "example-owner"},
        "url": URL,
        "isPrivate": False,
        "visibility": "PUBLIC",
    }
    return emit(repo, options, REPO_FIELDS, "name:\texample-owner/example-repo\n")


def main():
    path = os.environ["FAKE_GH_STATE"]
    state = load(path)
    positional, options = parse(sys.argv[1:])
    command = tuple(positional[:2])
    if command == ("issue", "list"):
        return issue_list(state, positional, options)
    if command == ("issue", "view"):
        return issue_view(state, positional, options)
    if command == ("issue", "edit"):
        return issue_edit(state, positional, options, path)
    if command == ("issue", "create"):
        return issue_create(state, positional, options, path)
    if command == ("issue", "close"):
        return issue_close(state, positional, options, path)
    if command == ("issue", "comment"):
        return issue_comment(state, positional, options)
    if command == ("label", "create"):
        return label_create(positional, options)
    if command == ("repo", "view"):
        return repo_view(positional, options)
    if command == ("auth", "status"):
        allow(options)
        sys.stdout.write("github.com\n  Logged in to github.com account example-owner\n")
        return 0
    fail("unhandled call")
    return 2


if __name__ == "__main__":
    sys.exit(main())
