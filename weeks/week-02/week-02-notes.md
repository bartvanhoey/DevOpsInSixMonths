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
| Dev package stays on the agent's disk instead of being a pipeline artifact (build once, deploy many) | Low while the `Default` pool has one agent; breaks with a second agent | Exercise 1 | Open |
| `paketBauen` is a loose variable; as a boolean runtime parameter it would be a checkbox, checked at queue time | None: convenience and input checking | Exercise 2 | Open |
| PowerShell cleanup step could become `workspace: clean: outputs` on the job | None: tidier, not safer | Exercise 2 | Open |
| No NuGet cache, `dotnet test` rebuilds (no `--no-build`), no PR validation build | None: costs time; a PR build catches bugs before they merge | Exercise 4 | Open |

**Fix for the first gap:** the build job waits for the tests, so a red test skips it and no artifact is published.

```yaml
      - job: App
        dependsOn: App_Tests
```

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
