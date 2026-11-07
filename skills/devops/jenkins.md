# Jenkins

Read by `devops` for Jenkinsfiles, builds, jobs and failed pipelines. The Jenkinsfile rules
draw on akin-ozer's `jenkinsfile-validator` (Apache-2.0) and BagelHole's `jenkins` skill (MIT).
The driving order draws on avivsinai/jenkins-cli (MIT).

## What to expect

The default pipeline (`SKILL.md`, Read the repo first). When the repo's Jenkinsfile differs, read
it and go by it.

- **One declarative Jenkinsfile per repo.** `agent any`, `pollSCM('H/2 * * * *')`, and a
  `BRANCH` parameter for manual runs.
- **Stages.** Setup Variables allows only `development`, `stage` and `main`, and aborts any other
  branch. It sets `IMAGE_TAG=<branch>-<BUILD_NUMBER>` and the host port. An app that needs an env
  file at build time then injects it from one file credential per branch
  (`<app>_dev_env`, `<app>_stage_env`, `<app>_prod_env`). Then Build Docker Image, then Deploy
  Container, which runs `docker compose ... up -d --force-recreate`.
- **Gaps to check for.** No lint, typecheck or test stage. No wait for health, so an unhealthy
  container still counts as a successful build. No rollback. A `post` that only echoes to the
  console. Each one found is a finding against the rules below.
- **Not in the repo**: the controller URL and the job names. Find them with the job list below.

## How to drive Jenkins

In this order:

1. **`jk`** (avivsinai/jenkins-cli), when installed. It is a single Go binary with `gh`-style
   commands and JSON output, and it ships its own skill. Check with `command -v jk`.
2. **The REST API with `curl` and an API token.** Always available, and written out below.
3. **`jenkins-cli.jar`.** Needs Java; only when `java` is present.

No wrapper script. The commands are written out in full each time.

**Auth.** `JENKINS_URL`, `JENKINS_USER` and `JENKINS_TOKEN` come from the environment. The token
comes from `<JENKINS_URL>/me/configure`. Since Jenkins 2.96, requests authenticated with an API
token need no CSRF crumb.

**Job paths.** `/job/<name>`. Folders nest as `/job/<folder>/job/<name>`. A multibranch branch is
`/job/<multibranch>/job/<branch>`, with a `/` in the branch name encoded as `%252F`.

## Read

```bash
# Jobs on the controller
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" "$JENKINS_URL/api/json?tree=jobs[name,url,color]"

# The last ten builds of a job
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" \
  "$JENKINS_URL/job/<job>/api/json?tree=builds[number,result,building,timestamp,duration]{0,10}"

# One build: result, parameters, and the commit it built
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" \
  "$JENKINS_URL/job/<job>/<n>/api/json?tree=number,result,building,duration,actions[parameters[name,value],lastBuiltRevision[SHA1]]"

# Stages and their status (needs the Pipeline Stage View plugin)
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" "$JENKINS_URL/job/<job>/<n>/wfapi/describe"

# The console: search it, never paste it whole
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" "$JENKINS_URL/job/<job>/<n>/consoleText" \
  | grep -n -iE 'error|fail|exception|denied|not found' | head -40

# The queue, and why each item waits
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" "$JENKINS_URL/queue/api/json?tree=items[id,task[name],why,inQueueSince]"

# Lint a declarative Jenkinsfile on the controller. It changes nothing.
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" -X POST -F "jenkinsfile=<Jenkinsfile" \
  "$JENKINS_URL/pipeline-model-converter/validate"
```

To follow a running build, poll the one-build query until `building` is false, then read the
console. Use a background command, not a `sleep` loop in the foreground.
`/logText/progressiveText?start=<offset>` returns the console from an offset. The `X-Text-Size`
header gives the next offset, and `X-More-Data: true` means the build is still running.

Keep responses small with `tree=`. Without `jq`, parse them with
`python3 -c 'import json,sys; ...'`.

## Write

The tier follows the branch the build deploys: `development` is shared, and `main` is prod. A production (`main`) build runs only on the user's yes to its gate block.

