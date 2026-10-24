# Probes

The read-only commands that build the environment card. You run every one you can reach. Section 1
to 3 run on this machine. Section 4 covers other hosts and services: check your access first and
run them yourself where you have it; only what you cannot reach goes to the user as Chunk 0.
Section 5 is public sources you may query at any time.

Nothing here installs, writes, fetches, restarts or logs in. Run only the sections the task
touches: a Python upgrade does not need the Jenkins probes.

Tested 2026-09-15 on Ubuntu 24.04 under WSL2. That machine has no `jq` and no `node`, and `rg` is a
shell function rather than a binary, so nothing below depends on any of them. JSON is parsed with
`python3`.

## Rules

- **Never print a secret.** For `.env` files, list keys, never values.
- **A failed probe is a fact.** `command not found` means not installed. Record it as such.
- **A doc mention is a claim.** A probe on the target beats a manifest pin, which beats a doc
  mention, which beats memory. When two disagree, record both.
- **Your shell is not the user's terminal.** Yours is non-interactive. An activated venv, `nvm use`,
  `pyenv shell` or a conda env lives in the user's terminal only. When the task depends on that
  state, put `command -v python3; python3 --version` (or the `node` equivalent) in Chunk 0 as well.

## 1. Branch and docs

Where you are:

```bash
git rev-parse --show-toplevel
git rev-parse --abbrev-ref HEAD
git status -sb | head -1
git log -1 --format='%h %s (%cr)'
git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null
```

The branch the user named, `B`:

```bash
git branch -a --list "*$B*"
git ls-remote --heads origin "$B"
```

Local `origin/*` refs are only as fresh as the last fetch. While gathering, prefer `git ls-remote`:
it reads the remote and changes no local ref. `git fetch` is fine once the task needs fresh refs.
`git pull` is never a probe, because it changes the user's working branch.

Markdown in the repo:

```bash
git ls-files -- '*.md' '*.mdx' | head -200
```

Read first: `README*`, `CLAUDE.md`, `AGENTS.md`, `docs/`, any `*.md` at the root, and any
file whose name mentions runbook, setup, install, deploy, upgrade, jenkins or ci.

Version mentions across all markdown:

```bash
git grep -n -I -i -E '(ubuntu|debian|python|node|java|jdk|jenkins|docker|compose|postgres|mysql|redis|django|fastapi|flask|nestjs|react|next\.js|terraform|kubectl|kubernetes|helm|ansible)[^0-9|]{0,12}v?[0-9]+\.[0-9]+' -- '*.md' '*.mdx'
```

API versions:

```bash
git grep -n -I -i -E '/v[0-9]+/|api[-_ ]?version' -- '*.md' '*.mdx'
```

Expect false positives from both greps. They find leads; the card only takes a lead that a manifest
or a probe confirms, or marks it `doc`.

**When `B` is not checked out,** read its files, not HEAD's. Both commands take a revision:

```bash
git grep -n -I -i -E '<same pattern>' "origin/$B" -- '*.md' '*.mdx'
git show "origin/$B:README.md"
```

## 2. Pins in the repo

Manifests outrank prose, because the tooling enforces them.

