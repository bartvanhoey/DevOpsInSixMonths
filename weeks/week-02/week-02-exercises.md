[← Week 2 - Pipelines as code](week-02-pipelines-as-code.md) | [My notes](week-02-notes.md)

# Week 02 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-02-pipelines-as-code.md). Use a test project or a copy of a real repo, not your production pipeline, until it works.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Multi-stage pipeline for a .NET app | 1 |
| 2 | Extract templates and parameters | 2 |
| 3 | Variable group, environment and approval | 3 |
| 4 | NuGet caching and PR validation | 4 |
| 5 | Shared template repo and a hardened pipeline | 5 |

## Exercise 1: Multi-stage pipeline for a .NET app

**Task:**

1. Take an existing .NET app (the Blazor app is a good choice) and write `azure-pipelines.yml` with three stages: Build (restore, build, test, publish), Deploy-Test and Deploy-Prod (the deploy stages can just echo for now).
2. Publish the build output as a pipeline artifact in Build, and download it in the deploy stages.
3. Make Deploy-Prod run only for the `main` branch.

A skeleton to adapt:

```yaml
trigger:
  branches:
    include:
      - main

pool:
  name: <your-linux-pool>

stages:
  - stage: Build
    jobs:
      - job: BuildTest
        steps:
          - script: dotnet restore
          - script: dotnet build --no-restore -c Release
          - script: dotnet test --no-build -c Release
          - script: dotnet publish -c Release -o $(Build.ArtifactStagingDirectory)/app
          - publish: $(Build.ArtifactStagingDirectory)/app
            artifact: app

  - stage: DeployProd
    dependsOn: Build
    condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
    jobs:
      - job: Deploy
        steps:
          - download: current
            artifact: app
          - script: ls -R $(Pipeline.Workspace)/app
```

**Done when:**

- A run on a feature branch shows Build only (Deploy-Prod skipped), and a run on `main` shows all stages.
- The deploy stage lists the files of the artifact built in Build, and no stage rebuilds the app.

**Hints:**

- Check that your agent has the .NET SDK, or add a `UseDotNet@2` step; check its current inputs in the task documentation.
- Use the pipeline editor's validate function before committing.

**Stretch:** add `dependsOn` and `condition` so that Deploy-Test and a second job run in parallel after Build.

## Exercise 2: Extract templates and parameters

**Task:**

1. Move the build/test/publish steps into `templates/dotnet-build.yml` as a steps template with parameters: `project` (string), `configuration` (string, default `Release`), `runTests` (boolean, default `true`).
2. Include it from your pipeline with `template:`.
3. Add a `deploy-stage.yml` stages or jobs template that takes `environmentName` and `artifactName`.

```yaml
# templates/dotnet-build.yml
parameters:
  - name: project
    type: string
  - name: configuration
    type: string
    default: Release
  - name: runTests
    type: boolean
    default: true

steps:
  - script: dotnet restore ${{ parameters.project }}
  - script: dotnet build ${{ parameters.project }} -c ${{ parameters.configuration }} --no-restore
  - ${{ if eq(parameters.runTests, true) }}:
      - script: dotnet test ${{ parameters.project }} -c ${{ parameters.configuration }} --no-build
```

**Done when:**

- The app pipeline is at least 40 percent shorter and behaves the same.
- Running with `runTests: false` skips the test step (see the log).
- A wrong parameter value (for example a typo in a `values:` restricted parameter) fails at queue time, not mid-run.

**Hints:**

- Template paths are relative to the file that includes them.
- Use "Download full YAML" in the run's menu to see the expanded pipeline.

**Stretch:** add an `object` parameter (a list of projects) and use `${{ each }}` to build all of them.

## Exercise 3: Variable group, environment and approval

**Task:**

1. Create a variable group in the Library with one plain variable and one secret variable. Restrict its security so only your pipeline can use it.
2. Use both in the pipeline. Pass the secret to a script only through `env:` and confirm it is masked in the log.
3. Create environments `test` and `prod`. Turn the Deploy stages into `deployment` jobs with `environment:`. Add a manual approval on `prod`.
4. Check the agent: run it as a non-root user and as a systemd service (or confirm it already is).

```yaml
      - deployment: Deploy
        environment: prod
        strategy:
          runOnce:
            deploy:
              steps:
                - script: echo "Deploying with $MY_SECRET_LENGTH chars"
                  env:
                    MY_SECRET: $(mySecret)
```

**Done when:**

- The log shows `***` where the secret would print, and the pipeline fails nothing else.
- A run to `prod` waits for approval and shows the approver and time in its history.
- `ps -o user= -p $(pgrep -f Agent.Listener | head -1)` on the agent host shows a non-root user.

**Hints:**

- Masking only hides the exact secret string; do not transform or echo secrets as part of debugging.
- Checks and approvals are configured on the environment page, not in YAML.
- Which approval types exist depends on your server version; check its documentation.

**Stretch:** add a branch-control check so only `main` can deploy to `prod`, then prove it by running from a feature branch.

## Exercise 4: NuGet caching and PR validation

**Task:**

1. Add a `Cache@2` step that caches the NuGet packages folder, keyed on your project files (or lock files), and set `NUGET_PACKAGES` to that folder.
2. Run the pipeline twice and record the restore duration for the cache miss and the cache hit.
3. Add a branch policy on `main`: build validation using this pipeline, at least one reviewer, and no direct push.
4. Make PR builds skip the deploy stages.

```yaml
variables:
  NUGET_PACKAGES: $(Pipeline.Workspace)/.nuget/packages

steps:
  - task: Cache@2
    inputs:
      key: 'nuget | "$(Agent.OS)" | **/*.csproj'
      restoreKeys: |
        nuget | "$(Agent.OS)"
      path: $(NUGET_PACKAGES)
    displayName: Cache NuGet packages
```

**Done when:**

- Your notes have two timings (miss and hit) and a one-line conclusion on whether the cache is worth it.
- A pull request cannot be completed until the validation build is green.
- A direct `git push origin main` is rejected.

**Hints:**

- Check the Cache task's documentation for current input names on your server version.
- On `Build.Reason` equal to `PullRequest`, the deploy stage conditions can skip.
- The agent's own package cache can also hide the effect; clear `~/.nuget/packages` on the agent for a fair test.

**Stretch:** try the same for an `npm` or Docker layer cache if your app has one, and compare.

## Exercise 5: Shared template repo and a hardened pipeline

**Task:**

1. Create a repo `pipeline-templates` with `steps/`, `jobs/`, `stages/` and a README with a usage example. Move your templates there and tag `v1.0.0`.
2. In the app repo, reference it:

```yaml
resources:
  repositories:
    - repository: templates
      type: git
      name: <project>/pipeline-templates
      ref: refs/tags/v1.0.0

stages:
  - template: stages/dotnet-ci.yml@templates
    parameters:
      project: src/MyApp/MyApp.csproj
```

Then:

1. Change a template, tag `v1.1.0`, and bump the app to it in a pull request.
2. Harden: authorise the variable group and environment for specific pipelines only, review the build service permissions, and write a "pipeline security review" in your notes listing three things you restricted.

**Done when:**

- The app pipeline runs from `@templates` at `v1.0.0`, and a later change in the template repo does not affect it until you bump the tag.
- The notes list three restrictions you applied and one you could not (with the reason).

**Hints:**

- The consuming pipeline's identity needs read access to the template repo.
- Keep the README example in sync with the template parameters.

**Stretch:** require the template through an "extends" check on a protected resource, then try to run a pipeline that does not extend it and confirm it is blocked (check that your server version supports this check).