```bash
# Trigger. The Location header is the queue item.
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" -X POST -o /dev/null -D - \
  "$JENKINS_URL/job/<job>/buildWithParameters?BRANCH=development" | grep -i '^location:'

# The build number, once the queue item has left the queue
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" "<queue item URL>api/json?tree=executable[number,url],cancelled,why"

# Stop a running build
curl -fsS -u "$JENKINS_USER:$JENKINS_TOKEN" -X POST "$JENKINS_URL/job/<job>/<n>/stop"
```

- **Stopping a build during Deploy Container** can leave the environment with no container
  running, because `--force-recreate` removes the old one first. Check the stack afterwards.
- **Rebuilding an older build deploys old code.** On `main` that is a rollback, so it
  gets a gate block. Redeploying the previous image through `lifecycle.md` is faster, and it does
  not rebuild.
- **Job configuration** (`config.xml`) is prod tier every time. Prefer a change to the
  Jenkinsfile in the repo, which gets reviewed.
- **Credentials are human steps.** Create and rotate them in the UI. Never read a credential
  value through the API.

## What a build result means

SUCCESS means the image built and `compose up -d` returned. It says nothing about health. After
every deploy build, the health gate in `health.md` runs against the environment's port on the
host before the deploy is reported as done.

## Rules for Jenkinsfiles (Author mode)

1. **Declarative.** Scripted Groovy only inside `script {}`, and only for what declarative
   cannot say.
2. **Options on every pipeline**: `timeout(time: 30, unit: 'MINUTES')`,
   `disableConcurrentBuilds()`, `buildDiscarder(logRotator(numToKeepStr: '30'))`.
   `disableConcurrentBuilds` matters here, because two polls close together can run
   `compose up` on the same project at once.
3. **Secrets through `withCredentials` or `credentials()`, inside single-quoted `sh`.**
   `sh 'cp $ENV_FILE .env.local'` lets the shell expand the variable. `sh "... ${ENV_FILE}"`
   makes Groovy interpolate the secret into the command line, where it shows up in process
   listings. Jenkins warns about this. Groovy
   interpolation of values that are not secret, like `IMAGE_TAG`, is fine.
4. **Fail fast, in order**: lint, typecheck, unit tests, image build, deploy, health gate. The
   first three need a working command in the repo. Add the stages that have one, and report the
   ones that do not.
5. **The deploy stage calls the committed script** from `lifecycle.md`, so Jenkins, the user and
   this skill all deploy and roll back the same way. Example:
   `sh "SERVICE=<service> ./scripts/deploy.sh <app>-${env.BRANCH} <app> ${IMAGE_TAG}"`.
   Exit code 3 (rolled back) and 4 (rollback failed) both fail the build.
6. **Tag images with the commit** as well as the build number:
   `env.IMAGE_TAG = "${branchName}-${BUILD_NUMBER}-${env.GIT_COMMIT.take(7)}"`, and pass
   `--build-arg GIT_SHA=${env.GIT_COMMIT}` for the OCI label in `docker.md`.
7. **A failure notifies a place the user reads.** An `echo` in `post` notifies nobody. Which
   channel (Slack, email) and whether its plugin is installed is the user's decision.
8. **Webhooks over polling**, when GitHub can reach the controller: the `githubPush()` trigger
   plus a repo webhook. It is immediate, and it stops 720 SCM polls a day per job. Setting up
   the webhook and the network path is a human step.

## Validate (Author mode)

1. The linter endpoint above, against the real controller.
2. Read the changed stages against rules 1 to 8.
3. After the merge into `development`, the `development` build is the real test. Watch it, then run the health
   gate. That is Operate's job, not Author's.

When the controller is unreachable from here, report the Jenkinsfile as not verifiable here.

## Diagnose a failed build

1. The result, and the stage that failed (`wfapi/describe`, or the console grep).
2. Match it against what these pipelines usually hit:

| Console says | Cause | Fix |
| --- | --- | --- |
| `Branch '<x>' is not allowed` | a build for a branch that is not deployed. ABORTED by design | none |
| `docker build` fails | a Dockerfile or dependency problem | reproduce with the same tag on the host, then Author |
| `network <network> declared as external, but could not be found` | the network is missing on the host | `docker network create <network>`, once, shared tier |
| `port is already allocated` | another container holds the port | `docker ps --filter publish=<port>` |
| `No credentials mapped for branch` | a new branch was added to the allowlist without its credential | a human step: create the credential |
| a timeout with no error | the build is waiting on the queue or an executor | the queue query above |
