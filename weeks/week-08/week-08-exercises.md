[← Week 8 - Probes, resources and scheduling](week-08-probes-resources-and-scheduling.md) | [My notes](week-08-notes.md)

# Week 08 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-08-probes-resources-and-scheduling.md). They assume the Blazor app runs as a Deployment (namespace `blazor`, app `blazor-app`) reachable through Ingress as in [week 7](../week-07/week-07-exercises.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Health endpoints and probes | 1 |
| 2 | Requests, limits and QoS: throttling vs OOMKill | 2 |
| 3 | HPA with metrics-server | 3 |
| 4 | Scheduling, PDB, cordon and drain | 4 |
| 5 | Graceful shutdown and a zero-failure rolling update | 5 |

## Exercise 1: Health endpoints and probes

**Task:**

1. Add health checks to the app: `/health/live` (no dependency checks) and `/health/ready` (checks tagged `ready`; for now only a trivial check, a database check comes in week 9). Make sure neither endpoint needs authentication or an HTTPS redirect.
2. Rebuild and push the image (multi-arch, as in week 5).
3. Add `startupProbe`, `livenessProbe` and `readinessProbe` to the Deployment, using `httpGet` on the container port.
4. Break each probe on purpose and watch what Kubernetes does: make readiness fail (the Pod stays Running but leaves the endpoints) and make liveness fail (the container restarts).

```csharp
builder.Services.AddHealthChecks()
    .AddCheck("self", () => HealthCheckResult.Healthy(), tags: new[] { "ready" });

app.MapHealthChecks("/health/live", new HealthCheckOptions { Predicate = _ => false });
app.MapHealthChecks("/health/ready", new HealthCheckOptions { Predicate = c => c.Tags.Contains("ready") });
```

```yaml
startupProbe:
  httpGet: { path: /health/live, port: 8080 }
  periodSeconds: 2
  failureThreshold: 30
livenessProbe:
  httpGet: { path: /health/live, port: 8080 }
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
readinessProbe:
  httpGet: { path: /health/ready, port: 8080 }
  periodSeconds: 5
  failureThreshold: 2
```

```bash
kubectl -n blazor describe pod -l app=blazor-app | grep -A3 -iE "probe|Events"
kubectl -n blazor get endpointslices
kubectl -n blazor get pods -w
```

**Done when:**

- Both endpoints return 200 when called through `kubectl port-forward` and the Pod is Ready.
- You have seen a readiness failure remove the Pod from the endpoints without a restart, and a liveness failure increase `RESTARTS`.
- Your notes say why liveness has no dependency checks.

**Hints:**

- To simulate failure without changing code, point a probe at a path that does not exist (404 counts as failure), or add a temporary toggle endpoint or environment variable.
- `AddCheck` with a lambda needs `using Microsoft.Extensions.Diagnostics.HealthChecks;`. Check the current ASP.NET Core health checks documentation for the exact types.
- If probes fail only after you enable HTTPS redirection, exclude the health paths or listen on a plain HTTP port.

**Stretch:** add a check for an external dependency (for example your database from week 9) to `/health/ready` only, and show that stopping the dependency flips readiness but never liveness.

## Exercise 2: Requests, limits and QoS: throttling vs OOMKill

**Task:**

1. Measure the app's idle and loaded usage with `kubectl top pod`.
2. Set requests and limits, and note the QoS class that results. Then change them so you get each of the three classes in turn (use a throwaway Deployment for BestEffort and Guaranteed).
3. Provoke **CPU throttling**: set a low CPU limit (for example `100m`) and generate load. Read the container's cgroup `cpu.stat` from the node and note `nr_throttled` growing.
4. Provoke an **OOMKill** with a throwaway Pod that allocates more memory than its limit, and read `Last State`, exit code and `memory.events`.

```bash
kubectl -n blazor top pod
kubectl -n blazor get pod -l app=blazor-app -o jsonpath='{.items[0].status.qosClass}{"\n"}'
kubectl describe node | sed -n '/Allocated resources/,/Events/p'
```

```yaml
resources:
  requests: { cpu: 100m, memory: 192Mi }
  limits:   { memory: 384Mi }
```

```bash
# OOM test Pod (the image must exist for arm64; stress-style images vary, so check first)
kubectl -n blazor run oomtest --image=busybox:stable --restart=Never \
  --overrides='{"spec":{"containers":[{"name":"oomtest","image":"busybox:stable","command":["sh","-c","head -c 400m /dev/zero | tail"],"resources":{"limits":{"memory":"64Mi"}}}]}}'
kubectl -n blazor get pod oomtest
kubectl -n blazor describe pod oomtest | grep -A6 "Last State\|State:"

# On the Pi, find the cgroup of a container and read the counters (path layout depends on the runtime)
sudo find /sys/fs/cgroup -name cpu.stat -path "*kubepods*" | head
sudo cat <path>/cpu.stat
sudo cat <path>/memory.events
```

