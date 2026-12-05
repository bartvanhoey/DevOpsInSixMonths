[← Week 6 - k3s and the Kubernetes basics](week-06-k3s-and-the-kubernetes-basics.md) | [My notes](week-06-notes.md)

# Week 06 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-06-k3s-and-the-kubernetes-basics.md). Pi-specific (arm64) points are marked.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Install k3s on the Pi and reach it from WSL2 | 1 + 2 |
| 2 | kubectl tour in a namespace | 3 |
| 3 | Labels, selectors and declarative vs imperative | 3 |
| 4 | Deployments, rolling updates and rollback | 4 |
| 5 | Deploy the Blazor image with manifests in Git | 5 |

## Exercise 1: Install k3s on the Pi and reach it from WSL2

**Task:**

1. On the Pi, check prerequisites: `free -h`, the memory controller, a fixed IP. Read the k3s requirements for your Ubuntu release.
2. Create `/etc/rancher/k3s/config.yaml` with the Pi's IP and hostname under `tls-san`, then install k3s with the official install script (read it first, use the current release).
3. Check the node and system Pods on the Pi.
4. Copy the kubeconfig to WSL2, change the server address, and run `kubectl` from WSL2.
5. Optional: join the VPS or a local VM as an agent node.

```bash
# on the Pi
cat /sys/fs/cgroup/cgroup.controllers          # memory should be listed
sudo mkdir -p /etc/rancher/k3s
sudo tee /etc/rancher/k3s/config.yaml <<'CFG'
tls-san:
  - <pi-ip>
  - ubuntu-pi5
CFG
# install: follow the k3s quick start (official install script), then:
sudo systemctl status k3s --no-pager
sudo k3s kubectl get nodes -o wide
sudo k3s kubectl get pods -A

# copy to WSL2 (run on WSL2)
mkdir -p ~/.kube
ssh ubuntu-pi5 'sudo cat /etc/rancher/k3s/k3s.yaml' > ~/.kube/ubuntu-pi5.yaml
sed -i 's|https://127.0.0.1:6443|https://<pi-ip>:6443|' ~/.kube/ubuntu-pi5.yaml
chmod 600 ~/.kube/ubuntu-pi5.yaml
export KUBECONFIG=~/.kube/ubuntu-pi5.yaml
kubectl get nodes
```

**Done when:**

- `kubectl get nodes -o wide` from WSL2 shows the Pi as `Ready` with architecture-appropriate versions, and `kubectl get pods -A` shows system Pods `Running` or `Completed`.
- The API certificate is accepted for the name you used (no `--insecure-skip-tls-verify`).
- The kubeconfig is outside any Git repo, with mode 600.

**Hints:**

- If `ssh ... sudo cat` asks for a password, use a shell on the Pi and `scp` the file after a `sudo cp`, or `sudo chmod` it temporarily; restore the mode afterwards.
- If the memory controller is missing, read the k3s requirements for the boot parameter on your OS, edit `/boot/firmware/cmdline.txt` (a single line), reboot, and note what you changed.
- Certificate errors: check `tls-san`, then see the k3s docs on rotating the serving certificate.
- Add the k3s API port (6443/tcp) to `ufw` for your PC's address only.
- To join an agent you need the server URL and the node token from `/var/lib/rancher/k3s/server/node-token` on the Pi (see the k3s docs "Quick start" for the agent install variables).

**Stretch:** write a short note on how k3s differs from full Kubernetes on this machine: where the datastore lives (`/var/lib/rancher/k3s/server/db/`), which Pods it deployed, and how much memory the idle cluster uses (`free -h`, `kubectl top nodes` if metrics-server is running).

## Exercise 2: kubectl tour in a namespace

**Task:**

1. Create the namespace `lab` and make it the default of your context.
2. Run an `nginx` Pod (an arm64-capable image) with `kubectl run`, then inspect it with every command: `get -o wide`, `describe`, `logs`, `exec`, `port-forward`.
3. Use `kubectl explain` to find out what `spec.containers.resources` contains.
4. Break it: run a Pod with an image tag that does not exist, and read the Events.

```bash
kubectl create namespace lab
kubectl config set-context --current --namespace=lab
kubectl run web --image=nginx:stable --port=80
kubectl get pod web -o wide
kubectl describe pod web
kubectl logs web
kubectl exec -it web -- sh
kubectl port-forward pod/web 8081:80 &
curl -sI http://localhost:8081 | head -1
kubectl explain pod.spec.containers.resources
kubectl run broken --image=nginx:does-not-exist
kubectl get events --sort-by=.metadata.creationTimestamp | tail
```

**Done when:**

- `curl` through the port-forward returns `HTTP/1.1 200 OK`.
- The notes contain the Event messages for the broken Pod (`ErrImagePull` then `ImagePullBackOff`) and the explain output for `resources`.
- `kubectl get pods` shows `web` Running and `broken` not Ready, and you can say why.

**Hints:**

- Stop the port-forward with `kill %1` (or `fg` and Ctrl-C).
- Check that an image has an arm64 variant before using third-party images on the Pi; official images such as `nginx` do.
- Delete test Pods afterwards: `kubectl delete pod web broken`.

**Stretch:** generate a Pod manifest without creating it: `kubectl run web --image=nginx:stable --dry-run=client -o yaml`, and explain each top-level field.

## Exercise 3: Labels, selectors and declarative vs imperative

**Task:**

