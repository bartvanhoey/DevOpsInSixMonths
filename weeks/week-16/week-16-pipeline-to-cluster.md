[← Week 15](../week-15/week-15-secrets-and-supply-chain-security.md) | [Overview](../../README.md) | [My notes](week-16-notes.md) | [Exercises](week-16-exercises.md) | [Week 17 →](../week-17/week-17-metrics-with-prometheus.md)

# Week 16 - Pipeline to cluster

*Phase 3: Infrastructure as code and GitOps (Weeks 11-16)*

- [ ] **Done**

**Goal:** Tie Phase 3 together: a commit to the app repo becomes a signed image, a change in the config repo, a sync by Argo CD and a verified deployment, promoted through environments with one approval gate, and you measure how long it takes.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-16-exercises.md](week-16-exercises.md); your results and write-ups go in [week-16-notes.md](week-16-notes.md).

**Reading:**

- *[Accelerate](https://itrevolution.com/product/accelerate/)*: the chapters on technical practices (continuous delivery) and on measurement, to revisit lead time.
- *[The DevOps Handbook](https://itrevolution.com/product/the-devops-handbook-second-edition/)*: the chapters on deployment pipelines and automated testing.
- The Azure DevOps documentation: [multi-stage pipelines](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/), [environments with approvals and checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals), and the [REST API](https://learn.microsoft.com/en-us/rest/api/azure/devops/) for pull requests and repositories (for your server's version).
- The Argo CD documentation: `argocd app wait`, [sync options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/) and [notifications](https://argo-cd.readthedocs.io/en/stable/operator-manual/notifications/) (overview).
- Your own week 1 DORA baseline (`docs/dora-baseline.md`) and the week 2 pipeline templates.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Design the flow and the repository split | 1 h | 1 |
| 2 | Pipeline: build, scan, sign, push, update the config repo | 2 h | 2 |
| 3 | Promotion across environments with an approval | 1.5 h | 3 |
| 4 | Smoke tests, rollback, preview environments | 1.5 h | 4 |
| 5 (weekend) | Lead-time measurement, diagram, Phase 3 review | 1.5-2 h | 5 + deliverable |

## Session 1: Design the flow (Exercise 1)

- **The flow, end to end:** commit to the app repo, then the pipeline runs tests, builds the multi-arch image (week 5), scans, generates the SBOM and signs it (week 15), pushes it, and updates the image reference in the config repo. Argo CD (week 14) notices the config change and syncs. A smoke test confirms the new version is healthy. Promotion moves the same image digest to the next environment.
- **Two repos:** the app repo (code, Dockerfile, pipeline) and the config repo (Kubernetes manifests, Helm values or Kustomize overlays). The pipeline never touches the cluster; its only write access is to the config repo.
- **Build once, promote the same artifact.** The image is built one time and identified by its digest (or an immutable tag such as the commit SHA). Staging and production receive the same bits; only configuration differs. Never rebuild for production.
- **Environments:** separate namespaces (`blazor-dev`, `blazor-staging`, `blazor-prod`) on the Pi cluster, each with a Kustomize overlay or Helm values file in the config repo. A real production would be a separate cluster; on one Pi, namespaces plus quotas and NetworkPolicies are the lab substitute. Say so in your documentation.
- **Where the one approval lives:** a human approval before production, as an Azure DevOps environment approval on the pipeline stage that writes the production overlay. Dev and staging are automatic.

**Write down:** a first sketch of the flow with the repositories, the identities and the approval point.

## Session 2: The pipeline (Exercise 2)

- Reuse your week 2 templates and week 5 and 15 steps: test, `docker buildx build` for `linux/amd64,linux/arm64` with push, scan and SBOM, sign by digest. Output the digest as a pipeline variable.
- **Updating the config repo:** the last stage checks out the config repo, edits the tag or digest and commits.
  - For Kustomize: `kustomize edit set image`. For Helm values: `yq -i '.image.tag = "NEW"' values-dev.yaml`.
  - **Direct commit** to the dev overlay is fine (it is a bot change, auditable in Git). **Pull request** for staging and production gives review and a gate.
  - Pull requests from the pipeline can be created through the Azure DevOps REST API (check the API version for your server) or the `az repos` command if the Azure DevOps CLI extension supports your server.
- **A scoped credential:** a dedicated service account (or PAT) with write access to the config repo only, not the whole collection. Store it as a secret variable or in a variable group and use it for the push. Give it a short lifetime and rotate it. Do not use the build service identity with broad rights.
- **Avoid loops:** the app repo triggers the pipeline, the config repo has no pipeline trigger on that path (or use a path filter), so the update commit does not start a build. Use `[skip ci]` in the commit message as a second guard, if your server version honours it.
- **Idempotence:** if a re-run produces the same tag, the commit has no changes; handle that without failing (`git diff --quiet || git commit`).
- **Alternative (overview):** Argo CD Image Updater can watch a registry and write the new tag to Git itself. It removes the pipeline write step but adds a component and hides the change from the pipeline log. Know it exists.
- **Pitfall:** concurrent pipelines pushing to the same config repo cause push conflicts. Use `git pull --rebase` and a retry, or serialise the stage.

**Write down:** the identity the pipeline uses for the config repo, its permissions and how it is rotated.

## Session 3: Promotion (Exercise 3)

- **Dev:** automatic on every main build. **Staging:** automatic after dev is healthy, with a smoke test. **Production:** the single approval gate.
- **Mechanics:** the pipeline's `Deploy-Staging` and `Deploy-Prod` stages are deployment jobs with `environment:` set (Azure DevOps environments, where the prod environment has an approval check). Each stage commits the same digest into that environment's overlay in the config repo. The environment adds an audit trail and the approval; Argo CD does the actual deployment.
- **Wait for the result:** the stage should not finish when the commit is pushed, but when Argo CD reports the app `Synced` and `Healthy` at the new revision. `argocd app wait NAME --health --sync --timeout SECONDS` does this, and needs a read-only Argo CD token for CI. Do not give the pipeline cluster-admin.
- **Promotion by Git:** an alternative is promotion by pull request from one overlay to the next, with the approval being the PR review. Pick the one that matches your organisation's process.
- **Overview, why not branch-per-environment:** long-lived environment branches drift and make merges painful. Folders or overlays on one branch are easier to compare and review.

**Write down:** exactly which file each stage changes and who or what approves it.

## Session 4: Smoke tests, rollback, previews (Exercise 4)

- **Smoke test:** a short check that the deployed version works: the health endpoint returns success, the home page returns 200 and contains the expected version string, one key call works. Run it from the pipeline against the environment's URL. Keep it under a minute, deterministic and with no side effects.
- **Failing health checks:** Kubernetes already refuses to route traffic to pods that fail readiness (week 8) and a rolling update halts when new pods never become ready; Argo CD then shows `Degraded` or `Progressing`. Your pipeline's `argocd app wait` times out and fails the stage.
- **Automatic rollback in a GitOps flow:** the pipeline's failure step does a `git revert` of the config commit and pushes it, and Argo CD returns to the last good state. Record that in the run summary and notify (week 21 will turn this into alerts). For canary or blue/green with automatic analysis, see Argo Rollouts (week 24 overview); this week's version is the simple revert.
- **Preview environments (overview):** per pull request, an ephemeral namespace with the PR's image (an Argo CD ApplicationSet with a pull request generator, or a pipeline that creates and deletes a namespace). Valuable for UI review. On an 8 GB Pi they cost memory: limit them with quotas and a short lifetime. Know the pattern; implementing it is a stretch.
- **Pitfall:** a smoke test that hits the old pods during a rolling update gives a false pass. Wait for sync and health first, then test, and test for the new version string.

**Write down:** your smoke test checks and the rollback trigger.

## Session 5 (weekend): Measure, document, review (Exercise 5)

- **Lead time end to end:** time from the commit (or merge) timestamp to the moment the production app is healthy at that revision, measured from pipeline and Git data. Run it for at least three changes, and report the median and the spread. Split it into segments: build and test, scan and sign, config update, Argo sync, smoke test, approval wait. The approval wait is usually the largest part, so show lead time with and without it.
- **Compare with week 1:** put the new numbers next to the baseline in `docs/dora-baseline.md`. Be honest about what is comparable: the lab is not your production service, but the method is. Also note deployment frequency potential and how rollback shortens time to restore.
- **Diagram:** keep it in `docs/delivery-flow.md` using a fenced `mermaid` block, which Markdown viewers that support Mermaid render. Include repositories, pipeline stages, registry, Argo CD, environments and the approval.
- **End of Phase 3: self-check.** Tick each only when you did it:
  - [ ] I can recreate the VPS from Git with a pipeline and remote state (weeks 11 and 12).
  - [ ] I can rebuild the Pi or a fresh server from cloud-init and Ansible in one documented sequence (week 13).
  - [ ] Argo CD reconciles the cluster from Git, and I demonstrated self-heal and revert (week 14).
  - [ ] No plaintext secret is in Git, and I know where my keys live (week 15).
  - [ ] Images are scanned, have an SBOM, are signed and the cluster rejects unsigned ones (week 15).
  - [ ] A commit reaches production without manual steps except one approval, and I have timed it (week 16).
- **Buy the USB SSD now.** Week 17 starts Prometheus and migrates k3s data to a USB 3 SSD (240-256 GB), because Prometheus, Loki and Tempo write constantly and an SD card is too slow and wears out. Order it this week so it is here for week 17; check that your adapter or enclosure works with the Pi 5's USB 3 ports.

## Deliverable

Commit-to-production in the lab, fully automated with one approval gate: the pipeline builds, scans and signs a multi-arch image, updates the config repo, Argo CD deploys through dev and staging to prod with smoke tests and a revert on failure. A Mermaid diagram of the flow in `docs/delivery-flow.md` and a lead-time measurement compared with the week 1 DORA baseline.

## What you should be able to explain at the end of the week

- Why you build once and promote the same digest.
- Why the pipeline only writes to Git and how its credential is scoped.
- Where the single approval sits and how the pipeline waits for Argo CD.
- How a failed health check turns into a rollback.
- What your lead time is, which segment dominates and what you would change first.

---

[← Week 15](../week-15/week-15-secrets-and-supply-chain-security.md) | [Overview](../../README.md) | [My notes](week-16-notes.md) | [Exercises](week-16-exercises.md) | [Week 17 →](../week-17/week-17-metrics-with-prometheus.md)
