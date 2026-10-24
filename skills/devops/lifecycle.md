# Startup, update and rollback scripts

Read by `devops` for scripts that bring a stack up, update it, roll it back, bring it back after
a reboot, or set up a developer machine. The rules draw on pstack's
`principle-make-operations-idempotent`, akin-ozer's `bash-script-generator`, mattpocock's
`wizard`, and the rollback flow in Hainrixz/all-deploy.

This skill itself runs docker, kubectl, git and gh directly, with the commands written down. It
ships no wrapper of its own. The scripts in this file are a different thing: deliverables
committed to a target repo, so that Jenkins, the user and this skill all deploy and roll back
the same way.

## What to check first

- **Where the deploy logic lives.** Inline in a Jenkinsfile means no script lets the user deploy
  or roll back the way Jenkins does. That is a finding; the deploy script below fixes it.
- **A `build.sh` or similar menu** of build, run, compose and clean commands for local work.
  Check its cleanup for the hazard described in `docker.md`.
- **Several implementations of one setup** (`scripts/setup-local-db.sh`, `.ps1` and `.js`, say).
  A `docker-compose.local.yml` with `docker-entrypoint-initdb.d` often already does most of it
  (rule 11).
- **Container init hooks** (`scripts/docker-init.sh`, an object-store init script). They should
  be idempotent (`IF NOT EXISTS`).
- **After a reboot**, `restart: always` brings the containers back when the Docker daemon
  starts, provided the daemon is enabled at boot. Check that it is (Startup after a reboot).

## Rules for every script written here

1. **`#!/usr/bin/env bash` and `set -Eeuo pipefail`.**
2. **Idempotent.** Running it twice gives the same end state, and so does rerunning it after a
   crash at any line. At every line that changes something, ask what happens if the last run
   died right there.
3. **Preflight first.** Tools present, target reachable, inputs valid, files in place. Nothing
   changes until every check passes.
4. **Record before replacing.** Read and log the running version before anything replaces it.
5. **The health gate is inside the script**, and a failed gate rolls back.
6. **One run at a time per target**, with `flock`. The lock goes away when the process exits, so
   a crash leaves no stale lock behind.
7. **Non-interactive.** Arguments and environment variables, never prompts, because Jenkins runs
   it. `--dry-run` prints what would run. A step only a person can do goes through `wizard`,
   never a prompt inside a script.
8. **No secrets** in arguments, in output, or under `set -x`. Env files carry them.
9. **Distinct exit codes**, documented in the header, so Jenkins and the report can tell what
   happened.
10. **UTC timestamps on stderr**, and one summary line at the end.
11. **One implementation per job.** Three copies of one setup, in sh, ps1 and js, drift apart.
    When an Author change touches one of them, the ticket picks one, deletes the others, and
    the commit body says which and why. The recommendation is bash plus compose, with Windows
    developers on WSL or Docker Desktop. The choice is the user's.
12. **`bash -n` and `shellcheck` clean.**

## The deploy script

Copy it into the target repo as `scripts/deploy.sh` and run it from the directory that holds
the compose file (the Jenkins workspace). One script covers deploy, update and rollback, because
a rollback is a deploy of an older tag. Any other variables the compose file needs (`BRANCH`,
the port) come from the caller's environment, as they do in Jenkins.

```bash
#!/usr/bin/env bash
# Deploy one compose service to an image tag, gate on health, roll back on failure.
# Usage: deploy.sh <project> <service> <tag> [--dry-run]
#   deploy.sh <app>-main <app> main-58    update
#   deploy.sh <app>-main <app> main-57    roll back: a deploy of an older tag
# Env: COMPOSE_FILE (docker-compose.yml), HEALTH_TIMEOUT (180), DEPLOY_LOG (/opt/<app>/deploys.log),
#      plus every variable the compose file interpolates.
# Exit: 0 healthy, 1 error, 2 usage, 3 unhealthy and rolled back, 4 unhealthy and rollback failed.
set -Eeuo pipefail

usage() { sed -n '2,8p' "$0" >&2; exit 2; }
[[ $# -eq 3 || ( $# -eq 4 && ${4:-} == --dry-run ) ]] || usage
project=$1 service=$2 tag=$3 dry=${4:-}
file=${COMPOSE_FILE:-docker-compose.yml}
timeout=${HEALTH_TIMEOUT:-180}
log=${DEPLOY_LOG:-/opt/<app>/deploys.log}
prev=

say() { printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" >&2; }
compose() { docker compose -p "$project" -f "$file" "$@"; }
up() { IMAGE_TAG=$1 compose up -d --no-deps --force-recreate --wait --wait-timeout "$timeout" "$service"; }
record() {
  printf '%s %s %s %s -> %s %s\n' "$(date -u +%FT%TZ)" "$project" "$service" "${prev:-none}" "$tag" "$1" \
    >>"$log" 2>/dev/null || say "could not append to $log"
}

# One deploy per project at a time. The lock goes when the process does, so a crash leaves none.
exec 9>"/tmp/deploy-$project.lock"
flock -n 9 || { say "another deploy of $project is running"; exit 1; }

# Preflight. Nothing changes until every check passes.
command -v docker >/dev/null || { say "docker not found"; exit 1; }
[[ -f $file ]] || { say "no $file in $PWD"; exit 1; }
image=$(IMAGE_TAG=$tag compose config --images "$service")
docker image inspect "$image" >/dev/null 2>&1 || { say "image $image is not on this host"; exit 1; }

# The rollback point, read before anything is replaced.
cid=$(compose ps -q "$service" 2>/dev/null || true)
if [[ -n $cid ]]; then
  running=$(docker inspect --format '{{.Config.Image}}' "$cid")
  prev=${running##*:}
fi
say "project=$project service=$service from=${prev:-none} to=$tag"

if [[ $dry == --dry-run ]]; then
  say "dry run, would run: IMAGE_TAG=$tag docker compose -p $project -f $file up -d --no-deps --force-recreate --wait --wait-timeout $timeout $service"
  exit 0
fi

if up "$tag"; then
  cid=$(compose ps -q "$service")
  if [[ -z $(docker inspect --format '{{if .State.Health}}yes{{end}}' "$cid") ]]; then
    say "warning: $service has no healthcheck, so the gate only proved it started"
  fi
  record healthy
  say "healthy on $tag"
  exit 0
fi

say "unhealthy on $tag"
compose logs --tail 50 "$service" >&2 || true
if [[ -z $prev || $prev == "$tag" ]]; then
  record "unhealthy, no rollback point"
  say "no rollback point: $service stays on $tag, unhealthy"
  exit 1
fi
if up "$prev"; then
  record "unhealthy, rolled back to $prev"
  say "rolled back to $prev"
  exit 3
fi
record "unhealthy, rollback to $prev failed"
say "ROLLBACK FAILED: $project has no healthy $service"
exit 4
```

