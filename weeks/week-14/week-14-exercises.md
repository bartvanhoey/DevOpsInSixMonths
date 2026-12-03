[← Week 14 - GitOps with Argo CD](week-14-gitops-with-argo-cd.md) | [My notes](week-14-notes.md)

# Week 14 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-14-gitops-with-argo-cd.md).

**Lab note:** this runs on k3s on the Pi (arm64, 8 GB). Argo CD plus your app fits, but watch memory with `kubectl top nodes`. If the Pi is tight, run Argo CD on a local k3s in a VM instead; the steps are the same.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Install Argo CD on k3s and log in | 1 |
| 2 | First Application with auto-sync, prune and self-heal | 2 |
| 3 | Drift and rollback with git revert | 3 |
| 4 | App-of-apps or an ApplicationSet | 4 |
| 5 | Azure DevOps Repos as source; manage the app and add-ons | 5 |

## Exercise 1: Install Argo CD on k3s and log in

**Task:**

1. Install Argo CD into the `argocd` namespace with the install manifest or Helm chart from the Argo CD documentation, pinned to a specific version that you record.
2. Wait for all pods to be ready and check that they run on arm64.
3. Install the `argocd` CLI in WSL2, log in (port-forward or Ingress), change the admin password and remove the initial secret.
4. Record the memory use of the Argo CD pods.

```bash
kubectl create namespace argocd
# install with the pinned manifest or Helm chart from the Argo CD docs, then:
kubectl -n argocd get pods
kubectl -n argocd rollout status deploy/argocd-server
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo
kubectl -n argocd port-forward svc/argocd-server 8080:443
kubectl top pods -n argocd
```

**Done when:**

- All Argo CD pods are `Running`/`Ready` and `kubectl get nodes -o wide` shows the Pi as arm64 (`uname -m` on the node gives `aarch64`).
- `argocd version` shows client and server, and `argocd app list` works (empty).
- Your notes have the version and the memory numbers.

**Hints:**

- If a pod is `Pending` or `OOMKilled`, check `kubectl describe pod` and `kubectl top nodes`.
- `argocd login localhost:8080` with the port-forward needs `--insecure` or `--grpc-web` depending on setup; check `argocd login --help`.
- Do not paste the admin password into Git or the notes.

**Stretch:** find out which Argo CD components you could disable for a lab (for example Dex) and test whether the memory drops.

## Exercise 2: First Application with auto-sync, prune and self-heal

**Task:**

1. Create a `gitops/` (or `k8s/`) folder in the lab repo with the manifests (or Kustomize base) of a small app, for example the Blazor app from earlier weeks.
2. Create an AppProject `lab` that allows only your repository and the namespaces you use.
3. Create an Application manifest, store it in Git, and apply it once with `kubectl apply`.
4. Start with manual sync, then switch to `automated` with `prune` and `selfHeal`.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: blazor-dev
  namespace: argocd
