[← Week 9](../week-09/week-09-storage-and-stateful-workloads.md) | [Overview](../../README.md) | [My notes](week-10-notes.md) | [Exercises](week-10-exercises.md) | [Week 11 →](../week-11/week-11-terraform-i.md)

# Week 10 - Helm, Kustomize and troubleshooting

*Phase 2: Containers and Kubernetes (Weeks 5-10)*

- [ ] **Done**

**Goal:** Package the Blazor app so it can be deployed to several environments from one source, and learn a systematic way to find out why a workload is not working.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-10-exercises.md](week-10-exercises.md); your results and write-ups go in [week-10-notes.md](week-10-notes.md). Session 5 is the weekend session.

**Reading:**

- Helm documentation: the [Chart Template Guide](https://helm.sh/docs/chart_template_guide/), [Chart Best Practices](https://helm.sh/docs/chart_best_practices/), and the pages on [`helm install`](https://helm.sh/docs/helm/helm_install/), [`helm upgrade`](https://helm.sh/docs/helm/helm_upgrade/), [`helm rollback`](https://helm.sh/docs/helm/helm_rollback/) and [`helm lint`](https://helm.sh/docs/helm/helm_lint/).
- Kubernetes documentation: [Declarative Management of Kubernetes Objects Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).
- Kubernetes documentation: [Troubleshooting Applications](https://kubernetes.io/docs/tasks/debug/debug-application/) (debug Pods, debug Services, debug a running Pod, debug DNS resolution) and the [`kubectl` cheat sheet](https://kubernetes.io/docs/reference/kubectl/quick-reference/).
- *[Kubernetes in Action](https://www.manning.com/books/kubernetes-in-action)* (Marko Lukša) and the [CKAD curriculum](https://github.com/cncf/curriculum) (published by the CNCF; check the current version) as a topic list for the practice drill.
- Your notes from weeks 6 to 9: you will break exactly those things.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Helm basics and a chart for the Blazor app | 1.5 h | 1 |
| 2 | Helm release lifecycle: diff, upgrade, rollback | 1 h | 2 |
| 3 | Kustomize base and overlays, Helm vs Kustomize | 1.5 h | 3 |
| 4 | A systematic troubleshooting method | 1.5 h | 4 |
| 5 (weekend) | Timed drill and the cheat sheet | 1.5-2 h | 5 + deliverable |

## Session 1: Helm basics and a chart for the Blazor app (Exercise 1)

- **What Helm is:** a package manager and templating tool. A **chart** is a directory with `Chart.yaml` (metadata, chart version and `appVersion`), `values.yaml` (defaults), `templates/` (Go templates that render to Kubernetes YAML) and optional `charts/` (dependencies). A **release** is one installed instance of a chart in a namespace; Helm stores the release history as Secrets in the cluster.
- **Daily commands:**
  - `helm create <name>` scaffolds a chart (then remove what you do not need).
  - `helm lint <chart>` checks the chart. `helm template <release> <chart> -f values.yaml` renders the YAML locally without a cluster.
  - `helm install` / `helm upgrade --install <release> <chart> -n <ns> --create-namespace -f values.yaml`.
  - `helm list`, `helm get values <release>`, `helm get manifest <release>`.
- **Templates:** `{{ .Values.image.tag }}`, `{{ .Release.Name }}`, `{{ .Chart.Name }}`, helper templates in `_helpers.tpl` (`include`), `if` and `range`, `toYaml | nindent N`, `default`, `required`, and `quote`. The most common bugs are indentation and missing quotes. Always check `helm template` output.
- **Design for your Blazor app:**
  - Values for image repository and tag, replica count, resources, probes, ingress host and TLS issuer, config map entries, and the name of the existing Secret (never put secret values in `values.yaml`).
  - A checksum annotation of the ConfigMap on the Pod template (`checksum/config`) so that a config change triggers a rollout; this solves the week 7 problem.
  - Labels from helpers so that selectors stay consistent.
- **Pitfalls:** chart version vs app version are different things; `helm upgrade` without `--install` fails on a first deploy; CRDs in `crds/` are installed once and not upgraded by Helm; values files with secrets belong nowhere near Git.

**Write down:** the values you made configurable and the ones you deliberately left fixed.

## Session 2: Helm release lifecycle (Exercise 2)

- **helm diff:** the `helm-diff` plugin (install it with `helm plugin install`; see the plugin's documentation for the current command) shows what an upgrade would change in the cluster. Use it before every upgrade.
- **Upgrade safely:** `helm upgrade --install --atomic --wait --timeout 5m`: `--wait` waits for readiness (it uses your probes), and `--atomic` rolls back automatically if the upgrade fails.
- **History and rollback:** `helm history <release>`, `helm rollback <release> <revision>`. A rollback creates a new revision.
- **Drift:** Helm computes a three-way merge of the old manifest, the new manifest and live state. Manual `kubectl edit` changes can be kept or overwritten in confusing ways. This is the argument for GitOps in week 14.
- **Environments:** `-f values-dev.yaml` and `-f values-prod.yaml`. Later values files override earlier ones; `--set` overrides all files.
- **Pitfall:** `helm uninstall` deletes the resources including (depending on your templates) PVCs created by the chart; StatefulSet PVCs from `volumeClaimTemplates` survive. Know which you have before you uninstall.

**Write down:** one upgrade that failed with `--atomic` and what you learned from the events.

## Session 3: Kustomize and choosing a tool (Exercise 3)

- **Kustomize** is built into `kubectl` (`kubectl apply -k`, `kubectl kustomize <dir>` to render). It works without templates: a `kustomization.yaml` lists resources and transformations that patch plain YAML.
- **Layout:** `base/` holds the common manifests; `overlays/dev` and `overlays/prod` reference the base and add changes: `namePrefix` or `namespace`, `images` (change tag), `replicas`, `configMapGenerator` and `secretGenerator` (which add a hash suffix so a change triggers a rollout), and `patches` (strategic merge or JSON 6902).
- **Typical dev vs prod differences:** replicas, resource limits, hostnames, TLS issuer (staging vs production), log level.
- **Helm vs Kustomize:**
  - Helm: good for distributing software to others, many parameters, versioned releases with rollback, a large ecosystem of third-party charts. Cost: templating complexity.
  - Kustomize: good for your own manifests and small environment differences; plain YAML, easy to read and diff. Cost: limited logic, awkward when a patch gets large.
  - They combine: Argo CD (week 14) can deploy either, and Kustomize can inflate a Helm chart. A common pattern is third-party software through Helm and your own apps through Kustomize or a small own chart. Pick one for your own app and be consistent.
- **Pitfall:** patches match by kind and name; a renamed resource silently stops being patched. Check the rendered output.

**Write down:** which tool you would choose for the Blazor app and for a database chart from a vendor, and why.

## Session 4: A systematic troubleshooting method (Exercise 4)

Work from the outside in, and from the symptom to the cause. A useful order:

1. **What is the state?** `kubectl get pods -o wide`, `kubectl get events --sort-by=.lastTimestamp`, `kubectl describe pod <pod>` (read the Events at the bottom first).
2. **Logs:** `kubectl logs <pod>`, `kubectl logs <pod> --previous` (the crashed container), `-c <container>` for multi-container Pods, `-f` to follow.
3. **Reach it:** `kubectl port-forward` to test the Pod or Service directly, skipping Ingress. Then test from a debug Pod inside the cluster.
4. **Walk the path:** client, DNS, Ingress, Service, endpoints, Pod. Find the first broken hop.

Symptoms and first suspects:

| Symptom | First suspects | Look at |
| --- | --- | --- |
| Pending | Not enough CPU or memory requested, node taint or selector, PVC not bound | `describe pod` (FailedScheduling), `describe node`, `get pvc` |
| ImagePullBackOff / ErrImagePull | Wrong tag, private registry without pull secret, no arm64 image, no network | `describe pod` events, image name, `imagePullSecrets` |
| CrashLoopBackOff | App exits at start: bad config or missing Secret, bad command, failing migration | `logs --previous`, exit code, env |
| OOMKilled (exit 137) | Memory limit too low | `describe pod` Last State, week 8 |
| Running but not Ready | Readiness probe failing | probe events, `port-forward` to the health path |
| Restarts | Liveness probe too strict or crash | events, `--previous` |
| Service with no endpoints | Selector mismatch, Pods not Ready, wrong namespace | `get endpointslices`, labels vs selector |
| Ingress 404 | No rule matched: wrong host, path or IngressClass | `describe ingress`, Traefik logs |
| Ingress 502/503 | Rule matched, but no healthy backend or wrong target port | endpoints, `targetPort` |
| DNS fails | CoreDNS down, wrong name or namespace, ndots effects | debug Pod with `nslookup`, CoreDNS logs |

Tools beyond the basics:

- **`kubectl debug`:** `kubectl debug -it <pod> --image=busybox:stable --target=<container>` adds an **ephemeral container** that shares the Pod's namespaces, which is how you debug slim images without a shell. `kubectl debug <pod> -it --copy-to=<new-pod> ...` debugs a copy. `kubectl debug node/<node> -it --image=...` gives a Pod with the node's filesystem mounted at `/host`.
- **`kubectl exec`** for images that do have a shell, `kubectl cp` for files, `kubectl auth can-i` for RBAC questions, `kubectl get <kind> -o yaml` for the real state, `kubectl explain <kind>.<field>` for the schema.
- **On the node:** `journalctl -u k3s`, `sudo k3s crictl ps`, `sudo k3s crictl logs`. The Linux tools of week 3 still apply.

**Write down:** your own order of steps, in 6 lines, from memory.

## Session 5 (weekend): Timed drill and the cheat sheet (Exercise 5)

- **CKAD-style practice:** the exam style is many small tasks in a terminal under time pressure, using only the official Kubernetes documentation. Skills that pay off: imperative commands with `--dry-run=client -o yaml`, `kubectl explain`, fast editing, shell aliases (`k`, a variable for the dry-run flags), and knowing where in the docs the examples are. Check the current exam curriculum and rules before you decide to sit it; this week is practice, not preparation for a specific date.
- **Make it a drill:** a timer, a list of tasks, no notes except the docs, and a short retrospective on what cost the most time.
- **Write the cheat sheet:** `runbooks/k8s-troubleshooting.md` in the lab repo: the method above in your own words, the symptom table with the commands you actually used, and three real examples from your own breakage. This is a runbook you will extend in week 23.
- **Wrap up Phase 2:** update the lab README with what is deployed on the Pi and how to rebuild it, since week 14 will move that into Git-driven deployment.

## Deliverable

A Helm chart (or Kustomize base with dev and prod overlays) for the Blazor app in the lab repo, installable with one command per environment, plus `runbooks/k8s-troubleshooting.md` with the method, the symptom table and your worked examples.

## What you should be able to explain at the end of the week

- What a chart, a release and a values file are, and what `helm template`, `lint`, `diff`, `upgrade --install --atomic` and `rollback` do.
- How a Kustomize base and overlay work, and when you would pick Kustomize or Helm.
- The troubleshooting order, and the first command for Pending, ImagePullBackOff, CrashLoopBackOff, OOMKilled, no endpoints, Ingress 404 and 502, and DNS failures.
- What an ephemeral container is and why `kubectl debug` exists.

---

[← Week 9](../week-09/week-09-storage-and-stateful-workloads.md) | [Overview](../../README.md) | [My notes](week-10-notes.md) | [Exercises](week-10-exercises.md) | [Week 11 →](../week-11/week-11-terraform-i.md)
