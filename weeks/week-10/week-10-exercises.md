[← Week 10 - Helm, Kustomize and troubleshooting](week-10-helm-kustomize-and-troubleshooting.md) | [My notes](week-10-notes.md)

# Week 10 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-10-helm-kustomize-and-troubleshooting.md). They package what you built in [week 7](../week-07/week-07-exercises.md) to [week 9](../week-09/week-09-exercises.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | A Helm chart for the Blazor app | 1 |
| 2 | Helm upgrade, diff and rollback | 2 |
| 3 | Kustomize base and overlays | 3 |
| 4 | Break it and fix it: a troubleshooting drill | 4 |
| 5 | Timed practice and the cheat sheet | 5 |

## Exercise 1: A Helm chart for the Blazor app

**Task:**

1. Scaffold a chart in `charts/blazor-app/` and strip it down to what you need: Deployment, Service, Ingress, ConfigMap, HPA and PDB (from week 8).
2. Move the changing parts into `values.yaml`: image repository and tag, replicas, resources, ingress host, TLS issuer name, config entries, and the name of an existing Secret for the connection string.
3. Add a `checksum/config` annotation on the Pod template so a ConfigMap change restarts the Pods.
4. Render and lint it, compare the rendered output with your hand-written manifests from weeks 7 to 9, then install it.

```bash
mkdir -p charts && helm create charts/blazor-app
helm lint charts/blazor-app
helm template blazor charts/blazor-app -n blazor -f charts/blazor-app/values.yaml | less
helm install blazor charts/blazor-app -n blazor --create-namespace
helm list -n blazor
kubectl -n blazor get all,ingress
```

```yaml
# excerpt of templates/deployment.yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}
```

**Done when:**

- `helm lint` reports no errors and `helm template` output applies cleanly.
- The app works over HTTPS through the Ingress as before.
- Changing a config value in `values.yaml` and running `helm upgrade` restarts the Pods without a manual `rollout restart`.
- No secret value appears anywhere in the chart.

**Hints:**

- Delete the old resources (or the namespace) before the first `helm install`, otherwise Helm refuses to adopt resources it did not create.
- `helm create` generates a lot (ServiceAccount, tests); delete what you do not use and keep the chart readable.
- Use `{{ toYaml .Values.resources | nindent 12 }}` for blocks, and check the indentation in the rendered output.
- Use `required` in the template for values that must be set (for example the ingress host).

**Stretch:** add a `values.schema.json` that rejects a missing image tag, and show `helm lint` failing on a bad values file.

## Exercise 2: Helm upgrade, diff and rollback

**Task:**

1. Install the `helm-diff` plugin (see its documentation for the current command) and run a diff before changing something.
2. Upgrade with a new image tag or resources using `helm upgrade --install --atomic --wait --timeout 5m`.
3. Make an upgrade fail on purpose (a non-existent image tag, or a readiness probe path that returns 404). Watch `--atomic` roll it back and read the events.
4. Do a manual rollback to an earlier good revision after a successful but unwanted change.
5. Create `values-dev.yaml` and `values-prod.yaml` and install the chart twice into different namespaces (for example `blazor-dev` and `blazor`), with different replicas and hostnames.

```bash
helm plugin list
helm diff upgrade blazor charts/blazor-app -n blazor -f charts/blazor-app/values.yaml --set image.tag=<new>
helm upgrade --install blazor charts/blazor-app -n blazor --atomic --wait --timeout 5m --set image.tag=does-not-exist
helm history blazor -n blazor
helm rollback blazor <revision> -n blazor --wait
helm get values blazor -n blazor
```

**Done when:**

- `helm history` shows at least one failed or superseded revision and one rollback.
- Your notes show the `helm diff` output for a change and explain what `--atomic` did on the failed upgrade.
- Two environments are installed from the same chart with different values files.

**Hints:**

- `--wait` only helps if your readiness probe is meaningful (week 8).
- A rollback is a new revision, so revision numbers keep growing.
- The dev environment needs its own hostname and its own TLS certificate; on the Pi, mind the memory (week 8 requests).
- Use two values files carefully: later `-f` files override earlier ones.

**Stretch:** modify the Deployment by hand with `kubectl edit`, then run `helm diff upgrade` and `helm upgrade`, and write down what Helm did with your manual change.

## Exercise 3: Kustomize base and overlays

**Task:**

1. Create `kustomize/blazor/base/` with plain manifests (copy the rendered output from `helm template`, or your hand-written ones) and a `kustomization.yaml`.
2. Create `overlays/dev` and `overlays/prod`: different namespace or name prefix, replicas, image tag via `images`, a ConfigMap change via `configMapGenerator` (note the hash suffix) and a patch (for example resources, ingress host or log level).
3. Render both with `kubectl kustomize` and compare them with `diff`. Apply one overlay to a fresh namespace.
4. Write down when you would pick Helm and when Kustomize, based on what you just felt.

```bash
kubectl kustomize kustomize/blazor/overlays/dev > /tmp/dev.yaml
kubectl kustomize kustomize/blazor/overlays/prod > /tmp/prod.yaml
diff /tmp/dev.yaml /tmp/prod.yaml
kubectl apply -k kustomize/blazor/overlays/dev
kubectl -n blazor-dev get all
```

```yaml
# overlays/dev/kustomization.yaml (sketch; check the Kustomize reference for current field names)
resources:
  - ../../base
namespace: blazor-dev
images:
  - name: <registry>/blazor-app
    newTag: dev
replicas:
  - name: blazor-app
    count: 1
patches:
  - path: patch-resources.yaml
```

**Done when:**

