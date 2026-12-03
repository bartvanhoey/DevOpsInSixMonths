[← Week 16 - Pipeline to cluster](week-16-pipeline-to-cluster.md) | [My notes](week-16-notes.md)

# Week 16 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-16-pipeline-to-cluster.md).

**Lab note:** dev, staging and prod are namespaces on the one Pi k3s cluster here. Three copies of the app plus Argo CD and Kyverno cost memory: set small resource requests, keep staging at one replica, and watch `kubectl top nodes`. The pipeline agent must reach the registry, the config repo and the Argo CD API. **No Pi?** Any k3s works the same.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Config repo layout and a delivery-flow sketch | 1 |
| 2 | Pipeline: build, scan, sign, push, update config | 2 |
| 3 | Promotion dev, staging, prod with one approval | 3 |
| 4 | Smoke tests and automatic rollback | 4 |
| 5 | Lead-time measurement, diagram and Phase 3 review | 5 |

## Exercise 1: Config repo layout and a delivery-flow sketch

**Task:**

1. Create (or reshape) the config repo with one base and three overlays, and an Argo CD Application per environment.
2. Draw the flow on paper or in text first: repositories, identities, registry, Argo CD, and where the approval sits.
3. Verify the overlays render before you automate anything.

```text
config-repo/
├── apps/blazor/
│   ├── base/
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── prod/
└── argocd/
    ├── blazor-dev.yaml
    ├── blazor-staging.yaml
    └── blazor-prod.yaml
```

```bash
kubectl kustomize apps/blazor/overlays/prod | head -40
argocd app list
```

**Done when:**

- Each overlay renders and differs from the others only in what you intend (namespace, replicas, hostname, image reference).
- Three Applications exist, are `Synced` and `Healthy`, and each points at its own overlay path.
- You have a written list of identities: who reads the config repo (Argo CD), who writes it (the pipeline), who approves.

**Hints:**

- If you use Helm instead of Kustomize, use one `values-ENV.yaml` per environment and the same chart.
- Pin the image by digest in the overlays when you can: `image@sha256:...`.
- Use a different ingress hostname per environment so they do not collide.

**Stretch:** add ResourceQuota and a default-deny NetworkPolicy to staging and prod namespaces.

## Exercise 2: Pipeline: build, scan, sign, push, update config

**Task:**

1. In the app repo create a multi-stage pipeline from your templates: `Test`, `BuildScanSign` (multi-arch buildx push, Trivy, Syft, cosign by digest), and `UpdateConfig`.
2. In `UpdateConfig`, clone the config repo with a dedicated scoped credential, set the new image reference in the dev overlay, commit and push. Make the step safe to re-run.
3. Run it for a trivial change in the app and watch Argo CD deploy it to dev.

```bash
# sketch of the update step, adapt to your repo URLs and credential handling
git clone ssh://git@GIT-SERVER/path/to/config-repo config && cd config
(cd apps/blazor/overlays/dev && kustomize edit set image blazor=REGISTRY/blazor@"$IMAGE_DIGEST")
git config user.name "pipeline-bot" && git config user.email "pipeline-bot@example.invalid"
git add -A
git diff --cached --quiet || git commit -m "dev: deploy blazor $BUILD_SOURCEVERSION [skip ci]"
git pull --rebase && git push
```

**Done when:**

- A push to the app repo's main branch leads, without manual steps, to a new pod in `blazor-dev` running the new image digest (`kubectl -n blazor-dev get deploy blazor -o jsonpath='{.spec.template.spec.containers[0].image}'`).
- The config commit is authored by the bot identity and the commit message links to the source commit.
- The credential has write access to the config repo only (try it on another repo to prove the refusal), and it is stored as a secret.
- Re-running the pipeline for the same commit does not fail and does not create an empty commit.

**Hints:**

- Do not echo the credential. Map it to environment variables or use an SSH key from secure files; check which your server's pipeline version supports.
- Make sure the config repo does not trigger the app pipeline (no trigger there, or a path filter).
- If `cosign sign` fails in the pipeline, check the key and password variables are mapped explicitly into the step's `env:`.
- Kyverno should accept the image because it is signed; if it rejects, `kubectl describe` the ReplicaSet for the admission message.

**Stretch:** replace the direct commit by a pull request created through the Azure DevOps REST API for your server version, auto-completed after checks pass.

## Exercise 3: Promotion dev, staging, prod with one approval

**Task:**

1. Add stages `DeployStaging` and `DeployProd` as deployment jobs with `environment: blazor-staging` and `environment: blazor-prod`. Add an **Approvals** check only on `blazor-prod`.
2. Each stage commits the same image digest into its overlay in the config repo, then waits for Argo CD to report `Synced` and `Healthy`.
3. Create a read-only Argo CD token (or account) for the pipeline and use it for the wait step.
4. Run a full promotion and confirm that production got the same digest as dev.

```bash
argocd app wait blazor-staging --sync --health --timeout 300
argocd app wait blazor-prod --sync --health --timeout 300
for e in dev staging prod; do
  kubectl -n blazor-$e get deploy blazor -o jsonpath="$e: {.spec.template.spec.containers[0].image}{'\n'}"
done
```

