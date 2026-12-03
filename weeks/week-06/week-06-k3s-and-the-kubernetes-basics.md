[Overview](../../README.md) | [My notes](week-06-notes.md) | [Exercises](week-06-exercises.md) | [← Week 5](../week-05/week-05-container-images-done-right.md) | [Week 7 →](../week-07/week-07-services-ingress-and-config.md)

# Week 6 - k3s and the Kubernetes basics

*Phase 2: Containers and Kubernetes (Weeks 5-10)*

- [ ] **Done**

**Goal:** Run a real cluster on the Pi and deploy your Blazor app to it, with a rolling update and a rollback.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-06-exercises.md](week-06-exercises.md); your results and write-ups go in [week-06-notes.md](week-06-notes.md).

**Reading:**

- *[Kubernetes in Action](https://www.manning.com/books/kubernetes-in-action)* (Marko Lukša): the introductory chapters on the architecture, and the chapters on pods, ReplicaSets and Deployments.
- Kubernetes documentation: [Concepts](https://kubernetes.io/docs/concepts/) (cluster architecture, Pods, Workloads: Deployments and ReplicaSets, Labels and Selectors), and the [`kubectl` quick reference](https://kubernetes.io/docs/reference/kubectl/quick-reference/).
- k3s documentation: [Quick start](https://docs.k3s.io/quick-start), [Requirements](https://docs.k3s.io/installation/requirements), [Configuration options](https://docs.k3s.io/installation/configuration) (the server config file) and [Cluster access](https://docs.k3s.io/cluster-access).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Kubernetes architecture and what k3s changes | 1 h | 1 (part 1) |
| 2 | Install k3s on the Pi and reach it from WSL2 | 1.5 h | 1 |
| 3 | kubectl essentials, Pods, namespaces, labels | 1.5 h | 2 + 3 |
| 4 | ReplicaSets, Deployments, rollouts and rollbacks | 1.5 h | 4 |
| 5 (weekend) | Deploy the week-5 image, manifests in Git | 1.5-2 h | 5 + deliverable |

## Session 1: Architecture (Exercise 1, part 1)

- **Control plane:** `kube-apiserver` (the only thing that talks to the datastore, everything else talks to the API), `etcd` (the store of cluster state), `kube-scheduler` (decides which node a Pod runs on), `kube-controller-manager` (control loops, for example the Deployment and ReplicaSet controllers that make reality match the spec).
- **Node components:** `kubelet` (starts and watches the containers a node should run), a container runtime (containerd, through the CRI), `kube-proxy` (Service networking, week 7) and a CNI plugin for Pod networking.
- **Reconciliation:** you declare the desired state in the API; controllers compare it with the actual state and act until they match. This is the core idea; "self-healing" is a controller loop, not magic.
- **What k3s is:** a certified, lightweight Kubernetes distribution packaged as one binary. The control plane runs inside one process. By default it uses SQLite (through Kine) instead of etcd for a single server, and embedded etcd for multi-server high availability. It bundles containerd, Flannel (CNI), CoreDNS, Traefik (Ingress), a local-path storage provisioner and a service load balancer. Check the k3s documentation for what your release bundles by default.
- **Why k3s on a Pi:** low memory use and arm64 support, with the same API as full Kubernetes, so `kubectl` skills carry over.

**Write down:** a one-paragraph description of what happens, component by component, when you run `kubectl apply` on a Deployment.

## Session 2: Install k3s (Exercise 1)

- **Prerequisites on the Pi:** a fixed IP, up-to-date packages, and cgroups available (Ubuntu uses cgroup v2). On Raspberry Pi OS the memory cgroup needs a kernel command-line flag, and on Ubuntu for Pi, k3s requirements may mention enabling `cgroup_memory=1 cgroup_enable=memory` in the boot command line (`/boot/firmware/cmdline.txt`). Read the k3s requirements for your OS release and check that `cat /proc/cgroups` or `cat /sys/fs/cgroup/cgroup.controllers` shows the `memory` controller before installing. If you edit `cmdline.txt`, keep it a single line and reboot.
- **Firewall:** if `ufw` is active, allow what k3s needs (at least 6443/tcp from your PC for the API; Pods on the same node use the node's internal networking). Check the k3s networking requirements page for the full list and for the advice on `ufw`.
- **Install:** the quick start uses the project's official install script, which sets up a systemd service called `k3s`. Read the script before piping it to a shell, and use the current release. Pass the server options in `/etc/rancher/k3s/config.yaml` (for example `tls-san` with the Pi's IP and hostname, so the API certificate is valid for the name you use, and `write-kubeconfig-mode`). Check the config option names in the k3s docs.
- **Verify:** `sudo systemctl status k3s`, `sudo k3s kubectl get nodes` (node should be `Ready`), `sudo k3s kubectl get pods -A` (system Pods running), `journalctl -u k3s`.
- **kubeconfig:** k3s writes it to `/etc/rancher/k3s/k3s.yaml` with the server set to `127.0.0.1`. Copy it to WSL2 as `~/.kube/config` (or a separate file used through `KUBECONFIG`), change the server to the Pi's IP or name, `chmod 600` it, and never commit it. It contains admin credentials.
- **Optional VPS node:** you can join the VPS as an agent node with the join token (`/var/lib/rancher/k3s/server/node-token`) and the Pi's address. It must reach the Pi on 6443 (and the agent needs a network path for Pod traffic), which across the internet needs a VPN or careful firewalling. It is also fragile and Terraform comes in week 11, so do this only if you have created the VPS by hand and understand the networking; skipping it costs nothing, and you can use a second local VM for the same experiment.
- **Pitfalls:**
  - The API certificate does not match your hostname or IP: add it to `tls-san` and restart (the certificate is regenerated; check the docs for the exact steps).
  - Memory: k3s with the system Pods leaves plenty of an 8 GB Pi, but watch it with `free -h` and your week-3 tools.
  - SD card speed: sqlite on a slow card makes the API sluggish; this is another reason for the SSD in week 17.
  - A second Docker or other container runtime on the same host is not needed; k3s uses its own containerd.

**Write down:** the k3s version (`k3s --version`), the node's status and how much memory the idle cluster uses.

## Session 3: kubectl essentials (Exercises 2 and 3)

- **Contexts and namespaces:** `kubectl config get-contexts`, `kubectl config use-context`, `kubectl config set-context --current --namespace=<ns>`. Namespaces group resources (`default`, `kube-system`, your own). Make a `lab` namespace and use it.
- **Read:**
  - `kubectl get <kind> [-o wide|yaml|json] [-A] [-l label] [-w]`
  - `kubectl describe <kind> <name>`: read the **Events** at the bottom first.
  - `kubectl logs <pod> [-c container] [-f] [--previous]`
  - `kubectl get events --sort-by=.metadata.creationTimestamp`
  - `kubectl explain <kind>.<field> [--recursive]`: built-in API documentation; use it instead of guessing field names.
  - `kubectl api-resources` lists the kinds your cluster knows.
- **Act:** `kubectl apply -f`, `kubectl diff -f`, `kubectl delete -f`, `kubectl exec -it <pod> -- sh`, `kubectl port-forward <pod> 8080:8080`, `kubectl run` and `kubectl create` for quick experiments, and `--dry-run=client -o yaml` to generate a manifest.
- **Pod:** one or more containers sharing network and storage, the smallest deployable unit. Pods are disposable and are not rescheduled on their own when you run them bare; that is why you use a controller.
- **Labels and selectors:** labels are key-value pairs on objects. Selectors choose objects by label, and this is how a Deployment finds its Pods and (week 7) a Service finds its endpoints. A mistake in labels is a common bug.
- **Declarative vs imperative:** imperative commands (`kubectl run`, `kubectl scale`) are quick but leave no record. Declarative manifests (`kubectl apply -f`) are the source of truth you keep in Git. Mixing both on the same object causes confusion about who owns a field.
- **Quality of life:** `kubectl` shell completion, an alias `k=kubectl`, and a reading of `kubectl get -o yaml` output to learn the schema.
- **Pitfalls:** forgetting `-n <namespace>` and thinking a resource is missing; a stale context pointing at the wrong cluster. Always check `kubectl config current-context` before deleting anything.

**Write down:** five `kubectl` commands you now use without looking them up.

## Session 4: ReplicaSets, Deployments, rollouts (Exercise 4)

- **ReplicaSet:** keeps N identical Pods running, selected by labels. You rarely create one directly.
- **Deployment:** manages ReplicaSets and gives you rolling updates and rollbacks. Changing the Pod template (the image, env, and so on) creates a new ReplicaSet and gradually shifts Pods to it.
- **Rolling update:** controlled by `strategy.rollingUpdate.maxUnavailable` and `maxSurge`. Without readiness probes (week 8) Kubernetes cannot know when a new Pod is really ready, so a rollout can look successful while the app is broken. Remember this for week 8.
- **Commands:**
  - `kubectl rollout status deployment/<name>`
  - `kubectl rollout history deployment/<name>` (use `--revision=N` to inspect one)
  - `kubectl rollout undo deployment/<name> [--to-revision=N]`
  - `kubectl set image deployment/<name> <container>=<image>` (imperative; in the lab prefer editing the manifest and applying it)
  - `kubectl scale deployment/<name> --replicas=2`
  - `kubectl get rs` and `kubectl get pods -w` to watch a rollout.
- **Self-healing demo:** delete one Pod and watch the ReplicaSet replace it. Delete the node's workload by stopping k3s only in a lab, to see what a single-node cluster means for availability: it has none.
- **Change causes:** `kubectl annotate deployment/<name> kubernetes.io/change-cause="..."` (a documented annotation) records why a revision exists, and it shows in the rollout history.
- **Pitfalls:**
  - A bad image tag shows as `ErrImagePull` or `ImagePullBackOff`; `kubectl describe pod` explains why (wrong name, no access, wrong architecture).
  - `exec format error` in logs usually means an image of the wrong architecture.
  - Rollback restores the Pod template, not your data or config maps.

**Write down:** the sequence of ReplicaSets during a rollout (`kubectl get rs`) and what each column meant.

## Session 5 (weekend): Deploy the week-5 image (Exercise 5)

- **Manifests:** write `deployment.yaml` (namespace `lab`, 2 replicas, labels, the image by digest or immutable tag from week 5, a container port, an environment variable for config) in `k8s/blazor/` of the lab repo. Use `kubectl explain` and `kubectl apply --dry-run=server` to validate.
- **Pull access:** if the registry needs credentials, create an image pull secret and reference it in the Pod spec (`imagePullSecrets`). Never commit the secret manifest with real credentials (week 15 solves this properly). With a registry on plain HTTP, k3s needs registry configuration for it (see the k3s docs on the private registry configuration file); TLS is better.
- **Reach it:** no Service or Ingress yet (week 7). Use `kubectl port-forward deployment/<name> 8080:8080` and open it in the browser on Windows.
- **Roll out and back:** change the image to a new tag (for example a second pipeline build), watch the rollout, then break it on purpose with a non-existent tag, observe the stuck rollout, and `rollout undo`.
- **Events:** practise reading `kubectl describe` and `kubectl get events` for each failure mode: image pull, crash loop, unschedulable.

## Deliverable

The Blazor app running as a Deployment with 2 replicas in the `lab` namespace on k3s on the Pi, one successful rolling update, one rollback, and the manifests in `k8s/` of your lab repo with a short README of the commands you used.

## What you should be able to explain at the end of the week

- The roles of the API server, datastore, scheduler, controller manager, kubelet and container runtime.
- What k3s changes compared to a full Kubernetes install.
- How a Deployment, a ReplicaSet and a Pod relate and what a rolling update does.
- Why declarative manifests in Git beat imperative commands.
- How to find out why a Pod is not running (describe, events, logs).

---

[Overview](../../README.md) | [My notes](week-06-notes.md) | [Exercises](week-06-exercises.md) | [← Week 5](../week-05/week-05-container-images-done-right.md) | [Week 7 →](../week-07/week-07-services-ingress-and-config.md)