**Done when:**

- You have the three QoS class names next to the exact `resources` that produced each.
- Your notes show `nr_throttled` (or `throttled_usec`) before and after load, and the OOMKill evidence (`OOMKilled`, exit code 137, `oom_kill` in `memory.events`).
- You explain why the first shows up as latency and the second as a restart.

**Hints:**

- Container cgroups live below a `kubepods` slice; `crictl` (bundled via `k3s crictl`) helps map a container ID to a path: `sudo k3s crictl ps` then `sudo find /sys/fs/cgroup -name "*<id>*"`.
- `kubectl top` needs metrics-server to be ready (bundled with k3s); give it a minute.
- `kubectl describe pod oomtest` shows `OOMKilled` under `Last State` or `State`; for a Pod with `restartPolicy: Never` it is in `State: Terminated`.
- `dd`-style memory tricks vary by image. If the `head | tail` trick does not trigger the kill on your system, use any small arm64-capable memory-stress image and verify with `docker buildx imagetools inspect <image>` first.

**Stretch:** run the Blazor app with a deliberately low memory limit and load it with several browser tabs; see whether the .NET GC adapts or the Pod is OOMKilled, and record the number at which it breaks.

## Exercise 3: HPA with metrics-server

**Task:**

1. Verify metrics-server works: `kubectl top nodes`.
2. Make sure the Deployment has CPU requests, then create an HPA (`autoscaling/v2`) targeting 60-70% average CPU, `minReplicas: 1`, `maxReplicas: 3`.
3. Generate load against the Ingress and watch the replica count grow, then stop the load and watch it shrink.
4. Note what limited the effect on a single Pi.

```bash
kubectl top nodes
kubectl -n blazor autoscale deployment blazor-app --cpu-percent=70 --min=1 --max=3 --dry-run=client -o yaml > hpa.yaml
kubectl -n blazor apply -f hpa.yaml
kubectl -n blazor get hpa -w

# load generator from WSL2 (adjust the URL; run in a second terminal)
while true; do curl -s -o /dev/null https://blazor.lab.example/; done
# or several in parallel
for i in 1 2 3 4; do (while true; do curl -s -o /dev/null https://blazor.lab.example/; done) & done
# stop with: kill $(jobs -p)
```

**Done when:**

- `kubectl get hpa` shows a numeric current utilization (not `<unknown>`), and replicas rise above 1 under load and return to 1 afterwards.
- `kubectl describe hpa` events show the scale decisions and your notes quote one.
- Your notes list at least two reasons scaling out a Blazor Server app on one Pi is limited.

**Hints:**

- Scale-down takes minutes by design (stabilization window); be patient or read `behavior` in the docs.
- If the HPA shows `<unknown>`, check requests, then `kubectl describe hpa` for the condition message.
- A `replicas:` field in your Deployment manifest will be reset on each `apply`; remove it once the HPA owns the count.
- Plain `curl` against a Blazor page mostly measures the initial HTML, not interactive circuits, so load may be low; if CPU never rises, lower the target percentage for the experiment.

**Stretch:** add an HPA `behavior` block that limits scale-down to one Pod per minute and observe the difference.

## Exercise 4: Scheduling, PDB, cordon and drain

**Task:**

1. Set the Deployment to 2 replicas and add a `PodDisruptionBudget` with `minAvailable: 1` (or `maxUnavailable: 1`).
2. Add a `topologySpreadConstraints` entry on `kubernetes.io/hostname` with `whenUnsatisfiable: ScheduleAnyway`, and a `nodeSelector` or node affinity using a label you add yourself to the node.
3. Try `kubectl cordon` on the Pi: running Pods stay, a new Pod stays Pending. Then `uncordon`.
4. Dry-run a drain and read what it would evict and how the PDB would apply. **Do not drain your only node for real.**
5. If you have a second node (the VPS or a Multipass or libvirt VM joined to k3s, with a working network path), label and taint it, and show that only Pods with a toleration land there, and that a real drain of that node moves Pods while respecting the PDB.

