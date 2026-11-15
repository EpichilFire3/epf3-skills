# Docker: Dockerfiles, compose stacks and images

Read by `devops` for any Dockerfile, compose file or image work. Rules are split into blocking
(fix them in any change that touches the file, or file them) and advisory (fix them when the
change is already there). The rule list is condensed from the `docker` skill in
anmolnagpal/devops-skills (MIT) and akin-ozer's `dockerfile-validator` (Apache-2.0), then fitted
to the default deploy path (`SKILL.md`).

## What to check first

Read the repo's Dockerfiles and compose files against the rules below. The patterns these stacks
usually show:

- **A Node backend** (applies when the repo has a Node service; otherwise skip). Expect
  `node:<major>-alpine`, a builder plus a production stage and exec-form `CMD`. Check for a `USER`
  line (without one it runs as root), `npm install --legacy-peer-deps` where `npm ci` belongs, and
  where the healthcheck lives: compose or the image.
- **A Next.js frontend** (applies when the repo is a Next.js app; otherwise skip). Expect a
  non-root `nextjs` user and several stages. When the pipeline copies the environment's env file
  to `.env.local` before `docker build`, that file is in the build context and the builder stage:
  Next.js inlines `NEXT_PUBLIC_*` values at build time, which explains why, and any other
  variable in that file does not belong there.
- **A Vite or other static frontend** (applies when the repo builds static assets; otherwise
  skip). Expect the build served by a pinned `nginx:<version>-alpine` that proxies `/api`.
- **Deploy compose files.** Expect `image: <app>:${IMAGE_TAG}`, a fixed `container_name` per
  branch, `restart: always`, and an external network shared by the stacks. A backend reads its
  env file from the host (`/opt/<app>/env/${BRANCH}.env`); a frontend may read an optional `.env`
  beside the file. Check which services have a healthcheck and whether a `version:` key is left.
- **A local compose file** (`docker-compose.local.yml`) for databases and object storage, with
  `depends_on: condition: service_healthy`. That is the right pattern. `:latest` is acceptable
  there, for local only.
- **Images.** Tagged `<branch>-<BUILD_NUMBER>`, built on the Jenkins host, never pushed. Unless
  something prunes them, every build leaves an image. That is why rollback is cheap, since the
  previous build's image is still on the host. It is also why the disk fills.

## Hazards to look for

- **A build or clean script that removes every container and image matching the app's name**
  before it builds. On the deploy host that stops every environment and deletes every rollback
  image. Never run it there. Report it as Noticed (`manage-tickets`, Discovered work).
- **No log rotation.** The default `json-file` driver keeps every line forever under
  `/var/lib/docker/containers/`.
- **Every deploy has downtime.** A fixed `container_name` with `--force-recreate` stops the old
  container before the new one starts. The gap lasts as long as the app takes to boot.
  Zero-downtime on one host needs two containers behind a proxy (see `lifecycle.md`).

## Where commands run

Docker runs on the deploy host. Without a local docker CLI, every command is
`ssh "$DEPLOY_HOST" '<command>'`. Single quotes, so `$` and `{{ }}` reach the remote shell
untouched. With the docker CLI installed here, a context does the same:
`docker context create deploy --docker host=ssh://<user>@<host>`, then `--context deploy`.

**A compose project is addressed by `-p <project>`, always.** Without it, compose acts on the
project named after the current directory. That is the wrong stack, or none at all. For `ps`,
`logs`, `stop`, `restart` and `down`, `-p` alone is enough, because compose finds the containers
by label. `up` also needs the file. The file that deployed a running container is recorded on
the container:

```bash
docker inspect --format '{{ index .Config.Labels "com.docker.compose.project.config_files" }}' <app>-main
```

## Read

```bash
docker compose ls                                            # every project, status, config file
docker compose -p <app>-main ps
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.RunningFor}}'
docker inspect --format '{{.Name}} {{.Config.Image}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} restarts={{.RestartCount}} oom={{.State.OOMKilled}} exit={{.State.ExitCode}}' <app>-main
docker logs --since 30m --tail 200 <app>-main
docker image ls <app> --format '{{.Tag}}\t{{.CreatedSince}}\t{{.Size}}'
docker system df
docker compose -p <app>-main -f <file> config --services    # also --images, --volumes
```

**Never run `docker inspect` without `--format`, and never run `docker compose config` bare.**
Both print the resolved environment, env files included, which means the secrets. When you need
the resolved structure, filter it:
`docker compose -f <file> config | grep -viE 'password|secret|token|key|dsn|url='`.

## Diagnose a container

ps, then state, then logs, then exec. From anmolnagpal's troubleshooting tree, shortened.

| Symptom | Look at | Usual cause |
| --- | --- | --- |
| Exited, code 0 | `CMD` | the process finished. It needs a foreground process |
| Exited, code 1 | logs | the app failed at startup: missing env var, bad config, unreachable DB |
| Exited, code 137 | `{{.State.OOMKilled}}` | out of memory if true, otherwise a SIGKILL after the stop timeout |
| Exited, code 143 | events | SIGTERM, a normal stop |
| `exec format error` | image platform | built for arm64 and run on amd64, or the reverse |
| Up but `unhealthy` | `health.md` | the check itself fails, or the app is up but a dependency is not |
| Restarting in a loop | `restarts=` and logs | a crash at boot, repeated by `restart: always` |
| Port not reachable from host | `docker port <c>` | the app binds 127.0.0.1 inside the container instead of 0.0.0.0 |
| `address already in use` | `docker ps --filter publish=<port>` | another environment's container holds the port |
| `network <network> ... not found` | `docker network ls` | the external network was never created on this host |
| Service name does not resolve | `docker network inspect <net>` | the two containers are not on the same network |

