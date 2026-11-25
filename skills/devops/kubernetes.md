# Kubernetes

Read by `devops` for manifests, Helm, Kustomize and kubectl. It applies when the repo has
manifests or a chart; otherwise skip it. This file is the operating discipline for that case. The workflow comes from
KubeShark (LukasNiessen/kubernetes-skill, MIT). The read-first rule and the list of disruptive
commands come from akin-ozer's `k8s-debug` (Apache-2.0).

KubeShark has twenty reference files organised by failure mode, and they go deeper on manifest
patterns than this file. When a cluster arrives, installing it next to this skill is cheaper
than copying it in. Read it before installing, as with any third-party skill.

## Capture the context first

Record these in the ledger before writing or applying anything. When one is unknown, write the
assumption down.

- `kubectl config current-context` and `kubectl version`. The server version decides which
  `apiVersion`s exist.
- The namespace, and whether it is production. A namespace name is not proof: ask once and
  record the answer.
- The workload kind, and what owns it: raw YAML, Helm, Kustomize, or a GitOps controller. If
  Argo CD or Flux owns it, a `kubectl` change is reverted within minutes. Change git instead.
- The Pod Security Admission level:
  `kubectl get ns <ns> -o jsonpath='{.metadata.labels}'`.

**Pass `--context` and `-n` on every command.** The current context is a global setting that
another terminal can change between two commands.

## The six failure modes

From KubeShark. Pick the ones the change could trigger and check for those.

| Failure mode | What goes wrong | What prevents it |
| --- | --- | --- |
| Insecure defaults | root, privilege escalation, host paths | `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: [ALL]`, `seccompProfile.type: RuntimeDefault` |
| Resource starvation | OOMKilled pods, noisy neighbours, a node drain that takes every replica down | requests on every container, memory limit equal to the request, a PodDisruptionBudget when replicas > 1 |
| Network exposure | a LoadBalancer or NodePort where a ClusterIP fits, flat pod networking | ClusterIP by default, a default-deny NetworkPolicy, then explicit allows |
| Privilege sprawl | cluster-admin bindings, service account tokens mounted everywhere | a Role rather than a ClusterRole, `automountServiceAccountToken: false` |
| Fragile rollouts | mutable tags, a liveness probe that checks the database, surge settings that drop capacity | immutable tags, probes per `health.md`, `maxUnavailable: 0`, `revisionHistoryLimit` kept |
| API drift | removed `apiVersion`s, schema errors | `kubectl api-resources`, and `kubeconform` against the server version |

## Probes

Probe design is in `health.md`. The mapping here:

- `startupProbe` covers slow starts. Prefer it to a long `initialDelaySeconds`.
- `livenessProbe` checks that the process is alive and nothing else. A liveness probe that calls
  the database restarts every pod whenever the database blips, and the whole service goes down
  with it.
- `readinessProbe` checks that the pod can serve, dependencies included. Failing it takes the
  pod out of the Service without restarting it.

## Validate before apply

1. `kubeconform -strict -summary -kubernetes-version <server version> <files>`
2. `kubectl --context <c> -n <ns> apply --dry-run=server -f <file>`. Admission and schema, at
   the server.
3. `kubectl --context <c> -n <ns> diff -f <file>`. Exit code 1 means there is a diff, and above 1
   means an error. The diff goes in the gate block.
4. Helm: `helm lint`, `helm template <release> <chart> -f <values> | kubeconform -strict`, then
   `helm upgrade --install <release> <chart> -f <values> --dry-run=server`.
5. Cross-check by reading: the Service selector matches the pod labels, `targetPort` matches a
   `containerPort`, and the probe ports exist.

A prod namespace never gets an `apply` without the diff shown in a gate block.

## Tiers

| Tier | Commands |
| --- | --- |
| read | `get`, `describe`, `logs`, `events`, `top`, `diff`, `--dry-run=server`, `auth can-i`, `rollout status`, `rollout history` |
| shared (dev namespace) | `apply`, `rollout restart`, `scale`, deleting a pod a controller will recreate, a throwaway debug pod |
| prod | any of the shared commands in a prod namespace, `rollout undo`, `cordon`, `drain`, deleting anything no controller recreates, editing a ConfigMap or Secret in use, `helm upgrade`, `helm rollback` |
| never | `delete namespace`, deleting a PV or PVC that holds data, `--force --grace-period=0` on a StatefulSet pod, `kubectl edit` on a GitOps-managed resource, printing Secret data |

List a Secret's keys without their values:

```bash
kubectl --context <c> -n <ns> get secret <name> -o go-template='{{range $k, $v := .data}}{{$k}}{{"\n"}}{{end}}'
```

## Snapshot before a prod change

Into `.epf3/devops/`, not the repo, beside the ledgers and keeping the `before-<name>` name (a
snapshot is not a ledger):

```bash
kubectl --context <c> -n <ns> get deploy,rs,pod,svc -o wide
kubectl --context <c> -n <ns> rollout history deploy/<name>
kubectl --context <c> -n <ns> get deploy/<name> -o yaml > .epf3/devops/before-<name>.yaml
```

## Diagnose

Read-only, in this order: pods, then `describe`, then events, then logs from the previous run.

```bash
kubectl --context <c> -n <ns> get pods -o wide
kubectl --context <c> -n <ns> describe pod <pod>              # the Events section at the bottom
kubectl --context <c> -n <ns> get events --sort-by=.lastTimestamp | tail -40
kubectl --context <c> -n <ns> logs <pod> -c <container> --previous
```

| Symptom | Usual cause |
| --- | --- |
| `Pending` | `FailedScheduling` in the events: no node has the requested resources, a taint, an unbound PVC, a nodeSelector nothing matches |
| `ImagePullBackOff` | a wrong image name or tag, or a missing `imagePullSecrets` |
| `CrashLoopBackOff` | `logs --previous`. Exit code 137 with reason `OOMKilled` means the limit is too low or the app leaks |
| Running but not Ready | the readiness probe fails. `describe` shows the probe output |
| A Service with no endpoints | the selector does not match: `kubectl get endpointslices -l kubernetes.io/service-name=<svc>` |
| DNS | `kubectl run dnscheck -it --rm --restart=Never --image=busybox:1.36 -- nslookup <svc>.<ns>.svc.cluster.local`. This creates a pod, so it is shared tier |

## Roll out and roll back

- **The health gate** is `kubectl --context <c> -n <ns> rollout status deploy/<name> --timeout=180s`,
  which exits non-zero on failure or timeout.
- **Rollback** is `kubectl rollout undo deploy/<name> --to-revision=<r>`, using the revision
  recorded in the snapshot. For Helm: `helm history <release>`, then
  `helm rollback <release> <rev> --wait`.
- **A rollback does not undo a migration.** See `lifecycle.md`.
