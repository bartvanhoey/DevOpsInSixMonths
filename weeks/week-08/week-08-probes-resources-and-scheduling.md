[← Week 7](../week-07/week-07-services-ingress-and-config.md) | [Overview](../../README.md) | [My notes](week-08-notes.md) | [Exercises](week-08-exercises.md) | [Week 9 →](../week-09/week-09-storage-and-stateful-workloads.md)

# Week 8 - Probes, resources and scheduling

*Phase 2: Containers and Kubernetes (Weeks 5-10)*

- [ ] **Done**

**Goal:** Make the Blazor Deployment self-healing and well-behaved: correct probes, honest resource numbers, autoscaling, protection during node maintenance, and a rolling update with zero failed requests.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-08-exercises.md](week-08-exercises.md); your results and write-ups go in [week-08-notes.md](week-08-notes.md). Session 5 is the weekend session.

**Reading:**

- Kubernetes documentation: [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/); [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/); [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/); [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/); [Disruptions (PodDisruptionBudget)](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/); [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) (termination of Pods); [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/); [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/); [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/).
- ASP.NET Core documentation: [Health checks in ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/host-and-deploy/health-checks), and the [.NET Generic Host](https://learn.microsoft.com/en-us/dotnet/core/extensions/generic-host) page (host shutdown and `ShutdownTimeout`).
- .NET documentation: [runtime configuration for garbage collection](https://learn.microsoft.com/en-us/dotnet/core/runtime-config/garbage-collector) (container memory limits).
- *[Kubernetes in Action](https://www.manning.com/books/kubernetes-in-action)* (Marko Lukša): the chapters on keeping Pods healthy, resource management and autoscaling.
- Your own week 4 notes on cgroups v2.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Health checks and the three probes | 1.5 h | 1 |
| 2 | Requests, limits, QoS, throttling vs OOMKill | 1.5 h | 2 |
| 3 | HorizontalPodAutoscaler and metrics-server | 1 h | 3 |
| 4 | Scheduling, PodDisruptionBudget, drain and cordon | 1.5 h | 4 |
| 5 (weekend) | Graceful shutdown and the zero-downtime test | 1.5-2 h | 5 + deliverable |

## Session 1: Health checks and probes (Exercise 1)

- **Three probes, three questions:**
  - **Startup probe:** has the app finished starting? While it runs, liveness and readiness are held off. Use it for slow starters instead of a huge liveness delay.
  - **Liveness probe:** is the process stuck beyond repair? On failure the kubelet restarts the container.
  - **Readiness probe:** can it serve traffic right now? On failure the Pod is removed from Service endpoints but not restarted.
- **Probe mechanisms:** `httpGet`, `tcpSocket`, `exec` and `grpc`. For ASP.NET Core use `httpGet`. Tunables: `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold`, `successThreshold`.
- **ASP.NET Core health checks:** `builder.Services.AddHealthChecks()` and `app.MapHealthChecks(...)`. Map two endpoints:
  - `/health/live`: no dependency checks at all (a `Predicate` that returns false, so it only proves the process answers).
  - `/health/ready`: checks tagged `ready`, for example a database check once week 9 is done.
- **The key rule:** liveness must not depend on external systems. If liveness fails because the database is down, Kubernetes restarts every Pod, which does not fix the database and turns an outage into a cascade. Readiness may depend on dependencies; it just takes the Pod out of rotation.
- **Pitfalls:**
  - A too-aggressive liveness probe (short timeout, one failure) kills a busy but healthy app. Prefer a startup probe plus a generous liveness `failureThreshold`.
  - Health endpoints must not require authentication or redirect to HTTPS. Exclude them from HTTPS redirection, or serve them over HTTP on the container port.
  - Blazor Server holds state in memory. A restart drops all circuits, so a false liveness failure is visible to users.
  - `kubectl describe pod` shows probe failures under Events (`Liveness probe failed: ...`).

**Write down:** your probe YAML and the reason each threshold has the value it has.

## Session 2: Requests, limits and QoS (Exercise 2)

- **Requests** are what the scheduler reserves for the Pod when it picks a node. **Limits** are enforced by the kernel at runtime. This is the cgroups material of week 4 in action: CPU limits become `cpu.max` (quota per period), memory limits become `memory.max`, and the kubelet writes them into the container's cgroup. CPU requests become `cpu.weight`, a relative share used only when CPUs are contended.
- **Units:** CPU in cores or millicores (`500m`), memory in bytes with suffixes (`256Mi`; note `M` and `Mi` differ).
- **CPU is compressible, memory is not:**
  - Exceeding the CPU limit means **throttling**: the process is paused for the rest of the period. It shows as latency, not as a crash. Look at `cpu.stat` (`nr_throttled`, `throttled_usec`) in the container's cgroup.
  - Exceeding the memory limit means the kernel OOM killer kills the process: the container shows `OOMKilled` and exit code 137 (128 + SIGKILL). Look at `memory.events` (`oom_kill`) and `kubectl describe pod` (Last State).
- **QoS classes** (derived, not set): **Guaranteed** (every container has requests equal to limits for CPU and memory), **Burstable** (some requests or limits), **BestEffort** (none). Under node memory pressure BestEffort Pods are evicted first, then Burstable that exceed their requests, Guaranteed last.
- **Sizing for .NET:**
  - The .NET runtime reads the container memory limit and by default caps the GC heap at a fraction of it (check the current GC documentation for the exact default). Too tight a limit gives OOMKills from native memory, thread stacks and fragmentation, not only managed heap.
  - Measure first: `kubectl top pod`, then set requests near typical usage and the memory limit with headroom. Many teams set a CPU request and no CPU limit to avoid throttling; this is a debated choice, so decide on evidence and write down why.
  - Blazor Server memory grows with the number of circuits.
- **Pi 5 reality:** 8 GB total, shared with k3s itself, Traefik, cert-manager and the OS. Sum your requests against `kubectl describe node` (Allocated resources). Pods that request more than is free stay Pending.
- **Namespace guardrails:** `LimitRange` (defaults and bounds per container) and `ResourceQuota` (totals per namespace). Know that they exist; use them when several apps share a cluster.

**Write down:** the usage you measured, the requests and limits you chose, and the QoS class you got (`kubectl get pod -o jsonpath='{.status.qosClass}'`).

## Session 3: HorizontalPodAutoscaler (Exercise 3)

- **metrics-server** is bundled with k3s and provides `kubectl top`. The HPA reads CPU and memory from it. Check with `kubectl top nodes`.
- **HPA (autoscaling/v2)** adjusts `replicas` to hit a target, for example 70% average CPU **utilization**. Utilization is measured against the Pod's **requests**, so the HPA does not work without CPU requests, and wrong requests mean wrong scaling.
- **Behavior:** the HPA checks periodically (about every 15 seconds by default), scales up quickly and scales down slowly, using a stabilization window. `minReplicas` and `maxReplicas` bound it. The `behavior` field tunes the speed.
- **Limits of the lab:** on one Pi, more replicas share the same 4 cores, so scaling out buys little except for testing the mechanism. Blazor Server needs sticky behavior and shared Data Protection keys beyond one replica (week 7 and 9 notes). Say so in your notes.
- **Load generation:** use a simple loop of `curl`, or a tool you can install on WSL2 (`hey` or `wrk` if available for your setup), or a short-lived load Pod. Generate load from outside the Pod you are measuring.
- **Pitfalls:** `<unknown>` as the current value usually means no requests, metrics-server not ready, or the Pod too young. HPA and a fixed `replicas:` in a Deployment applied repeatedly fight each other; omit `replicas` from the manifest when an HPA owns it.

**Write down:** the HPA YAML, the replica count over time under load, and what limited the scale-out.

## Session 4: Scheduling, PDB, drain and cordon (Exercise 4)

- **Placement controls:**
  - `nodeSelector`: simple label match.
  - **Node affinity** (`requiredDuringSchedulingIgnoredDuringExecution` or `preferred...`): richer rules.
  - **Pod anti-affinity** and **topology spread constraints** (`topologySpreadConstraints`): spread replicas over nodes or zones.
  - **Taints and tolerations:** a taint on a node repels Pods unless they tolerate it (`NoSchedule`, `PreferNoSchedule`, `NoExecute`). Typical use: dedicated nodes, or a remote node you do not want everything to land on.
- **Relevance for you:** with only the Pi these rules have little to decide. If you join the VPS as a second k3s node (the agent connects to the Pi's API server, which needs a network path and a secure channel, for example a VPN; do not expose the API server openly), you must care: the VPS is a different architecture (often amd64) and a different network. Your images must then be multi-arch (week 5), and you would label and taint the VPS node so that only chosen workloads go there. If you have no second node, do the exercise with node labels and `--dry-run` or `kubectl describe` evidence, and read along.
- **PodDisruptionBudget (PDB):** limits **voluntary** disruptions (drain, upgrades) with `minAvailable` or `maxUnavailable`. It does not protect against crashes or node failure. A PDB with `minAvailable: 1` on a one-replica Deployment blocks every drain; plan replicas and PDB together.
- **cordon and drain:** `kubectl cordon <node>` marks it unschedulable. `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data` cordons and evicts Pods, respecting PDBs and graceful termination. `kubectl uncordon <node>` reverses it.
- **Warning for a single-node cluster:** draining your only node evicts the workloads and they stay Pending (and the control plane runs on that node too). Do the drain experiment with `--dry-run=server`, or only with a second node. Cordon alone is safe: running Pods stay, new ones do not schedule.
- **Evictions vs deletions:** the Eviction API honors PDBs; `kubectl delete pod` does not.

**Write down:** which of these controls you would use for the Blazor app on the Pi alone, and which only after adding a second node.

## Session 5 (weekend): Graceful shutdown and the zero-downtime test (Exercise 5)

- **What happens when a Pod is deleted (rolling update, drain, scale down):**
  1. The Pod is marked Terminating and, in parallel, removed from the Service endpoints.
  2. The `preStop` hook runs, if any.
  3. The container gets SIGTERM.
  4. After `terminationGracePeriodSeconds` (default 30) the container gets SIGKILL.
- **The race:** steps 1 and 3 are not synchronized. Traefik or kube-proxy may keep sending requests to the Pod for a moment after SIGTERM. The classic fix is a short `preStop` sleep (for example 5-10 seconds) so the Pod keeps serving while endpoints propagate. A `sleep` command needs a binary in the image; in minimal or distroless images that does not exist. Newer Kubernetes releases offer a built-in sleep action for `preStop`; check the Kubernetes version of your k3s and its docs.
- **ASP.NET Core side:** Kestrel stops accepting new connections on SIGTERM, lets in-flight requests finish and then the host exits. The host shutdown timeout is `HostOptions.ShutdownTimeout` (set it explicitly, and look up the current default in the Generic Host documentation). Keep: `preStop` delay + `ShutdownTimeout` less than `terminationGracePeriodSeconds`.
- **Blazor Server:** open WebSocket circuits are cut during shutdown and the browser reconnects, which with a new Pod means a lost circuit state. Accept this and make the reconnect UI usable, or note it as a known limit.
- **Rolling update settings:** `strategy.rollingUpdate.maxUnavailable: 0` and `maxSurge: 1` mean a new Pod must become Ready before an old one is removed. This only works with a correct readiness probe and at least 2 replicas to be meaningful.
- **The test:** a client loop that sends a request every 100 ms to the Ingress URL and logs every non-2xx or connection error, running while you do `kubectl rollout restart`. Zero errors is the pass mark. Write the loop as a script in the lab repo.

## Deliverable

In `devops-platform-lab`: `k8s/blazor/` updated with probes mapped to `/health/live` and `/health/ready`, requests and limits, an HPA, a PDB, a `preStop` and grace period, and a script `scripts/rollout-test.sh` plus its output showing zero failed requests during a rolling update.

## What you should be able to explain at the end of the week

- What the three probes do and why liveness must not check dependencies.
- The difference between requests and limits, how they map to cgroups v2, and the symptoms of CPU throttling versus an OOMKill.
- The three QoS classes and how they affect eviction.
- How the HPA computes utilization and why it needs requests.
- What a PDB protects against and what it does not, and the difference between cordon and drain.
- The exact sequence of Pod termination and how to avoid dropping requests during a rollout.

---

[← Week 7](../week-07/week-07-services-ingress-and-config.md) | [Overview](../../README.md) | [My notes](week-08-notes.md) | [Exercises](week-08-exercises.md) | [Week 9 →](../week-09/week-09-storage-and-stateful-workloads.md)
