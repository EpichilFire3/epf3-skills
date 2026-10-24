# Health checks and monitoring

Read by `devops` for healthchecks, probes, health endpoints, the deploy gate, snapshots and
monitoring. The snapshot's shape comes from kstack's `/cluster-status` (kubetail-org/kstack): fetch
everything once, aggregate, rank the issues. The alerting rules draw on anmolnagpal's `incident`
skill and Jeffallan's `sre-engineer`.

## What to check first

- **The health route.** Find it (`grep -rn "health" src/ app/ --include=*.ts --include=*.py`) and
  read what it returns and what it checks. A route that checks nothing is a liveness check.
- **Other `*/health` routes** (a schema or file check, say): note what each one proves.
- **The compose healthcheck**: which path it probes, with which tool, and its `interval`,
  `timeout`, `retries` and `start_period`. With busybox `wget` every 30s, a 10s timeout, 3 retries
  and a 40s start period, a backend that never answers turns `unhealthy` after about
  40 + 3 x 30 = 130 seconds.
- **A readiness check**: whether anything says the API can reach its database and object store.
- **Graceful shutdown** (applies when the backend is NestJS; otherwise check the framework's
  equivalent): whether `main.ts` calls `app.enableShutdownHooks()`. Without it a stop kills
  requests in flight.
- **The frontend**: whether it has a health route and a healthcheck.
- **Public hostnames**: the backend's CORS list usually names them. Which environment each one
  serves is often not in the repo; ask before probing one.
- **What watches**: an uptime check, an alert, metrics. Under plain Docker, `unhealthy` triggers
  nothing.

## Three questions, three checks

| Check | Answers | Calls | When it fails |
| --- | --- | --- | --- |
| liveness, `/health` | is the process alive and answering | nothing outside the process | Kubernetes restarts it. Docker does nothing unless something reads the status |
| readiness, `/ready` | can it serve requests right now | each dependency, with a short timeout: `SELECT 1`, a bucket HEAD | stop sending it traffic, and fail the deploy gate |
| startup | has it finished booting | the liveness path | the orchestrator waits. Docker's `start_period` plays this role |

Rules for health endpoints:

1. **Liveness never calls a dependency.** If the database going down fails liveness, every
   instance restarts at once and keeps restarting.
2. **Readiness answers 503 and names the dependency that failed.** Only the name: no connection
   string, and no error text that leaks a host or a credential.
3. **Both are cheap.** They run every few seconds, forever. Cap each dependency check at 2
   seconds, and keep the total under the probe timeout.
4. **The body includes the version or commit**, so the deploy gate can confirm the new build is
   the one answering.
5. **No auth, but not public either.** Keep them on an internal port or path. When one has to be
   public, it returns status and version and nothing else.
6. **Stock libraries.** NestJS has `@nestjs/terminus`. For Drizzle, a custom indicator that runs
   `SELECT 1`. FastAPI needs a plain route.

## Healthchecks under Docker

- **The probe tool must exist in the image.** `node:*-alpine` has busybox `wget` but no `curl`.
  Distroless images have neither, so use node itself:
  `node -e "fetch('http://127.0.0.1:8000/health').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"`.
- **Probe `127.0.0.1`, not `localhost`.** In Alpine, `localhost` can resolve to `::1` first. An
  app bound to IPv4 only then fails the check while serving fine.
- **Timing.** `start_period` is longer than the slowest boot. `interval` is 10 to 30 seconds,
  `timeout` is below `interval`, and `retries` is 3. Any wait on health, `--wait-timeout`
  included, must be longer than `start_period + retries x interval`.
- **`unhealthy` does nothing on its own.** `restart:` acts only when the process exits, and a
  single host has no load balancer to shift traffic. Only a consumer acts on the status:
  `depends_on: condition: service_healthy`, `compose up --wait`, the deploy script, or a
  watcher. A healthcheck that nothing reads is decoration.

## Is it healthy now

On the deploy host (`ssh "$DEPLOY_HOST" '...'`):

```bash
docker inspect --format '{{.Name}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} restarts={{.RestartCount}} started={{.State.StartedAt}}' <app>-main
docker inspect --format '{{range .State.Health.Log}}{{.End}} exit={{.ExitCode}} {{.Output}}{{end}}' <app>-main
curl -sS -o /dev/null -w '%{http_code} %{time_total}s\n' --max-time 5 http://127.0.0.1:<port>/health
```

The second command prints the last few probe results with their output, which is usually the
fastest way to see why a check fails.

## The deploy health gate

A deploy counts as healthy when all four of these hold after the deploy command returns:

1. **Status is `healthy`.** A service with no healthcheck can reach only `running`, and the
   report then says the gate was weak.
2. **HTTP 2xx** from the service's port on the host, and from its public URL when it has one.
   Only 2xx: on a health path, a 3xx is a redirect to a login page or a proxy error page.
3. **The version in the body matches the deploy**, when the endpoint reports one that changes
   per build.
4. **The restart count has not moved 60 seconds after checks 1 to 3 pass.** A container that
   crashes 45 seconds after boot passes a gate that only looks once.