- Both overlays render without errors, and the `diff` shows exactly the intended differences and nothing else.
- One overlay is applied and the app responds.
- You changed a generated ConfigMap value and saw the hash suffix change and the Pods roll.
- Your notes contain a short decision rule for Helm vs Kustomize.

**Hints:**

- Use `kubectl kustomize` or `kubectl apply -k --dry-run=server` to check before applying.
- The `images` transformer matches the image name in the manifest, so keep the name in the base free of a tag typo.
- Field names in `kustomization.yaml` have evolved (for example `patchesStrategicMerge` is older than `patches`); follow the current reference.

**Stretch:** let Kustomize inflate a Helm chart through the `helmCharts` field (needs the `--enable-helm` flag when building) and write one sentence on when that is useful.

## Exercise 4: Break it and fix it: a troubleshooting drill

**Task:** Use a scratch namespace (`drill`). For each case, create the failure, then diagnose and fix it using only `kubectl`, and write the **first command that revealed the cause** and the fix in your notes. Ideally get a friend, or the next day's you, to create the breakage so that you do not know the cause in advance.

1. **Pending:** request more memory than the Pi has.
2. **ImagePullBackOff:** use a tag that does not exist, and an amd64-only image on the arm64 Pi (exec format error shows up as CrashLoop rather than pull error; note which you see).
3. **CrashLoopBackOff:** a command that exits non-zero, then a missing Secret key in `env`.
4. **OOMKilled:** a memory limit that is too low.
5. **Failing readiness:** a probe on a wrong path or port.
6. **Service with no endpoints:** a selector that does not match the labels.
7. **Ingress 404 and 502:** a wrong host, then a wrong `targetPort`.
8. **DNS:** query a Service name from the wrong namespace without the namespace suffix.

```bash
kubectl create namespace drill
kubectl -n drill create deployment web --image=nginx:stable --replicas=1
kubectl -n drill set resources deployment web --requests=memory=64Gi       # case 1
kubectl -n drill set image deployment/web nginx=nginx:does-not-exist         # case 2
kubectl -n drill get pods
kubectl -n drill get events --sort-by=.lastTimestamp
kubectl -n drill describe pod -l app=web
kubectl -n drill logs deploy/web --previous
kubectl -n drill get endpointslices
kubectl -n drill debug -it <pod> --image=busybox:stable --target=nginx
kubectl -n drill port-forward svc/web 8080:80
```

**Done when:**

- All eight cases have a row in your notes: symptom, first command, root cause, fix.
- You used `kubectl debug` with an ephemeral container at least once, and `logs --previous` at least once.
- You can recover each case within a few minutes.

**Hints:**

- Read `describe` Events from the bottom up; the most recent line is at the bottom.
- Ephemeral containers need the `--target` of the container whose process namespace you want to share. They cannot be removed from the Pod afterwards; recreate the Pod.
- `kubectl get events` only keeps recent events (about an hour); reproduce if they are gone.
- `kubectl run` and `kubectl create deployment` can generate YAML with `--dry-run=client -o yaml`.

**Stretch:** break the cluster DNS by scaling CoreDNS in `kube-system` to 0, observe the symptoms in the app, then restore it. Do this only in your lab, and note how long it took to find.

## Exercise 5: Timed practice and the cheat sheet

**Task:**

1. Set up your shell for speed: an alias `k=kubectl`, completion, and a variable such as `export do="--dry-run=client -o yaml"`.
2. Run a timed drill of 60-90 minutes with about ten small tasks, written beforehand (or taken from your own list). Examples, each in a fresh namespace:
   - Create a Deployment with 3 replicas, expose it as a ClusterIP Service.
   - Add a ConfigMap and mount it as env and as a file.
   - Create a CronJob that runs every minute and prints the date.
   - Add resource requests and limits and verify the QoS class.
   - Add a readiness and a liveness probe.
   - Create a PVC and mount it.
   - Create an Ingress for a Service.
   - Create a NetworkPolicy that only allows traffic from Pods with a given label (read the NetworkPolicy docs first; k3s ships a policy controller, check your version's notes).
   - Fix a broken Deployment someone gave you.
   - Roll out a new image and roll it back with `kubectl rollout undo`.
3. Write down the time per task and where you needed the docs.
4. Write `runbooks/k8s-troubleshooting.md` in the lab repo: the method, the symptom table with the commands you really used, and three worked examples from this week.

```bash
alias k=kubectl
source <(kubectl completion bash)
complete -o default -F __start_kubectl k
export do="--dry-run=client -o yaml"
k create deployment web --image=nginx:stable --replicas=3 $do > web.yaml
k explain deployment.spec.strategy.rollingUpdate
k rollout undo deployment/web
k create cronjob ping --image=busybox:stable --schedule="* * * * *" -- date
```

**Done when:**

- You completed the drill with a recorded time per task and a list of the three slowest tasks.
- `runbooks/k8s-troubleshooting.md` exists, is committed, and a colleague could use it without you.
- The Helm chart or Kustomize overlays are committed, and the lab README says how to deploy each environment.
- You ticked the **Done** box in the week file.

**Hints:**

- Use `kubectl explain --recursive` and the official documentation search, as you would in an exam; do not use notes or other sites in the drill itself.
- Imperative commands (`kubectl create`, `run`, `expose`, `set`, `scale`) are faster than writing YAML for simple objects.
- Verify each task with a command, not by feel (`get`, `describe`, `exec`, `curl`).
- Check the current CKAD curriculum and exam environment before deciding about a certification; versions and rules change.

**Stretch:** repeat the drill a week later with new tasks and compare the total time, and add the missing commands to the runbook.