**Done when:**

- Dev and staging deploy without a human; production waits for the approval and proceeds only after it.
- The three environments show the same image digest after the run.
- The pipeline stage fails (red) if Argo CD does not become healthy within the timeout.
- The Argo CD credential used by the pipeline cannot delete or edit applications (test it).

**Hints:**

- Run `argocd` in the pipeline with `--grpc-web` or the right server flags for your ingress; check `argocd login --help`. Store the token as a secret variable.
- Argo CD polls Git on an interval; trigger a refresh in the pipeline (`argocd app get NAME --refresh`) so the wait is not just polling delay.
- The approval gate must be on the environment, and branch policies should stop people from changing the pipeline definition to bypass it.

**Stretch:** make production promotion a pull request in the config repo instead, with the PR review as the approval, and compare the two for audit trail and speed.

## Exercise 4: Smoke tests and automatic rollback

**Task:**

1. Add a smoke test script `tests/smoke.sh` (with `set -euo pipefail`) that checks the health endpoint and the home page (HTTP 200 and the expected version string) for a given base URL, with a few retries.
2. Run it after each environment's sync-and-health wait.
3. On failure, add a step with `condition: failed()` that reverts the config commit and pushes, then waits for Argo CD to return to `Healthy`.
4. Test the rollback: deploy a deliberately broken version (a bad readiness endpoint or crash on start) to dev.

```bash
#!/usr/bin/env bash
set -euo pipefail
base="$1"; expected="$2"
for i in 1 2 3 4 5; do
  if curl -fsS "$base/healthz" >/dev/null && curl -fsS "$base/" | grep -q "$expected"; then
    echo "smoke ok"; exit 0
  fi
  sleep 5
done
echo "smoke failed" >&2; exit 1
```

**Done when:**

- A good deploy passes the smoke test and the stage is green.
- A broken deploy makes the stage fail, the revert commit appears in the config repo, and the environment returns to the previous digest, `Synced` and `Healthy`, without manual action.
- You timed the failure-to-recovered period for your notes (a time-to-restore data point).

**Hints:**

- Make the app expose a version string (for example in a footer or `/version` endpoint) so the test can tell old pods from new.
- Use `shellcheck` on the script.
- Reverting only the last config commit is safe because the config repo is changed by the pipeline only. If others commit too, revert by commit id, not by position.
- If the rollout never starts because Kyverno or a probe blocks it, the failure is caught by the wait step: that also counts as a valid failure path.

**Stretch:** sketch a preview environment: an ApplicationSet with a pull request generator or a pipeline that creates and deletes a namespace for a PR, and decide what limits (quota, lifetime) it needs on an 8 GB Pi.

## Exercise 5: Lead-time measurement, diagram and Phase 3 review

**Task:**

1. Make three or more real changes to the app and push each through to production. For each record: commit time, pipeline start and end per stage, config commit time, time Argo CD reported healthy, smoke test end and the approval wait.
2. Compute the lead time (commit to healthy in production) with and without the approval wait, and the median.
3. Put these next to your week 1 baseline in `docs/dora-baseline.md`, with a short comparison and its caveats.
4. Create `docs/delivery-flow.md` with a Mermaid diagram and a paragraph per stage.
5. Tick the Phase 3 self-check in the week file and order the USB SSD for week 17.

```bash
git log -1 --format=%cI                       # commit time, ISO 8601
argocd app get blazor-prod -o json | jq '.status.operationState.finishedAt, .status.health.status'
date -u -d "2026-01-01T10:05:00Z" +%s          # convert timestamps to seconds to subtract
```

```mermaid
flowchart LR
  dev[Developer] -->|push| app[App repo]
  app --> pipe[Azure DevOps pipeline]
  pipe -->|build, scan, SBOM, sign| reg[(Registry)]
  pipe -->|update image digest| cfg[Config repo]
  cfg -->|pull| argo[Argo CD]
  argo --> d[dev]
  argo --> s[staging]
  argo -->|after approval| p[prod]
  pipe -->|smoke test, revert on failure| cfg
```

**Done when:**

- A table in `docs/dora-baseline.md` shows the week 1 lead time and the new one with its segments, sample size and how it was measured.
- The Mermaid diagram matches what really exists (compare it with your pipeline YAML), and the Markdown file renders it on your Git host or editor preview.
- All items of the Phase 3 self-check are ticked or have an open item written down.
- The USB SSD is ordered, or you have it already.

**Hints:**

- The Azure DevOps REST API (check its version for your server) gives run and stage timestamps; the Git log gives commit times. Script the extraction so you can repeat it in week 26.
- If the approval wait dominates, say so and also report the technical lead time without it. Both numbers are honest.
- Keep node names and labels in the diagram generic: it should still be correct after you change tools.

**Stretch:** automate the lead-time report as a pipeline step that appends the run's numbers to a CSV in the config or docs repo, so the data collects itself for later weeks.