1. Create three Pods through a manifest with different labels (`app`, `tier`, `env`) and select them with `-l` and set-based selectors.
2. Apply a manifest, change it in the file and use `kubectl diff` before `kubectl apply`.
3. Change the same object imperatively (`kubectl label`, `kubectl scale` on a Deployment) and see how `kubectl apply` of the old file overwrites or ignores that.
4. Break the link between a Deployment and its Pods by changing a Pod's label and watch the ReplicaSet create a replacement.

```bash
kubectl get pods --show-labels
kubectl get pods -l app=web
kubectl get pods -l 'env in (dev,test)'
kubectl diff -f pods.yaml
kubectl apply -f pods.yaml
kubectl label pod web2 env=prod --overwrite
kubectl label pod <deployment-pod> app-            # remove the label: it leaves the ReplicaSet
kubectl get pods --show-labels -w
```

**Done when:**

- `-l` queries return exactly the Pods you expect, and you can explain each.
- `kubectl diff` showed a change before apply, and the notes say what happened to the imperative edit after the next apply.
- Removing the selecting label made a new Pod appear and left the old one orphaned (still running, no longer managed).

**Hints:**

- The Deployment's `spec.selector.matchLabels` must match its Pod template labels; it is immutable after creation.
- `kubectl diff` exits with code 1 when there are differences, which is expected.
- Clean up the orphaned Pod.

**Stretch:** add the annotation `kubernetes.io/change-cause` and see it in the rollout history in the next exercise.

## Exercise 4: Deployments, rolling updates and rollback

**Task:**

1. Create a Deployment with 3 replicas of `nginx` pinned to a specific tag (as a manifest, applied declaratively).
2. Update the image to another tag, watch `kubectl rollout status`, `kubectl get rs` and `kubectl get pods -w` in parallel.
3. Set `maxSurge: 1` and `maxUnavailable: 0` and repeat; note how the rollout differs.
4. Roll out a broken tag, see the stuck rollout, and use `kubectl rollout undo`.
5. Delete a Pod manually and watch it return.

```bash
kubectl apply -f nginx-deploy.yaml
kubectl rollout status deployment/web
kubectl get rs
# edit the image tag in the file, then:
kubectl diff -f nginx-deploy.yaml
kubectl apply -f nginx-deploy.yaml && kubectl rollout status deployment/web
kubectl rollout history deployment/web
# break it
kubectl set image deployment/web nginx=nginx:does-not-exist
kubectl rollout status deployment/web --timeout=30s
kubectl rollout undo deployment/web
kubectl rollout history deployment/web --revision=2
```

**Done when:**

- Notes show `kubectl get rs` before, during and after a rollout, with an explanation of the DESIRED, CURRENT and READY columns.
- The broken rollout kept the old Pods serving (`kubectl get pods` shows old Pods Running and a new Pod in `ImagePullBackOff`), and `rollout undo` returned to a healthy state.
- You can state in one sentence why a failed rollout did not cause downtime here, and why a missing readiness probe could still cause problems (week 8).

**Hints:**

- `kubectl rollout status` returns non-zero on timeout; useful in pipelines.
- The container name in `kubectl set image` is the name in the manifest, not the Deployment name.
- `kubectl get deployment web -o yaml` shows the effective strategy.

**Stretch:** pause a rollout with `kubectl rollout pause`, make two changes, and resume, so they roll out as one revision.

## Exercise 5: Deploy the Blazor image with manifests in Git

**Task:**

1. Make the week-5 image pullable by the Pi's k3s (registry credentials through an image pull secret, or a registry configuration for k3s).
2. Write `k8s/blazor/namespace.yaml` and `k8s/blazor/deployment.yaml` (2 replicas, labels, image by immutable tag or digest, container port, one environment variable using the `Section__Key` form) in the lab repo, and apply them.
3. Reach the app with `kubectl port-forward` from WSL2 and open it in a browser.
4. Do a rolling update to a second image build, then a failed update (non-existent tag) and a rollback, with `kubectl annotate` change-cause notes.
5. Write `k8s/blazor/README.md` with the commands you used.

```bash
kubectl apply -f k8s/blazor/
kubectl -n lab get deploy,rs,pods -o wide
kubectl -n lab port-forward deployment/blazor 8080:8080 &
curl -sI http://localhost:8080 | head -1
kubectl -n lab annotate deployment/blazor kubernetes.io/change-cause="release 1.0.1" --overwrite
kubectl -n lab rollout history deployment/blazor
kubectl -n lab describe pod -l app=blazor | sed -n '/Events/,$p'
```

**Done when:**

- `kubectl -n lab get pods` shows 2 Pods Running on the Pi, and the Pod images match the digest or tag you built.
- The notes show the history with at least three revisions (initial, update, undo) and the event lines of the failed one.
- The manifests are committed, and `kubectl diff -f k8s/blazor/` shows no differences against the cluster.
- The browser shows the Blazor app, including interactive (SignalR) pages, which works through `port-forward`.

**Hints:**

- `ErrImagePull` with "no match for platform" means the image has no arm64 variant; fix it in the week-5 pipeline.
- `exec format error` in the logs means the wrong architecture was pulled.
- Pull secret: `kubectl -n lab create secret docker-registry regcred --docker-server=... --docker-username=... --docker-password=...` and reference it in `imagePullSecrets`; do not commit that secret. Read the password from an environment variable or prompt.
- The container listens on the port set in week 5 (check the container logs and `ASPNETCORE_HTTP_PORTS`).
- Blazor Server holds a connection per user; if the second replica loses a user's circuit on reload, that is expected without session affinity (week 7).

**Stretch:** run the same Deployment with `--replicas=4`, cordon the node with `kubectl cordon`, and observe what happens to a new rollout on a single-node cluster; then uncordon.
