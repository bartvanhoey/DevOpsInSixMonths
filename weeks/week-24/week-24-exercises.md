[← Week 24 - Release safety](week-24-release-safety.md) | [My notes](week-24-notes.md)

# Week 24 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for release engineering, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-24-release-safety.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Release strategies and a release checklist | 1 |
| 2 | Argo Rollouts and a first canary | 2 |
| 3 | Automatic abort by a failing analysis | 3 |
| 4 | A feature flag with hygiene | 4 |
| 5 | Expand/contract migration in three releases | 5 |
| 6 | Re-measure change failure rate | 5 |

## Exercise 1: Release strategies and a release checklist

**Task:**

1. In `docs/release-safety.md`, compare rolling, blue/green, canary and shadow for the main app: blast radius, extra capacity needed on the Pi, rollback speed, and what happens to the database.
2. Pick a default strategy for the app and justify it.
3. Add a release checklist (at most ten items) and a table of "type of change and how to roll back" for code, config, flag and schema.

**Done when:**

- The document has a comparison table, a choice with reasons and a checklist.
- Every row of the rollback table names a concrete command or Git action.

**Hints:**

- Include "check the error budget" as a checklist item (week 22).
- Remember that a rollback of code does not roll back a schema.

**Stretch:** add the check to your Azure DevOps pipeline as a manual approval or a gate that links to the checklist.

## Exercise 2: Argo Rollouts and a first canary

**Task:**

1. Install Argo Rollouts and its kubectl plugin following the official documentation for the version you choose, through your GitOps path (an Argo CD Application, not a manual apply).
2. Check arm64 and footprint, then record them.
3. Convert the app's Deployment to a `Rollout` with a canary of at least two steps and pauses. Deploy a new image tag through Git and watch the rollout.

```bash
kubectl get nodes -o wide
kubectl -n argo-rollouts get pods
kubectl -n argo-rollouts top pods
kubectl argo rollouts get rollout <name> -n <ns> --watch
```

**Done when:**

- The controller is running on the arm64 node and its CPU and memory use are in your notes.
- A release goes through the canary steps and ends fully promoted, and Argo CD shows the application healthy.
- You used `promote` at least once to skip a pause.

**Hints:**

- `kubectl get pod -n argo-rollouts -o jsonpath='{.items[0].spec.containers[0].image}'` shows the image; check the image's supported architectures in its registry.
- With few replicas the canary share is rough; use at least 4 or 5 replicas of the lab app for this test if memory allows, and set requests small.

**Stretch:** try a blue/green strategy for the same app and compare memory use during the switch.

## Exercise 3: Automatic abort by a failing analysis

**Task:**

1. Create an `AnalysisTemplate` that queries Prometheus for the canary's error ratio using the metric names from week 22 and fails above 1%.
2. Add it to the canary steps (or as a background analysis).
3. Create a deliberately bad version: for example an endpoint or flag that returns HTTP 500 for a share of requests. Generate traffic during the release with a loop of `curl` or `hey`.
4. Watch the rollout abort by itself. Then repair the release through Git (revert the bad commit) so that Git, the cluster and the app agree again.

```bash
kubectl argo rollouts get rollout <name> -n <ns> --watch
kubectl get analysisrun -n <ns>
kubectl describe analysisrun <name> -n <ns>
```

**Done when:**

- The rollout status shows aborted or degraded, the stable version served the remaining traffic and the `AnalysisRun` shows failed with the measured value.
- You have the time from the start of the bad canary to the abort in your notes.
- A good release afterwards passes the same analysis.

**Hints:**

- If the analysis never fails, check that the query selects only the canary pods and that the traffic actually reaches them.
- If the analysis errors instead of failing, the query probably returned no data; check it in Prometheus first.
- After an abort, Argo CD may report the app as degraded until Git is fixed.

**Stretch:** add a second metric for latency from the week 22 latency SLI.

## Exercise 4: A feature flag with hygiene

**Task:**

1. Add a flag for a small, visible feature in the Blazor app, using `Microsoft.FeatureManagement` or a boolean in configuration bound with the options pattern. The default is off.
2. Deliver the flag value through Git (a ConfigMap value in your Helm or Kustomize setup) and enable it with a commit.
3. Create `docs/feature-flags.md` listing each flag: name, purpose, owner, default, state and the date by which it will be removed.

**Done when:**

- Deploying with the flag off shows no change, and a commit that flips it shows the feature after sync.
- The flag list exists and has a removal date for the flag.

**Hints:**

- Check the package documentation for its configuration section and API for your .NET version.
- A flag that is on everywhere is dead weight: remove it in a later commit and record that in the notes.

**Stretch:** make the flag percentage-based or per-user and test it with two browsers.

## Exercise 5: Expand/contract migration in three releases

**Task:** Choose a small schema change in your app (for example split `FullName` into `FirstName` and `LastName`, or rename a column) and ship it in three releases without downtime.

1. **Release 1 (expand):** add the new nullable columns with an EF Core migration. The app writes both old and new, and still reads the old.
2. **Release 2 (backfill and switch):** backfill existing rows in batches (a one-off job or SQL), then switch reads to the new columns, still writing both.
3. **Release 3 (contract):** after release 2 is stable, remove the old column and the code that wrote it.
4. Keep a request loop running in a second terminal during each release and record failures.

```bash
dotnet ef migrations add ExpandNameColumns
dotnet ef migrations script --idempotent -o migrate.sql
# during every release, in another terminal:
while true; do
  curl -s -o /dev/null -w '%{http_code}\n' https://<app-host>/ | tee -a requests.log
  sleep 0.5
done
```

**Done when:**

- Three separate releases (three commits and syncs) are in the Git history, each with its own migration or code change.
- `sort requests.log | uniq -c` shows no non-2xx responses during any of them (or you explain each failure).
- You can show that release 2 could be rolled back without breaking the data (the old columns are still correct).

**Hints:**

- Back up PostgreSQL before each release (week 14) and review the migration SQL before applying.
- Decide where migrations run (app start, init container, or a PreSync Job) and write down why.
- Never combine the drop of the old column with the code change in one release.

**Stretch:** do release 1 with a migration bundle run as an Argo CD PreSync hook Job instead of at app start.

## Exercise 6: Re-measure change failure rate

**Task:**

1. Recompute the change failure rate for the lab or the main app since week 1, using the same method as `docs/baseline.md`, for example failed or rolled-back deployments divided by all deployments.
2. Add the safety mechanisms that are now in place (canary, analysis, flags, expand/contract) and note which kind of failure each would have prevented.
3. Add a short "release safety" section to `docs/ops-journal.md`.
4. Tick the **Done** box in the week file and push the repo.

**Done when:**

- Your notes have the new number, the sample size and a comparison with the week 1 value.
- You said honestly whether the sample is large enough to conclude anything.

**Hints:**

- If the lab has few releases, include the three-release migration and the canary tests, and label them as test releases.

**Stretch:** extend your week 1 script so that it also reports the share of deployments that were canary-analysed.