```bash
kubectl -n blazor scale deployment blazor-app --replicas=2
kubectl -n blazor apply -f pdb.yaml
kubectl -n blazor get pdb

kubectl label node <pi-node> disktype=sd
kubectl cordon <pi-node>
kubectl -n blazor rollout restart deployment/blazor-app   # new Pod should go Pending
kubectl -n blazor get pods
kubectl uncordon <pi-node>

kubectl drain <pi-node> --ignore-daemonsets --delete-emptydir-data --dry-run=server

# second node only
kubectl taint node <vps-node> dedicated=lab:NoSchedule
kubectl drain <vps-node> --ignore-daemonsets --delete-emptydir-data
```

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: blazor-app
  namespace: blazor
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: blazor-app
```

**Done when:**

- `kubectl get pdb` shows `ALLOWED DISRUPTIONS` and you can explain the number.
- You observed the cordon behavior (Pending Pod) and removed it.
- Your notes explain what a PDB with `minAvailable: 1` and a single replica would do to a drain.
- If you have a second node: you have a screenshot or output of the taint, toleration and drain; if not, a short paragraph on what would change and why multi-arch images matter for it.

**Hints:**

- `kubectl get nodes --show-labels` shows existing labels such as `kubernetes.io/arch`; an `amd64` VPS next to an `arm64` Pi is exactly why `nodeSelector` on arch and multi-arch images matter.
- `--dry-run=server` for drain may not be supported by every client version; if it errors, use `kubectl get pods -A -o wide --field-selector spec.nodeName=<node>` to see what would be evicted.
- k3s agents join with the server URL and node token; follow the k3s docs for joining a node, and secure the network path (a VPN) first.

**Stretch:** use Pod anti-affinity or a hard topology spread (`DoNotSchedule`) with two nodes and show that a third replica stays Pending when it cannot satisfy the rule.

## Exercise 5: Graceful shutdown and a zero-failure rolling update

**Task:**

1. Configure the Deployment: 2 replicas, `strategy.rollingUpdate` with `maxUnavailable: 0` and `maxSurge: 1`, `terminationGracePeriodSeconds: 45`, a `preStop` sleep of about 10 seconds, and `HostOptions.ShutdownTimeout` set to about 25 seconds in the app (or via configuration `HostOptions__ShutdownTimeout`).
2. Write `scripts/rollout-test.sh` in the lab repo: it sends a request every 100 ms to the Ingress URL, prints the HTTP status and counts non-2xx or connection failures, and prints a summary on exit (Ctrl+C).
3. Run it, then in another terminal run `kubectl rollout restart deployment/blazor-app` and wait for the rollout to finish.
4. First run the test with the safeguards removed (no preStop, `maxUnavailable: 1`, no readiness probe) and record the failures. Then restore them and show zero failures.

```bash
#!/usr/bin/env bash
set -euo pipefail
url="${1:?usage: rollout-test.sh <url>}"
ok=0; bad=0
trap 'echo "ok=$ok failed=$bad"; exit 0' INT TERM
while true; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$url" || true)
  if [[ "$code" =~ ^2 ]]; then ok=$((ok+1)); else bad=$((bad+1)); echo "$(date +%T) status=$code"; fi
  sleep 0.1
done
```

```yaml
lifecycle:
  preStop:
    exec:
      command: ["sleep", "10"]
```

```bash
./scripts/rollout-test.sh https://blazor.lab.example &
kubectl -n blazor rollout restart deployment/blazor-app
kubectl -n blazor rollout status deployment/blazor-app
kill %1
```

**Done when:**

- The "unsafe" run shows at least a few failures (or you explain honestly that the race did not show on your setup), and the "safe" run shows `failed=0`.
- Your notes list the timeline of a Pod termination (endpoints removal, preStop, SIGTERM, grace period) and the three numbers that must stay in order: preStop delay, shutdown timeout and `terminationGracePeriodSeconds`.
- The final manifests and the script are committed, and you ticked the **Done** box.

**Hints:**

- The `sleep` preStop needs a `sleep` binary. With a distroless or chiseled .NET image there is none; use the built-in sleep action if your Kubernetes version supports it (check the docs for your k3s version), or add a tiny shutdown delay inside the app on `ApplicationStopping`.
- The test counts HTTP errors; also look at Traefik logs for 502 and 503 during the rollout.
- Make sure the readiness probe really reflects readiness; a Pod that is "Ready" too early gets traffic while still starting.
- Blazor Server circuits are connection-bound, so a plain request loop does not measure circuit disconnects; state that limit in your notes.

**Stretch:** run the same test while you delete one Pod with `kubectl delete pod` and while the HPA scales down, and compare the results with the rolling update.