The wait is bounded by `--wait-timeout` or an equivalent limit. A gate never waits open-ended.

## Snapshot (Observe mode)

One pass over a Docker host, every command read tier:

```bash
ssh "$DEPLOY_HOST" 'uptime; free -m; df -h / /var/lib/docker 2>/dev/null'
ssh "$DEPLOY_HOST" 'docker system df; docker compose ls'
ssh "$DEPLOY_HOST" 'docker inspect --format "{{.Name}} {{.Config.Image}} {{.State.Status}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} restarts={{.RestartCount}} oom={{.State.OOMKilled}} since={{.State.StartedAt}}" $(docker ps -aq)'
ssh "$DEPLOY_HOST" 'for p in <backend ports>; do printf "be %s " $p; curl -sS -o /dev/null -w "%{http_code} %{time_total}s\n" --max-time 5 http://127.0.0.1:$p/health || echo down; done'
ssh "$DEPLOY_HOST" 'for p in <frontend ports>; do printf "fe %s " $p; curl -sS -o /dev/null -w "%{http_code} %{time_total}s\n" --max-time 5 http://127.0.0.1:$p/ || echo down; done'
ssh "$DEPLOY_HOST" 'docker events --since 24h --until now --filter event=die --filter event=oom --format "{{.Time}} {{.Actor.Attributes.name}} {{.Action}}" | tail -30'
ssh "$DEPLOY_HOST" 'sudo -n du -sh /var/lib/docker/containers/*/*-json.log 2>/dev/null | sort -h | tail -5'
```

The ports are one per environment (`development`, `main`). A frontend with no health
route is probed on `/`. The daemon keeps only a limited
number of recent events, so an empty event list does not prove nothing happened. Empty output
from the last command means no passwordless sudo, not small logs.

Report it in this shape:

```
HEALTH <host>  <utc time>
  Host      disk / <n>%, /var/lib/docker <n>%, mem <used>/<total> MB, load <1m>
  Docker    <version>, <n> running, <n> exited, images <size>, build cache <size>
  Stacks
    <project>   <image>:<tag>   <health>   up <age>   restarts <n>   :<port> <code> <time>s
  Issues, worst first
    1. <issue>. <evidence command>
```

Rank the issues in this order, and within each rank put `main` first, then
`development`:

1. A container exited, or its port refuses connections.
2. `unhealthy`.
3. Restarts in the last 24 hours, or an OOM kill.
4. Disk above 85% on `/` or `/var/lib/docker`.
5. A service with no healthcheck.
6. A container log over 1 GB.
7. More than ten images kept for one branch.

## Watching continuously

When nothing watches yet, in rising order of cost, and each one is the user's decision and its own
Author ticket:

1. **An external uptime check** on each public URL, run from outside the host. It is the only
   check that notices when the host itself is down. Uptime Kuma hosted somewhere else, or any
   hosted pinger.
2. **A systemd timer on the host** that runs the container query every few minutes and sends a
   notification when a status changes. Cheap, but it goes down with the host.
3. **An `autoheal` container** that restarts unhealthy containers. A restart hides the bug that
   caused it, so use it only with an alert beside it.
4. **Prometheus with node-exporter and cAdvisor, plus Alertmanager and Grafana.** Worth the cost
   past one host.

Alerts that page the user:

- Alert on what users feel: health down for two minutes, the 5xx rate, p95 latency. Not on
  causes like CPU at 80%.
- Every alert names a runbook, one the user can follow at 03:00 without remembering how the
  service was built.
- An alert nobody acts on gets deleted.

**Scheduled agents observe and never operate.** A `/loop` or a scheduled agent may run the
snapshot and report on it. It never runs anything Operate does: prod tier needs a yes in the
turn, and the user is not there to give one.

## Kubernetes mapping

| Docker | Kubernetes |
| --- | --- |
| `HEALTHCHECK`, or a compose `healthcheck` | `livenessProbe`. Docker has no readiness equivalent: `readinessProbe` |
| `start_period` | `startupProbe` |
| `compose up --wait` | `kubectl rollout status` |
| `unhealthy`, and nothing happens | a failed liveness probe restarts the pod. A failed readiness probe takes it out of the Service |

## Validate (Author mode)

1. Run the healthcheck command by hand inside the container:
   `docker exec <c> wget -qO- http://127.0.0.1:8000/health`.
2. Once `start_period` has passed, confirm the status reaches `healthy`:
   `docker inspect --format '{{.State.Health.Status}}' <c>`.
3. Stop a dependency on the development stack and confirm readiness fails while liveness holds.

## Common findings, each its own ticket

1. A backend with no `/ready` checking its database and object store. Keep `/health` as it is.
2. A NestJS backend with no `app.enableShutdownHooks()`.
3. A frontend with no health route (Next.js: `/api/health` returning status and version) and no
   compose healthcheck on it.
4. A deploy that does not go through the health-gated script in `lifecycle.md`.
5. No external uptime check on the public URLs.
