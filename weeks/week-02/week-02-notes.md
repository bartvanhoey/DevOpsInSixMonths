[← Week 2 - Pipelines as code](week-02-pipelines-as-code.md)

# Week 2 - Pipelines as code: notes

**Status:** In progress

## Exercise 1

> Multi-stage pipeline for a .NET app.

**Session 1 write-down: my current .NET pipeline, one line per stage and job**

```text
Stage Build
  Job App        clean bin/obj → setup → build → [dev] publish to agent disk + version.txt
                 → [main | paketBauen] publish + version.txt → artifact app-linux-x64
  Job App_Tests  setup → build tests → dotnet test        (runs in parallel with the job above)
Stage Deploy-Dev  from a stage template (deploy-linux-dev.yml)
Prod              separate pipeline (azure-pipelines-deploy.yml), started manually
```

**Copy-pasted parts**

- Within this pipeline: the version.txt script (twice, only the path differs), the publish task (twice) and the `or(main, paketBauen)` condition (three times).
- In other repos: _to check._

**Gaps against this week's topics**

| Gap | Risk today | Fix it in | Status |
| --- | --- | --- | --- |
| Prod artifact published even when tests fail: the build and test jobs run in parallel and neither depends on the other | Real: a broken build could reach production | Now | Done: `dependsOn` on the build job, verified in the real pipeline |
| Dev package stays on the agent's disk instead of being a pipeline artifact (build once, deploy many) | Low while the `Default` pool has one agent; breaks with a second agent | Exercise 1 | Fix written, not yet run: build artifact + download in the deploy stage (see below) |
| `paketBauen` is a loose variable; as a boolean runtime parameter it would be a checkbox, checked at queue time | None: convenience and input checking | Exercise 2 | Open |
| PowerShell cleanup step could become `workspace: clean: outputs` on the job | None: tidier, not safer | Exercise 2 | Open |
| No NuGet cache, `dotnet test` rebuilds (no `--no-build`), no PR validation build | None: costs time; a PR build catches bugs before they merge | Exercise 4 | Open |

**Fix for the first gap:** the build job waits for the tests, so a red test skips it and no artifact is published.

```yaml
      - job: App
        dependsOn: App_Tests
```

**Fix for the second gap:** the Dev package becomes a build artifact stored with the run, and the deploy stage downloads it, so the deploy can run on any agent in the pool.

- Build stage: the publish task, the version.txt script and the artifact upload now also run on `dev`. One copy of each instead of two, which also removes two of the copy-pasted parts above.
- Dev gets its own artifact name (`app-dev-linux-x64`), so the production deploy pipeline can never pick up a dev build.
- Build artifacts (`PublishBuildArtifacts@1` / `DownloadBuildArtifacts@1`), not pipeline artifacts (`publish:` / `download:`): the on-prem server's production path already uses build artifacts, so this kind is known to work there.
- The deploy stage downloads into `$(Agent.TempDirectory)`, which the agent empties after every job, so no stale package survives and the cleanup step is gone.
- The pre-flight check now tests for `version.txt` in the downloaded package instead of "same agent as the build".

```yaml
# Pipeline: the artifact name depends on the branch
variables:
  ${{ if eq(variables['Build.SourceBranch'], 'refs/heads/dev') }}:
    artifactName: 'app-dev-linux-x64'
  ${{ if ne(variables['Build.SourceBranch'], 'refs/heads/dev') }}:
    artifactName: 'app-linux-x64'

# Deploy-Dev stage: fetch the package of this run, nothing is rebuilt
- task: DownloadBuildArtifacts@1
  inputs:
    buildType: 'current'
    downloadType: 'single'
    artifactName: 'app-dev-linux-x64'
    downloadPath: '$(Agent.TempDirectory)'
```

**To verify (on the copy of the pipeline):** a push to `dev` lists the artifact `app-dev-linux-x64` in the run, the deploy log shows the download step and "Pre-flight OK", and `version.txt` on the Dev server shows this run's build id. A `main` run still publishes `app-linux-x64`. If the server has no `DownloadBuildArtifacts@1`, use `@0`.

Docs: [DownloadBuildArtifacts@1](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/download-build-artifacts-v1), [PublishBuildArtifacts@1](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/publish-build-artifacts-v1), [template expressions](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/template-expressions), [predefined variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables).

_Commands, results, what surprised me._

## Exercise 2

> Extract templates and parameters.

_Commands, results, what surprised me._

## Exercise 3

> Variable group, environment and approval.

_Commands, results, what surprised me._

## Exercise 4

> NuGet caching and PR validation.

_Commands, results, what surprised me._

## Exercise 5

> Shared template repo and a hardened pipeline.

_Commands, results, what surprised me._