## Rules for Dockerfiles

Blocking:

1. **The runtime stage runs as a non-root user.** Root in the container turns any app bug into
   root on a shared host. Official Node images ship a `node` user.
2. **The base image is pinned** to an exact version, or to a digest. `:latest` or no tag means
   the next build silently gets a different OS.
3. **No secret in a layer.** Not in `ARG`, `ENV`, or a copied file that reaches the final image.
   Build-time secrets use `RUN --mount=type=secret`. Runtime secrets come from the environment.
4. **No `ADD` with a remote URL.** `curl` plus a checksum in a `RUN` instead.

Advisory:

5. **`npm ci` from the lockfile** instead of `npm install`, so the image has the versions the
   lockfile says. Keep `--legacy-peer-deps` where the repo needs it, with a comment saying why.
6. **Dependency manifests are copied and installed before `COPY . .`**, so a code change does
   not reinstall every package.
7. **Multi-stage.** The runtime stage copies artifacts and production dependencies only.
8. **Exec-form `CMD`**, and the app handles SIGTERM. NestJS needs `app.enableShutdownHooks()`.
   Without it, `--force-recreate` cuts off requests in flight when the stop timeout (10s) runs
   out.
9. **One healthcheck, in one place**: the image or the compose file, not both. It probes the same
   path the deploy gate uses (`health.md`).
10. **`.dockerignore`** excludes `.git`, `node_modules`, `.env*`, build output and test output.
11. **Package caches are cleaned in the same `RUN`** that created them.
12. **OCI labels name the commit**: `ARG GIT_SHA` plus
    `LABEL org.opencontainers.image.revision=$GIT_SHA`, built with
    `--build-arg GIT_SHA=$GIT_COMMIT` in Jenkins. After that, `docker inspect` answers which
    commit is running. Without it, only a build number answers it.

## Rules for compose files

1. **No `version:` key.** Compose v2 ignores it and warns.
2. **`depends_on` waits on `condition: service_healthy`**, not on the container starting.
3. **A restart policy on every long-running service.** `unless-stopped` keeps a container that
   was stopped by hand stopped after a reboot. `always` does not. Neither one restarts an
   unhealthy container (`health.md`).
4. **No `privileged: true` and no `network_mode: host`** without a comment giving the reason.
5. **Secrets come from an `env_file` outside the repo.** Inline credentials are allowed only in
   `*.local.yml` files and must never be reused anywhere else.
6. **Log rotation on every service**:
   `logging: { driver: json-file, options: { max-size: "10m", max-file: "3" } }`.
7. **A memory limit when environments share a host**: `deploy.resources.limits.memory`. Compose
   v2 enforces it without Swarm. Otherwise one leak takes down all three environments.
8. **The project name is the unit of isolation.** Each environment gets its own `-p`, its own
   ports and its own env file. Two projects must never share a `container_name`.

## Images

- **Deploy by an immutable tag**, never `latest`. Never reuse a tag for a different build,
  because rollback depends on a tag meaning one build forever.
- **Rollback point.** Before any deploy, read the running tag:
  `docker inspect --format '{{.Config.Image}}' <container>`.
- **Retention.** Keep the newest five images per branch. The candidates for removal:

  ```bash
  docker image ls <app> --format '{{.Tag}}' | grep '^main-' | sort -t- -k2,2n -r | tail -n +6
  ```

  Removing them is prod tier, since each one is a rollback point, and the tag list goes in the
  gate block. Never remove the image a container is running. `docker image prune` (dangling
  images only) and `docker builder prune --filter until=168h` are shared tier.
  `docker image prune -a` on the deploy host removes every rollback image at once, so it never
  runs there.
- **Registry.** None by default. If one is added, GHCR fits, since `gh` is already the interface. Push
  commit-SHA tags, deploy by pulling, and log in with
  `gh auth token | docker login ghcr.io -u <user> --password-stdin`.

## Deploy, update and roll back one compose service

What Jenkins runs, done by hand, with the health wait it lacks. Shared tier on `development`,
prod on `main`:

```bash
IMAGE_TAG=main-<build> BRANCH=main <APP>_PORT=<port> \
  docker compose -p <app>-main -f <file> up -d --no-deps --force-recreate \
  --wait --wait-timeout 180 <service>
```

A rollback is the same command with the previous tag. `--wait` returns non-zero when the service
ends unhealthy or exits. For a service with no healthcheck, `--wait` only waits for the container
to start, which proves little. `lifecycle.md` has the script version with the automatic rollback.

## Validate (Author mode)

1. `docker build --check .` runs BuildKit's build checks without building (Buildx 0.15 and
   later).
2. `hadolint Dockerfile`, or `docker run --rm -i hadolint/hadolint < Dockerfile`.
3. `docker compose -f <file> config --quiet` checks syntax and interpolation and prints nothing.
   Set the variables the file uses first. For the default deploy files those are `IMAGE_TAG`,
   `BRANCH` and the port, and the env file path has to exist.
4. A real build, tagged `<name>:check`, then its run and healthcheck on the dev stack.
5. `trivy image --severity HIGH,CRITICAL <image>` when trivy is installed.

Without docker on this machine, steps 1, 3 and 4 run on the deploy host or are reported as not
verifiable here.

## Common findings, each its own ticket

1. A backend Dockerfile running as root, on `npm install`, or with no revision label.
2. A frontend with no health route and no compose healthcheck.
3. Deploy compose files with no log rotation, no memory limits, or a `version:` key.
4. A Jenkinsfile that deploys without the health-gated script in `lifecycle.md`.
5. No image retention on the Jenkins host.
6. A build script whose cleanup matches more than the containers it started.