spec:
  project: lab
  source:
    repoURL: ssh://git@GIT-SERVER/path/to/repo
    targetRevision: main
    path: gitops/blazor/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: blazor-dev
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
```

```bash
argocd app get blazor-dev
argocd app sync blazor-dev
kubectl -n blazor-dev get all
```

**Done when:**

- `argocd app get blazor-dev` shows `Synced` and `Healthy`.
- Removing a manifest from Git and pushing deletes the resource from the cluster (prune), and you saw it happen.
- You can explain in your notes what happens with each of the two flags turned off.

**Hints:**

- If the Application stays `Unknown`, the repository is probably not registered or reachable yet: exercise 5 covers a private server. For a first test you may use a public or local repository.
- `argocd app diff NAME` shows what would change.
- `kubectl describe application blazor-dev -n argocd` shows sync errors in the status.

**Stretch:** add an `ignoreDifferences` rule for a field changed by a controller (for example replicas when you add a HorizontalPodAutoscaler) and test it.

## Exercise 3: Drift and rollback with git revert

**Task:**

1. **Self-heal:** change something by hand and watch Argo CD revert it.
2. **Turn self-heal off** (edit the Application in Git), repeat the change, and watch the app go `OutOfSync` without being reverted. Turn it back on.
3. **Rollback:** push a bad change (for example a wrong image tag or a failing readiness probe), see the app turn `Degraded` or `Progressing`, then fix it with `git revert` and push.

```bash
kubectl -n blazor-dev scale deploy/blazor --replicas=5
kubectl -n blazor-dev get deploy blazor -w
argocd app history blazor-dev
git revert HEAD --no-edit && git push
```

**Done when:**

- After the manual scale, the replica count returns to the value in Git without any action from you, and you noted how long it took.
- With self-heal off, the diff is visible in `argocd app diff` and the UI.
- After the revert, the app returns to `Synced` and `Healthy`, and `git log` shows the bad commit and its revert.

**Hints:**

- Argo CD polls Git on an interval, so the revert may take a few minutes; `argocd app get --refresh NAME` or a sync speeds it up.
- `argocd app rollback` does not work while auto-sync is on. Use Git instead.
- Use `kubectl get events -n blazor-dev --sort-by=.lastTimestamp` to see what happened.

**Stretch:** set up a webhook from your Git server to Argo CD (check the Argo CD webhook documentation and whether your server can reach the cluster) and measure the new reaction time.

## Exercise 4: App-of-apps or an ApplicationSet

**Task:**

1. Choose one approach and implement it.
   - **App-of-apps:** a root Application pointing to `gitops/apps/` that holds one Application manifest per component (`blazor`, `cert-manager`, `ingress-config`).
   - **ApplicationSet:** a Git directory generator over `gitops/envs/*` that generates one Application per environment overlay.
2. Use `argocd.argoproj.io/sync-wave` annotations so that CRDs and cert-manager come before resources that use them.
3. Add one `PreSync` hook Job (for example one that only prints a message) with a delete policy, and see it run during a sync.

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
```

```yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: HookSucceeded
```

**Done when:**

- Applying the root Application (or the ApplicationSet) alone creates all child Applications, and they sync.
- Deleting one child manifest in Git removes that Application (with the finalizer set up as you intended).
- The hook Job ran before the sync and was cleaned up afterwards (`kubectl get jobs -n NAMESPACE`).

**Hints:**

- ApplicationSet needs its controller, which is part of the default Argo CD install. Check the ApplicationSet documentation for the generator syntax of your version.
- Child Applications should set `metadata.finalizers` deliberately: with the resources finalizer, deleting an Application also deletes its resources.
- Waves apply within one Application. Across Applications, use separate waves on the Application manifests in app-of-apps.

**Stretch:** add a `PostSync` hook that runs a curl against the app's health endpoint and fails the sync if it does not return success.

## Exercise 5: Azure DevOps Repos as source; manage the app and add-ons

**Task:**

1. Create a read-only identity for Argo CD in Azure DevOps Server (a service account with read access to the config repo). Use either a PAT over HTTPS or an SSH key.
2. Register the repository in Argo CD. If your server uses an internal CA, add that CA to Argo CD rather than disabling verification.
3. Move the Blazor app (Helm chart or Kustomize overlays) and the add-ons (ingress configuration and cert-manager) so that all are Applications sourced from that repository.
4. Perform the demonstrations: a self-heal (manual `kubectl` change reverted) and a rollback with `git revert`, and write them up.
5. Add the Argo CD bootstrap step to `runbooks/rebuild-from-scratch.md`.

```bash
argocd repo add ssh://git@GIT-SERVER/path/to/repo --ssh-private-key-path ./argocd-deploy-key
argocd cert add-ssh --batch < known_hosts_entry.txt
argocd repo list
argocd app list
```

**Done when:**

- `argocd repo list` shows the repository as `Successful`, and `argocd app list` shows the app and add-ons `Synced` and `Healthy`.
- The identity can only read: a test push with its credentials is refused.
- Your notes contain the self-heal and revert demonstrations with timestamps or command output.

**Hints:**

- The exact repository URL form for SSH on Azure DevOps Server depends on its configuration; copy it from the repository's clone dialog.
- Argo CD can also read repository credentials from a labelled Secret (`argocd.argoproj.io/secret-type: repository`); that is also how you would manage them declaratively (do not commit it unencrypted; week 15 fixes that).
- For HTTPS with an internal CA, check `argocd cert add-tls --help`.
- cert-manager has CRDs: install them first (a lower sync wave or the chart's CRD option) or the first sync fails.
- k3s ships Traefik; if you manage the ingress through Argo CD, decide whether you manage k3s's bundled Traefik via its HelmChartConfig or install your own, and write down the choice.

**Stretch:** add an RBAC policy (in `argocd-rbac-cm`) that gives a second local user read-only access to the `lab` project, and prove they cannot sync.