| File | Pins | Read it with |
|---|---|---|
| `.python-version`, `.nvmrc`, `.node-version`, `.tool-versions`, `.sdkmanrc`, `runtime.txt` | runtime | `cat` |
| `pyproject.toml` | Python floor | `grep -nE 'requires-python\|^python *=' pyproject.toml` |
| `setup.cfg`, `setup.py` | Python floor | `grep -n python_requires setup.cfg setup.py` |
| `requirements*.txt`, `uv.lock`, `poetry.lock`, `Pipfile.lock` | library versions | `grep -n -i -A1 '<lib>' <file>` |
| `package.json` | Node floor, package manager | `python3 -c 'import json; d=json.load(open("package.json")); print(d.get("engines"), d.get("packageManager"))'` |
| `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock` | library versions | `grep -n -m3 '<lib>' <file>` |
| `pom.xml`, `build.gradle*` | Java release | `grep -nE 'maven.compiler.(release\|source)\|<java.version>\|sourceCompatibility\|languageVersion' pom.xml build.gradle*` |
| `Dockerfile*` | base images | `git grep -n -E '^FROM ' -- '*Dockerfile*'` |
| `*compose*.y*ml` | service images | `git grep -n -E '^\s*image:' -- '*compose*.y*ml'` |
| `Jenkinsfile*`, `*.groovy` | agents, tools, shared libs | `git grep -n -E 'image |docker\(\|tools *\{\|jdk \|maven \|nodejs \|@Library\|label ' -- 'Jenkinsfile*' '*.groovy'` |
| `.github/workflows/*` | CI runners, matrices | `git grep -n -E 'runs-on:\|python-version:\|node-version:\|java-version:\|container:\|image:' -- '.github/workflows/*'` |
| `.gitlab-ci.yml` | CI images | `grep -n 'image:' .gitlab-ci.yml` |
| `openapi.json` | API version | `python3 -c 'import json; d=json.load(open("openapi.json")); print(d.get("openapi") or d.get("swagger"), d["info"]["version"])'` |
| `openapi.yaml` | API version | `grep -n -m1 -A3 '^info:' openapi.yaml` |
| k8s manifests | resource API versions | `git grep -h 'apiVersion:' -- '*.yaml' '*.yml' \| sort \| uniq -c` |
| `.env`, `.env.*` | which settings exist | `grep -hoE '^[A-Za-z_][A-Za-z0-9_]*=' .env* 2>/dev/null \| sort -u` (keys only) |

The `\|` in the table is the markdown escape for a pipe. In a shell it is a plain `|`.

## 3. This machine

OS and access:

```bash
. /etc/os-release && echo "$PRETTY_NAME ($VERSION_CODENAME)"
uname -srm
grep -qi microsoft /proc/version && echo "WSL"
dpkg --print-architecture 2>/dev/null
ps -p 1 -o comm=
sudo -n true 2>/dev/null && echo "sudo: no password" || echo "sudo: needs password"
```

`ps -p 1` prints `systemd` when there is one. WSL without systemd has no working `systemctl`, and
that changes how services are started.

Which tools exist. `type -P` reports real binaries only, so a shell function or alias does not
count:

```bash
for t in git curl wget jq rg make gh ssh docker kubectl helm terraform ansible java mvn gradle node npm pnpm yarn python3 python pip3 uv pipx pyenv poetry conda psql mysql redis-cli; do
  printf '%-10s %s\n' "$t" "$(type -P "$t" || echo -)"
done
```

Versions, only for what exists:

```bash
git --version
curl --version | head -1
python3 -c 'import sys; print(sys.version.split()[0], sys.executable)'
python3 -m pip --version 2>&1 | head -1
echo "venv: ${VIRTUAL_ENV:-none}"
python3 -c 'import sysconfig,os; p=os.path.join(sysconfig.get_path("stdlib"),"EXTERNALLY-MANAGED"); print("PEP 668: externally managed" if os.path.exists(p) else "PEP 668: not marked")'
node --version; npm --version
java -version 2>&1 | head -1; echo "JAVA_HOME=${JAVA_HOME:-unset}"
docker version --format 'docker client {{.Client.Version}} server {{.Server.Version}}' 2>&1 | head -1
docker compose version 2>/dev/null || docker-compose --version 2>/dev/null
kubectl version --client 2>/dev/null | head -1
```

The project's own interpreter, which is often not the system one:

```bash
ls -d .venv venv 2>/dev/null
.venv/bin/python --version 2>/dev/null
.venv/bin/python -c 'import importlib.metadata as m; print(m.version("<lib>"))' 2>/dev/null
```

What a package manager would install, from the local apt cache (can be stale):

```bash
apt-cache policy <pkg> | head -3
dpkg-query -W -f='${Package} ${Version}\n' <pkg> 2>/dev/null
```

## 4. Targets you cannot reach: Chunk 0

Check your access first, and run these yourself wherever you have it:

```bash
ssh -o BatchMode=yes -o ConnectTimeout=5 "$HOST" true && echo "ssh: key access"
[ -n "$JENKINS_TOKEN" ] && echo "JENKINS_TOKEN: set"
curl -sS -o /dev/null -m 5 -w 'HTTP %{http_code}\n' "$JENKINS_URL/login"
```

`BatchMode` fails instead of prompting, so a password-only host shows up as no access. Check a
token is set, never print it. Only what you cannot reach goes to the user: give only the probes
the task needs, in one chunk, labelled read-only, with a `Yours because` line, each group behind a
`==` marker. The commands below are written for either of you to run.

A Linux host, run there (over `ssh`):

```bash
echo "== host"; hostname; . /etc/os-release && echo "$PRETTY_NAME"; uname -srm
echo "== python"; command -v python3; python3 --version 2>&1
echo "== java"; java -version 2>&1 | head -1
echo "== docker"; docker --version 2>&1
echo "== disk"; df -h / | tail -1
```

The user's own terminal, when shell state matters:

```bash
echo "== shell"; echo "$SHELL"; command -v python3 node java; echo "venv: ${VIRTUAL_ENV:-none}"
python3 --version 2>&1; node --version 2>&1
```

Jenkins core version. The `X-Jenkins` header needs no login:

```bash
JENKINS_URL="https://jenkins.example.com"   # edit
echo "== jenkins core"; curl -sSI "$JENKINS_URL/login" | grep -i '^x-jenkins:'
```

Jenkins plugins need an API token. `-g` stops curl reading `[` `]` as a glob:

```bash
JENKINS_USER="your-user"                    # edit
read -rsp 'Jenkins API token: ' JENKINS_TOKEN; echo
echo "== jenkins plugins"
curl -sSg -u "$JENKINS_USER:$JENKINS_TOKEN" "$JENKINS_URL/pluginManager/api/json?depth=1&tree=plugins[shortName,version]" \
  | python3 -c 'import json,sys; [print(p["shortName"], p["version"]) for p in json.load(sys.stdin)["plugins"]]' | sort
```

The Java on a Jenkins agent is not the controller's. In the browser:

```text
Manage Jenkins > Nodes > <agent name> > System Information > java.version
```

An HTTP API:

```bash
BASE="https://api.example.com"               # edit
echo "== health"; curl -sS -o /dev/null -w 'HTTP %{http_code}\n' "$BASE/health"
echo "== openapi"; curl -sS "$BASE/openapi.json" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("openapi") or d.get("swagger"), d["info"]["version"])'
```

A database, a cluster:

```bash
echo "== postgres"; psql "$DATABASE_URL" -Atc 'select version()'
echo "== k8s"; kubectl config current-context; kubectl version 2>/dev/null | tail -2
```

## 5. Public sources, any time

Docs, release notes and registries are not the user's systems. Query them yourself, and name the
one you used next to the step that relied on it.

- **Context7**, for library docs at a version. MCP tools if configured; otherwise
  `npx ctx7@latest library <name> "<query>"`, then `npx ctx7@latest docs /org/project/<version>
  "<query>"`. The CLI needs `node`. Use the version-specific ID that matches the card, and stop
  after three attempts per question, as its own skill says.
- **The vendor's docs and release notes**, fetched directly, when Context7 has nothing.
- **PyPI**, the Python floor of a release:
  `curl -sS https://pypi.org/pypi/<pkg>/<ver>/json | python3 -c 'import json,sys; i=json.load(sys.stdin)["info"]; print(i["version"], i["requires_python"])'`
- **npm**: `npm view <pkg>@<ver> engines`, or `curl -sS https://registry.npmjs.org/<pkg>/<ver>`.
- **Ubuntu packages** per release: `https://packages.ubuntu.com/<codename>/<pkg>`.
- **The tool itself**, the cheapest version check there is:
  `<tool> --help 2>&1 | grep -- '--<flag>'`. When unsure whether the installed version has a flag,
  this goes in the chunk ahead of the command that uses it.