- **`HEALTH_TIMEOUT` must be longer than `start_period + retries x interval`** of the service's
  healthcheck. For a 40s start period, 3 retries and a 30s interval that is 40 + 3 x 30 = 130
  seconds, so the default of 180 fits.
- **Needs a Compose v2 whose `docker compose up --help` lists `--wait-timeout`.** Check on the
  host before the first use.
- **A service with no healthcheck passes `--wait` as soon as it starts.** The script warns
  about it rather than failing. Add the healthcheck first (`health.md`).
- **`DEPLOY_LOG`** gets one line per deploy with the time, project, service, from, to and
  result. The ticket that adds the script decides the path, usually beside the env files on the
  host (`/opt/<app>/env/`).
- **Jenkins calls it** as described in `jenkins.md`, rule 5.

## Zero downtime on one host

The deploy script accepts a few seconds of downtime per deploy (`docker.md`). Removing that
needs a reverse proxy (Caddy, nginx or Traefik) in front of two copies of the service, blue and
green. Start the new copy, gate it, switch the proxy, then stop the old one. That is a design
change, so it goes through `brainstorm` rather than a single Author ticket.

## Startup after a reboot

All read tier:

```bash
systemctl is-enabled docker                                             # expect: enabled
docker inspect --format '{{.Name}} {{.HostConfig.RestartPolicy.Name}}' $(docker ps -aq)
```

- **`unless-stopped` and `always` differ after a reboot** (`docker.md`, compose rule 3).
- **An external network survives a reboot**, because the daemon persists
  user-defined networks.
- **The env files under `/opt/<app>/env/` exist only on the host**, not in any repo. If the host
  is rebuilt, they are gone. Where a copy is kept is the user's decision, and a human step.

A process that is not a container gets a systemd unit, not cron `@reboot` or `rc.local`:

```ini
[Unit]
Description=<what it is>
Wants=network-online.target
After=network-online.target docker.service

[Service]
Type=simple
User=<non-root user>
WorkingDirectory=/opt/<app>
EnvironmentFile=/opt/<app>/.env
ExecStart=/opt/<app>/bin/<start command>
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Add `Requires=docker.service` when the process needs Docker. systemd reads a `#` comment only on
a line of its own. A comment after a value becomes part of the value.

- **Validate** with `systemd-analyze verify <unit file>`.
- **Install** with `sudo systemctl daemon-reload && sudo systemctl enable --now <unit>`. Prod
  tier on the deploy host.
- **Check** with `systemctl status <unit> --no-pager` and `journalctl -u <unit> -n 50 --no-pager`.
- **Periodic jobs get a `.timer` unit with `OnCalendar=`, not cron.** `systemctl list-timers`
  shows the last and next run, and the journal keeps the output.

## Local setup scripts

- **The local stack is `docker compose -f docker-compose.local.yml up -d --wait`.** Scripts
  around it do only what compose cannot: check the tools, copy `.env.example` to `.env` with
  `cp -n` so an existing `.env` is never overwritten, and seed data.
- **`docker-entrypoint-initdb.d` scripts run only when the data volume is empty.** A changed
  init script does nothing to an existing volume. Rerunning it means
  `docker compose -f docker-compose.local.yml down -v`, which deletes local data, so say that
  before running it.
- **`.env.example` lists every variable the code reads.** Check it against the code; it drifts.

## Migrations inside a deploy

- **Rolling back the image does not roll back the schema.** After a migration drops or renames a
  column, the old code no longer runs against it, and the rollback breaks.
- **Expand and contract.** Add the new shape, deploy code that works with both shapes, backfill,
  switch reads, then drop the old shape in a later release.
- **Every gate block for a deploy says** whether it runs a migration and whether that migration
  can be undone.
- **How the backend applies migrations on `main`** is often not in the deploy files.
  Find out before the first Operate deploy that carries one.

## Validate (Author mode)

1. `bash -n <script>` and `shellcheck -x <script>`, plus `shfmt -d` when installed. Without
   shellcheck here, run it on the host or report the script as not verifiable here.
2. `--dry-run` against the development stack.
3. Run it twice on development. The second run changes nothing but the log line. Idempotency
   gets tested, not claimed.
4. Force a failure on development to prove the rollback. Tag an image that exits at once, for
   example `docker tag busybox:1.36 <app>:development-broken`. Deploy that tag, expect exit
   code 3 and the previous tag running, then remove the broken tag.
5. For systemd units, `systemd-analyze verify`.
