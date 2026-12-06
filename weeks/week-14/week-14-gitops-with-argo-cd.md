[← Week 13](../week-13/week-13-cloud-init-packer-and-golden-images.md) | [Overview](../../README.md) | [My notes](week-14-notes.md) | [Exercises](week-14-exercises.md) | [Week 15 →](../week-15/week-15-secrets-and-supply-chain-security.md)

# Week 14 - GitOps with Argo CD

*Phase 3: Infrastructure as code and GitOps (Weeks 11-16)*

- [ ] **Done**

**Goal:** Let Git be the source of truth for the cluster: Argo CD pulls the desired state from a repository, applies it, and corrects drift on its own.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-14-exercises.md](week-14-exercises.md); your results and write-ups go in [week-14-notes.md](week-14-notes.md).

**Reading:**

- The [OpenGitOps principles](https://opengitops.dev/) (the four principles, short).
- The Argo CD documentation: [Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/), [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/), [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/), [Sync Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/) and [Resource Hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_hooks/), [ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/), and the [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/) and [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/) pages.
- The Argo CD documentation on [private repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/) and on [RBAC configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).
- The [Flux documentation](https://fluxcd.io/flux/) overview, to compare the two tools.
- *[The DevOps Handbook](https://itrevolution.com/product/the-devops-handbook-second-edition/)*: the chapters on deployment pipelines and release patterns.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | GitOps principles, Argo CD vs Flux, install | 1.5 h | 1 |
| 2 | Applications, sync policies, health and status | 1.5 h | 2 |
| 3 | Drift, self-heal and rollback by git revert | 1 h | 3 |
| 4 | Structure: app-of-apps, ApplicationSets, waves, hooks | 1.5 h | 4 |
| 5 (weekend) | Manage the Blazor app and add-ons from Git | 2 h | 5 + deliverable |

## Session 1: Principles, tools and install (Exercise 1)

- **The four GitOps principles:** the desired state is **declarative**, **versioned and immutable** (Git history), **pulled automatically** by an agent in the cluster, and **continuously reconciled** (drift is corrected, not just reported).
- **Push vs pull:** a pipeline that runs `kubectl apply` needs cluster credentials outside the cluster and does not notice drift. In GitOps the cluster pulls, so the pipeline only needs write access to Git.
- **Argo CD vs Flux:** both implement GitOps and both are mature CNCF projects. Argo CD has a web UI and a clear Application model, which makes it good for learning and visibility. Flux is more composable and controller-based, with native SOPS support and no UI by default. This plan uses Argo CD; Flux is an equally valid choice, and what you learn here transfers.
- **Install on k3s:** create the `argocd` namespace and install it from the project's install manifest or Helm chart (see the Argo CD installation documentation for the current one, and use a pinned version). The standard (non-HA) install is right for the lab. The official images are published for arm64; verify with `kubectl get pods -n argocd` that everything starts on the Pi.
- **Footprint on an 8 GB Pi:** Argo CD runs several pods (server, repo-server, application controller, Redis, plus Dex and ApplicationSet controller in the default install). Check the real cost with `kubectl top pods -n argocd` and `kubectl top nodes`, and write it down; later weeks add Prometheus and friends. You can scale down or disable components you do not use (check the docs for what is safe).
- **Access:** the initial admin password is in the secret `argocd-initial-admin-secret`. Reach the UI with `kubectl port-forward` or an Ingress (week 7). Install the `argocd` CLI and log in. After first login, change the password and delete the initial secret.

**Write down:** the Argo CD version, the pods it runs and their memory use.

## Session 2: Applications and sync (Exercise 2)

- An **Application** is a custom resource that says: take this path in this repository at this revision and make it exist in this cluster and namespace. Key fields: `spec.project`, `spec.source` (`repoURL`, `targetRevision`, `path`), `spec.destination` (`server`, `namespace`) and `spec.syncPolicy`.
- An **AppProject** limits what an Application may do: which repositories, which destination clusters and namespaces, and which resource kinds. Create a project for the lab instead of using `default` for everything.
- **Sync policy:**
  - Manual sync: Argo CD shows `OutOfSync` and waits for you.
  - `automated`: Argo CD syncs when Git changes. Add `prune: true` to delete resources removed from Git and `selfHeal: true` to revert manual changes in the cluster.
  - `syncOptions` such as `CreateNamespace=true` are common.
- **Two statuses:** *Sync status* (does the cluster match Git: `Synced` or `OutOfSync`) and *health status* (is it working: `Healthy`, `Progressing`, `Degraded`, `Missing`). An app can be Synced and Degraded.
- **Refresh interval:** Argo CD polls the repository on an interval (a few minutes by default). A webhook from your Git server makes it immediate; for the lab, polling or `argocd app sync` is fine.
- **Pitfalls:** `prune` is powerful, test it on a throwaway app first. Resources Argo CD does not own are not pruned. Fields mutated by controllers (for example replica counts managed by an autoscaler) show up as diffs; handle them with `ignoreDifferences`.

**Write down:** the YAML of one Application and what each sync policy flag does.

## Session 3: Drift, self-heal and rollback (Exercise 3)

- **Drift demo:** with `selfHeal: true`, run `kubectl scale deployment APP --replicas=5` or edit a label by hand and watch Argo CD revert it. With selfHeal off, the app turns `OutOfSync` and stays that way.
- **Rollback in GitOps is a git operation.** `git revert COMMIT` and push; Argo CD applies the previous state. The history shows who changed what and why. `argocd app rollback` only works when automated sync is off, and the next sync overwrites it, so it is not the GitOps way.
- **Config repo vs app repo:** keeping Kubernetes manifests in a separate config repo has benefits:
  - Config changes (a new image tag, a replica count) do not trigger application builds.
  - Different access control: developers write code, a pipeline or reviewers write config.
  - A clean audit trail of what was deployed. Cost: two repos to keep in sync, which week 16 automates.
- For the lab you may start with a folder in `devops-platform-lab` (for example `k8s/`) and split later.

**Write down:** the commands you used to cause drift, what Argo CD did, and the git commands you used to roll back.

## Session 4: Structure at scale (Exercise 4)

- **App-of-apps:** one root Application points to a directory of Application manifests, each of which deploys something. Bootstrapping a cluster becomes "apply one manifest, Argo CD does the rest".
- **ApplicationSet:** a controller that generates Applications from a template and a generator (a list, a Git directory layout, clusters). A Git directory generator over `apps/*` gives you one Application per directory, which suits dev, staging and prod overlays.
- **Sync waves:** the annotation `argocd.argoproj.io/sync-wave` orders resources within a sync (lower waves first). Use it for things like CRDs before custom resources, or the database before the app.
- **Hooks:** resources with the annotation `argocd.argoproj.io/hook` (`PreSync`, `Sync`, `PostSync`, `SyncFail`) run at those points. A `PreSync` Job for database migrations and a `PostSync` smoke test are classic uses. Add a hook delete policy so the Jobs are cleaned up.
- **Helm and Kustomize:** Argo CD renders Helm charts (values in the Application or a values file in Git) and Kustomize directories itself and applies the result. Pin chart versions. A Helm release is not created in the cluster in the usual way (Argo CD uses `helm template`), so `helm list` will not show it.
- **RBAC and SSO (overview):** Argo CD has its own RBAC policy (`argocd-rbac-cm`) mapping users or groups to roles for projects and applications. SSO is usually OIDC (the bundled Dex or direct OIDC). In the lab, local users are enough; know where the config lives, and plan an OIDC login if your organisation has an identity provider.

**Write down:** one case where you would use a sync wave and one where you would use a hook.

## Session 5 (weekend): Azure DevOps as the Git source and the full setup (Exercise 5)

- **Connect to Azure DevOps Server Repos:** register the repository in Argo CD (UI, CLI `argocd repo add`, or a labelled Secret in the `argocd` namespace). Two options:
  - **HTTPS with a PAT:** username is any non-empty string or your user, password is a personal access token with read-only Code scope. Simple, but the token expires.
  - **SSH key:** a deploy key pair; add the public key to a service account in Azure DevOps and the private key to Argo CD. Add the server's host key to Argo CD's known hosts (the CLI has `argocd cert add-ssh`). Check that SSH is enabled on your server and which URL form it uses.
- **Internal CA:** an on-prem server often has a certificate from an internal CA. For HTTPS either add that CA to Argo CD's TLS certificates (`argocd cert add-tls`) or, for a quick lab test only, skip verification. Do not leave verification off.
- **Use a read-only, dedicated identity** for Argo CD. It never needs write access.
- **What to manage:** the Blazor app from week 10 (Helm chart or Kustomize overlay) and the add-ons (Traefik configuration or ingress, cert-manager) as Applications, ideally via app-of-apps. Add-ons first (sync waves or separate Applications), then the app.
- **Bootstrap vs Argo CD itself:** Argo CD can manage its own installation too, but keep the initial install as a documented manual step in your rebuild runbook (week 13).

## Deliverable

The Blazor app and the platform add-ons (ingress, cert-manager) managed by Argo CD from a Git repository (Azure DevOps Repos or the lab repo), with a recorded demonstration of self-heal (manual `kubectl` change reverted) and a rollback with `git revert`. Update `runbooks/rebuild-from-scratch.md` with the Argo CD bootstrap step.

## What you should be able to explain at the end of the week

- The four GitOps principles and why pull beats push for cluster access.
- What an Application and an AppProject are, and what `automated`, `prune` and `selfHeal` do.
- The difference between sync status and health status.
- Why rollback is a `git revert` in GitOps.
- How Argo CD authenticates to an on-prem Git server and why it should be read-only.

---

[← Week 13](../week-13/week-13-cloud-init-packer-and-golden-images.md) | [Overview](../../README.md) | [My notes](week-14-notes.md) | [Exercises](week-14-exercises.md) | [Week 15 →](../week-15/week-15-secrets-and-supply-chain-security.md)
