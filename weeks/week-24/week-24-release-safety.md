[Overview](../../README.md) | [My notes](week-24-notes.md) | [Exercises](week-24-exercises.md) | [← Week 23](../week-23/week-23-incident-response-and-postmortems.md) | [Week 25 →](../week-25/week-25-chaos-backups-and-capacity.md)

# Week 24 - Release safety

*Phase 5: SRE practice (Weeks 22-26)*

- [ ] **Done**

**Goal:** Ship changes with a small blast radius and a fast way back: progressive delivery that stops itself on bad metrics, and database changes that never need downtime.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-24-exercises.md](week-24-exercises.md); your results and write-ups go in [week-24-notes.md](week-24-notes.md).

**Reading:**

- *[Accelerate](https://itrevolution.com/product/accelerate/)*: the chapters on technical practices and on change approval, to connect release safety to change failure rate.
- *[The Site Reliability Workbook](https://sre.google/workbook/table-of-contents/)* (Google, free online): the chapter on [Canarying Releases](https://sre.google/workbook/canarying-releases/).
- The Argo Rollouts documentation: [Concepts](https://argo-rollouts.readthedocs.io/en/stable/concepts/), the [canary strategy](https://argo-rollouts.readthedocs.io/en/stable/features/canary/) and the [Analysis](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/) section (check the version you install).
- The Microsoft documentation on [EF Core migrations](https://learn.microsoft.com/en-us/ef/core/managing-schemas/migrations/applying), in particular applying migrations in production and migration bundles.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Deployment strategies and rollbacks | 1 h | 1 |
| 2 | Argo Rollouts: install and a first canary | 2 h | 2 |
| 3 | Analysis against Prometheus and auto-abort | 1.5 h | 3 |
| 4 | Feature flags and backwards compatibility | 1 h | 4 |
| 5 (weekend) | Expand/contract migration in three releases | 2-3 h | 5 + 6 + deliverable |

## Session 1: Deployment strategies and rollbacks (Exercise 1)

- **Rolling update:** replace pods gradually (the Kubernetes default). Simple, no extra capacity, but old and new versions run side by side, and a rollback is another rolling update. Readiness probes and `maxUnavailable`/`maxSurge` control the pace.
- **Blue/green:** run the new version fully next to the old one, then switch traffic at once. Instant switch back, but double capacity and shared state (the database) must work for both versions. On an 8 GB Pi, double capacity is a real cost.
- **Canary:** send a small share of traffic to the new version, watch the metrics, then increase. The blast radius is the canary share.
- **Shadow (mirroring):** copy real traffic to the new version and discard its responses. Safe for users, but side effects (writes, emails) must be avoided.
- **Health-gated rollouts:** a release only continues when probes and metrics are healthy. Readiness gates the pod, analysis gates the release.
- **Rollbacks, two kinds:**
  - **Argo CD revert:** revert the commit in Git and let Argo CD sync. Git stays the truth. This is the normal rollback in GitOps and leaves an audit trail. Avoid "rollback" buttons in the UI that leave the cluster different from Git, since self-heal or the next sync may undo them.
  - **Rollouts abort:** stops the in-progress release and returns traffic to the stable version immediately, without a Git change. Then fix Git so that it matches (revert the commit), or Argo CD will want to roll forward again.
- **Release checklist** (keep it short): migration compatible with the previous version, flag state known, dashboards and the SLO budget checked (do not release on a spent budget, week 22), rollback path named, someone watching the first 15 minutes.
- **Change failure rate:** the DORA metric from week 1. Safer releases should lower it and also make deployments less scary, which raises frequency.

**Write down:** for the main app, which strategy fits and why, and what the rollback is for each kind of change (code, config, schema).

## Session 2: Argo Rollouts, install and a first canary (Exercise 2)

- **What it is:** a controller and a `Rollout` custom resource that replaces `Deployment` for the app and adds canary and blue/green strategies with steps, pauses and analysis. A kubectl plugin (`kubectl argo rollouts`) shows and controls rollouts. Install both following the official docs for the current version.
- **Arm64 and footprint:** check that the controller image and plugin you install have arm64 builds (the Pi is `aarch64`), and check the controller's CPU and memory with `kubectl top pods` after installing. Compare it with the room left on the Pi from your week 17-21 setup. If it is too heavy, note that in your findings.
- **Convert the app** by changing `kind: Deployment` to `kind: Rollout`, `apiVersion` to `argoproj.io/v1alpha1`, and adding a strategy. The pod template stays the same. In Helm or Kustomize, make it a small template change.

```yaml
spec:
  strategy:
    canary:
      steps:
        - setWeight: 20
        - pause: {duration: 2m}
        - setWeight: 50
        - pause: {duration: 2m}
```

- **Traffic split:** without a traffic router, the canary share is approximated by the number of pods (20% of 5 replicas is one pod). Exact percentages need an ingress or service mesh integration. The Argo Rollouts documentation lists the supported routers; check whether it supports your ingress controller before you rely on it.
- **Argo CD integration:** Argo CD understands Rollouts' health. A paused rollout shows as progressing or suspended until it is promoted or the pause ends; treat that as expected.
- **Useful commands:**

```bash
kubectl argo rollouts get rollout <name> -n <ns> --watch
kubectl argo rollouts promote <name> -n <ns>
kubectl argo rollouts abort <name> -n <ns>
kubectl argo rollouts retry rollout <name> -n <ns>
kubectl argo rollouts undo <name> -n <ns>
```

- **Pitfalls:** a canary on a single replica is not a canary; a metric with no traffic gives no signal (generate traffic during the test); forgetting that Argo CD will re-sync a manual abort or promote if Git says otherwise.

**Write down:** the controller's memory and CPU on the Pi and whether the images are arm64.

## Session 3: Analysis against Prometheus (Exercise 3)

- **AnalysisTemplate:** defines one or more metrics, each with a provider query, an interval, a count, and success or failure conditions. The Prometheus provider queries your Prometheus; the address is the in-cluster service URL. An `AnalysisRun` is an instance created during a rollout step or in the background.
- **Use the SLIs from week 22.** The canary is judged by the same definition of good as production. Example shape (check field names against the Argo Rollouts documentation for your version):

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: error-ratio
spec:
  metrics:
    - name: error-ratio
      interval: 30s
      count: 5
      failureLimit: 1
      successCondition: result[0] < 0.01
      provider:
        prometheus:
          address: http://<prometheus-service>.<ns>.svc:9090
          query: |
            sum(rate(http_server_request_duration_seconds_count{job="blazor-app",http_response_status_code=~"5.."}[2m]))
            /
            sum(rate(http_server_request_duration_seconds_count{job="blazor-app"}[2m]))
```

- **Restrict the query to the canary pods.** A ratio over all pods is dominated by the stable version. Use a label that differs between canary and stable pods (the Rollouts controller adds a pod template hash label to pods of each ReplicaSet; check which label you can use) or a separate canary service. Otherwise the analysis never notices a bad canary.
- **Empty results:** a query that returns nothing (no traffic) fails or errors the metric depending on settings; decide what you want and test it.
- **Wiring it in:** add an `analysis` step to the canary steps, or run it in the background for the whole rollout. If the analysis fails, the rollout aborts automatically and traffic goes back to stable.
- **Test the failure on purpose.** Ship a version that returns errors on a flag or an endpoint (for example `/fail` with a 500, or a config value that makes a share of requests fail) and watch the rollout abort. A safety mechanism you have never seen trigger is not tested.
- **Pitfalls:** thresholds too tight (aborts on noise) or too loose (never aborts); analysis intervals longer than the step pauses; forgetting traffic generation in the lab (use a loop of `curl` or `hey`).

**Write down:** the query, the thresholds, and how long the abort took from the start of the bad canary.

## Session 4: Feature flags and backwards compatibility (Exercise 4)

- **Feature flag:** deploy code switched off, then enable it separately. This separates deploy from release: you can turn a risky feature off without a rollout, and enable it for a few users first.
- **ASP.NET Core options:** the `Microsoft.FeatureManagement` library reads flags from configuration (section `FeatureManagement`) and offers `IFeatureManager`, the `[FeatureGate]` attribute and a Razor tag helper. A plain boolean in `appsettings` or an environment variable bound through the options pattern is a fine start. Check the package documentation for the current API.
- **Where the flag lives:** in config delivered through Git (ConfigMap via Helm or Kustomize) means a flag flip is also a commit and an Argo CD sync, with history. That is slower than a flag service but fits GitOps.
- **Flag hygiene:** every flag has an owner and a removal date. Remove a flag after full rollout: old flags become untested code paths. List flags in the repo (`docs/feature-flags.md`) with their state. Treat a flag as a risk: two flags in the same area give four combinations.
- **Backwards-compatible APIs and messages:** during a rolling or canary release both versions run at once, and clients cache old pages. Rules: add optional fields instead of changing or removing them; never change the meaning of an existing field; be liberal in what you accept; remove only after no client uses it (check logs or metrics); version the API when you must break it.
- **Blazor note:** a Blazor WebAssembly client may be cached and talk to a newer server. A Blazor Server circuit is tied to the running server instance. Both mean old and new code coexist for a while.

**Write down:** the flag you added, its owner and its planned removal.

## Session 5 (weekend): Expand/contract migrations (Exercises 5 and 6)

- **The problem:** during a release, the old and new app versions share one database. A migration that renames or drops something the old version still uses causes errors for the whole period. The fix is to split one breaking change into several compatible steps. This is **expand/contract**:
  1. **Expand:** add the new thing (nullable column, new table) in a way that the old code ignores. Release 1 ships the migration and code that writes both old and new.
  2. **Backfill and switch:** copy existing data to the new structure (in batches, not in one long lock), then release 2 reads from the new structure. The old one is still kept up to date so that a rollback of release 2 is safe.
  3. **Contract:** after release 2 has been stable and no old version remains, release 3 removes the old column or table.
- **Never ship a destructive migration in the same release as the code that needs it to be gone.** Dropping a column in release 1 makes a rollback impossible, and breaks the old pods during the rolling update.
- **EF Core mechanics:**

```bash
dotnet ef migrations add AddNewColumn
dotnet ef migrations script --idempotent -o migrate.sql   # review the SQL before it runs
dotnet ef migrations bundle                               # a self-contained executable for a job
```

- **Where migrations run:**
  - **At app start:** simple, but every replica races to migrate, startup gets slower, and the app needs schema-changing rights.
  - **Init container or Kubernetes Job (for example as an Argo CD PreSync hook):** one controlled run before the new pods start, separate credentials, easy to observe and fail early. The trade-off is more moving parts. The SQL must be backward compatible regardless, since the old pods keep running during the migration.
  - **Review the generated SQL**, check for long locks (PostgreSQL may lock the table when you add a column with a default or change a type; check the PostgreSQL documentation for your version), and back up first (week 14).
- **The chosen example:** split one column, for example a single `FullName` into `FirstName` and `LastName`, or rename a column. Pick something small in your own app's model.
- **Measure:** during each of the three releases, run a loop of requests and confirm that no request fails. Re-measure change failure rate for the lab (releases that needed a rollback divided by all releases) and compare with the week 1 baseline.

## Deliverable

A canary release of the app that is automatically aborted by a failing analysis (with evidence: the rollout state and the analysis result), plus a zero-downtime schema change done in three releases with a request loop showing no failures.

## What you should be able to explain at the end of the week

- The differences between rolling, blue/green, canary and shadow, and when each fits.
- How an analysis run stops a bad canary, and why the query must isolate the canary.
- The difference between an Argo CD revert and a Rollouts abort, and why Git must end up consistent.
- What expand/contract means and why a destructive migration never ships with the code that needs it.

---

[Overview](../../README.md) | [My notes](week-24-notes.md) | [Exercises](week-24-exercises.md) | [← Week 23](../week-23/week-23-incident-response-and-postmortems.md) | [Week 25 →](../week-25/week-25-chaos-backups-and-capacity.md)
