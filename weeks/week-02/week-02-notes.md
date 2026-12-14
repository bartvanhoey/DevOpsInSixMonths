[← Week 2 - Pipelines as code](week-02-pipelines-as-code.md)

# Week 2 - Pipelines as code: notes

**Status:** Done. Exercises 1, 2 and 4 done (adapted to my real pipeline on Azure DevOps Server 2019); exercises 3 and 5 skipped.

## Exercise 1

> Multi-stage pipeline for a .NET app.

**Status:** Done, adapted to my real pipeline instead of a new one. A run on a feature branch shows Build only (the Deploy stage runs only on `dev`), and the Deploy stage deploys the artifact built in Build without rebuilding. Different by design: `main` has no deploy stage, because production is a separate pipeline started by hand. Stretch (Deploy-Test in parallel) skipped.

The resulting pipeline and its Dev deploy stage, anonymised, are in [ex1-sample-pipeline.md](walkthroughs/ex1-sample-pipeline.md).

**Improvements found while walking through the sample, step by step**

| Improvement | Where | Fix it in | Status |
| --- | --- | --- | --- |
| Display names that say what a step produces: "Package App (dotnet publish)" and "Upload artifact: …", so packaging and uploading cannot be mixed up | All steps | Now | Done on the sample page and in the real pipeline ("Package: …", "Upload: …") |
| `serverHost: '$(deployHost)'` instead of typing the server address twice | Deploy template | Exercise 2 | Done in `deploy-stage.yml`: the address is a parameter, set once as the stage variable `deployHost` |
| `workspace: clean: outputs` on both jobs; today only the build job cleans `bin`/`obj` | Both jobs | Exercise 2 (gap row 4) | Done: PowerShell clean step removed, both jobs clean their outputs |
| `--no-build` on `dotnet test`, so the tests are compiled once | Test job | Exercise 4 (gap row 5) | Won't do: the build step right before it uses the same configuration, so `dotnet test` only runs an incremental up-to-date check, a few seconds |
| Remove `includePreviewVersions: true`: .NET 10 is released, and it can pull in a preview SDK unnoticed | `build-setup.yml`, `rollout-steps.yml` | Now | Done in `build-setup.yml` (log shows a 10.0.x SDK, no preview); `rollout-steps.yml` open |
| Check whether `NuGetToolInstaller@1` is needed: `dotnet restore` does not use `nuget.exe` | `build-setup.yml` | Now | Done: removed, restore still green, so it was unused |
| The long-paths registry step writes to `HKLM` and needs an admin agent; with a non-admin agent it belongs in the agent setup | `build-setup.yml` | Exercise 3 | Open: Exercise 3 skipped, agent account not checked |

Also learned: the REST download with `api-version=5.1` works, so the server is at least Azure DevOps Server 2019 Update 1.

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

- Within this pipeline: the version.txt script (twice, only the path differs), the publish task (twice) and the `or(main, paketBauen)` condition (three times). All gone: one copy each since Exercise 1, and the condition is worked out once in `package-steps.yml` (Exercise 2).
- In other repos: _to check._

**Gaps against this week's topics**

| Gap | Risk today | Fix it in | Status |
| --- | --- | --- | --- |
| Prod artifact published even when tests fail: the build and test jobs run in parallel and neither depends on the other | Real: a broken build could reach production | Now | Done: `dependsOn` on the build job, verified in the real pipeline |
| Dev package stays on the agent's disk instead of being a pipeline artifact (build once, deploy many) | Low while the `Default` pool has one agent; breaks with a second agent | Exercise 1 | Done: build artifact + REST download, verified by a deploy to the Dev server after a merge into `dev` |
| `paketBauen` is a loose variable; as a boolean runtime parameter it would be a checkbox, checked at queue time | None: convenience and input checking | Exercise 2 | Open |
| PowerShell cleanup step could become `workspace: clean: outputs` on the job | None: tidier, not safer | Exercise 2 | Done: `workspace: clean: outputs` on both jobs, verified in a green run |
| No NuGet cache, `dotnet test` rebuilds (no `--no-build`), no PR validation build | None: costs time; a PR build catches bugs before they merge | Exercise 4 | PR validation done on `main` and `dev`; NuGet cache skipped (no `Cache@2` on Server 2019); `--no-build` won't do (see the improvements table) |

**Fix for the first gap:** the build job waits for the tests, so a red test skips it and no artifact is published.

```yaml
      - job: App
        dependsOn: App_Tests
```

**Fix for the second gap:** the Dev package becomes a build artifact stored with the run, and the deploy stage downloads it, so the deploy can run on any agent in the pool.

- Build stage: the publish task and the version.txt script now also run on `dev`. One copy of each instead of two, which also removes two of the copy-pasted parts above.
- Dev gets its own artifact name (`app-dev-linux-x64`), so the production deploy pipeline can never pick up a dev build. Two `PublishBuildArtifacts@1` tasks with fixed names and opposite conditions, not a conditional variable (see below).
- Build artifacts (`PublishBuildArtifacts@1`), not pipeline artifacts (`publish:` / `download:`): those are not available on the on-prem server.
- The deploy stage downloads the artifact with a PowerShell REST call, not a download task (see below), and unpacks it into `$(Agent.TempDirectory)`. The agent empties that folder after every job, so no stale package survives and the cleanup step is gone.
- The pre-flight check now tests for `version.txt` in the downloaded package instead of "same agent as the build".

```yaml
# Build stage: one artifact task per name
- task: PublishBuildArtifacts@1
  displayName: 'Publish artifact: app-dev-linux-x64'
  condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/dev'))
  inputs:
    PathtoPublish: '$(Build.ArtifactStagingDirectory)\app'
    ArtifactName: 'app-dev-linux-x64'
    publishLocation: 'Container'
# ...and a second one for 'app-linux-x64' with: ne(dev) and or(main, paketBauen)

# Deploy-Dev stage: fetch the package of this run over REST, nothing is rebuilt
- task: PowerShell@2
  displayName: 'Download artifact: app-dev-linux-x64'
  env:
    SYSTEM_ACCESSTOKEN: $(System.AccessToken)
  inputs:
    targetType: inline
    script: |
      $ErrorActionPreference = 'Stop'
      $headers = @{ Authorization = "Bearer $env:SYSTEM_ACCESSTOKEN" }
      $name = 'app-dev-linux-x64'
      $uri = "$(System.TeamFoundationCollectionUri)$(System.TeamProjectId)/_apis/build/builds/$(Build.BuildId)/artifacts?artifactName=$name&api-version=5.1"
      $artifact = Invoke-RestMethod -Headers $headers -Uri $uri
      $zip = Join-Path "$(Agent.TempDirectory)" "$name.zip"
      Invoke-WebRequest -UseBasicParsing -Headers $headers -Uri $artifact.resource.downloadUrl -OutFile $zip
      Expand-Archive -Path $zip -DestinationPath "$(Agent.TempDirectory)" -Force   # zip holds the folder $name
```

**What surprised me: Azure DevOps Server 2019 is not Azure DevOps Services.** My first version followed the current docs and failed three times on the server:

| Tried | What happened | Why | Now |
| --- | --- | --- | --- |
| `${{ if }}` entries under `variables:` to pick the artifact name | Pipeline did not load ("wrong number of segments"); a UTF-8 BOM at the start of the file was the other suspect, also removed | Conditional insertion in `variables:` is newer than this server's YAML support | Two publish tasks with fixed names |
| `DownloadBuildArtifacts@1` | Not on the server | Server 2019 only ships version 0 | Not used |
| `DownloadBuildArtifacts@0` | TLS handshake to the DevOps server failed: `ssl3_get_key_exchange:bad signature` | It is a Node task; the agent's old Node/OpenSSL cannot verify the server's key exchange. Upload works because `PublishBuildArtifacts` runs in the agent's .NET code | PowerShell REST download (.NET), as the production deploy pipeline already did |

Lessons:

- Check the server version before picking a task or syntax: the Learn docs describe the cloud service, and each page has a version selector at the top (pick "Azure DevOps Server 2019").
- Read the existing pipelines first: the production deploy pipeline already had a comment explaining why it avoids `DownloadBuildArtifacts@0`.
- On this server, Node-based tasks that call the server's API are suspect; PowerShell steps and the agent's built-in tasks are safe.

**Verified:** after a merge into `dev`, the Deploy stage downloaded the artifact `app-dev-linux-x64` over REST and the deploy to the Dev server succeeded.

Docs: [PublishBuildArtifacts@1](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/publish-build-artifacts-v1), [Artifacts - Get Artifact (REST)](https://learn.microsoft.com/en-us/rest/api/azure/devops/build/artifacts/get-artifact), [System.AccessToken in scripts](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables#systemaccesstoken), [Azure DevOps Server 2019 release notes](https://learn.microsoft.com/en-us/azure/devops/server/release-notes/azuredevops2019), [predefined variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables).

## Exercise 2

> Extract templates and parameters.

**Status:** Done, adapted to my real pipeline and green on `dev`: `dotnet-build.yml`, `workspace: clean: outputs`, `package-steps.yml` and `deploy-stage.yml`. Skipped: the wrong-value check, the expanded-YAML check, the stretch and `paketBauen` as a checkbox (see "Done when"; the plans are there if I come back to them).

The resulting pipeline and its templates, anonymised, are in [ex2-templates.md](walkthroughs/ex2-templates.md).

**Baseline to measure "40 percent shorter" against**

| File | Lines | Non-blank, non-comment lines |
| --- | --- | --- |
| `azure-pipelines.yml` (sample of Exercise 1) | 117 | 81 |
| `azure-pipelines.yml` (real, after step 4) | 69 | 49 |

Target: at most 70 lines in total, or about 48 that are not comments or blank. Count with `grep -cvE '^\s*(#|$)' azure-pipelines.yml`.

**Server 2019 limits to check first** (lesson from Exercise 1: check the server version before picking a syntax)

| Exercise asks for | On Server 2019 | Plan |
| --- | --- | --- |
| Typed template parameters (`- name:` / `type:`) | Not accepted: `rollout-steps.yml` already uses the mapping form for this reason | Done: mapping form in `build-setup.yml` and `dotnet-build.yml`, loads and runs |
| `values:` so that a typo fails at queue time | Needs the list form, so most likely not available | Try a compile-time check in the template (a `${{ if }}` that inserts an invalid step when the value is not allowed). Write down whether it fails at queue time or at runtime |
| `runTests` as a `boolean` | No types in the mapping form, so `false` may arrive as a string | Passed as strings (`'true'` / `'false'`) and compared with `eq(parameters.runTests, 'true')`: `'false'` skips the test step (checked in the log). Unquoted `false` not tested yet |
| `paketBauen` as a checkbox (gap row 3) | Checkboxes are runtime parameters, which use the list form at the top of the pipeline; probably not on this server | Try it once. If the pipeline does not load, keep the variable and set the gap to "blocked by Server 2019" |

**Planned split** (in the existing `azure-pipelines-templates/` folder, not a new `templates/`)

| Template | Kind | Parameters | Replaces |
| --- | --- | --- | --- |
| `dotnet-build.yml` | steps | `solution`, `project`, `configuration` (`Release`), `buildArguments`, `runTests` (`'true'`) | `build-setup.yml` + build + test, used by both jobs. **Done** |
| `package-steps.yml` | steps | `project`, `configuration`, `devArtifactName`, `prodArtifactName` | publish + version.txt + upload: the three copies of the `or(main, paketBauen)` condition and the two publish tasks. Decided: keep two upload tasks with fixed artifact names (no name computed at run time), so a dev build can never reach production. **Done** |
| `deploy-stage.yml` | stages | `environmentName`, `artifactName`, plus `branch`, `deployHost`, `serverHostKey`, `serverUser`, `deployScript`, `incomingFolder`, `keyVariable` | `deploy-linux-dev.yml`, so a later Deploy-Test stage is one `template:` call. **Done** |

**Carried over from Exercise 1**

- [x] `serverHost: '$(deployHost)'` in the deploy template (improvements table).
- [x] `workspace: clean: outputs` on both jobs; remove the PowerShell clean step (improvements table and gap row 4).
- [ ] Skipped: `paketBauen` as a runtime parameter, if the server allows it (gap row 3). Runtime parameters need the list form, which Server 2019 most likely rejects; not tried.

**Done when**

- [x] The pipeline is at least 40 percent shorter (see the baseline): 117 to 69 lines (41 percent); without comments and blanks 81 to 49 (40 percent, one line above the target of 48).
- [x] A run on `dev` behaves the same as before: Build, then Deploy-Dev, with the same artifact names.
- [x] `runTests: false` skips the test step (log shows it): the build job passes `'false'` and has no test step.
- [ ] Skipped: a wrong parameter value fails before any step runs. Not tried. Plan, since `values:` does not exist on Server 2019: a compile-time guard at the top of `deploy-stage.yml` that inserts a template that does not exist when the value is not allowed, so the file name is the error message. Then queue a run with `environmentName: 'Dve'` and write down whether it fails at queue time or at run time, and the error text.

  ```yaml
  stages:
    - ${{ if notIn(parameters.environmentName, 'Dev', 'Test') }}:
      - template: environmentName-must-be-Dev-or-Test.yml
  ```

- [ ] Skipped: the expanded YAML has been checked ("Download full YAML", or the run log if this server does not offer it). Not done; what to look for: stage `Deploy_Dev`, the real artifact name in the download step, and the address instead of `$(deployHost)` in the pre-flight step.
- [ ] Skipped: stretch, an `object` parameter with a list of projects and `${{ each }}`. The pipeline builds one app and one test project, so there is no list to loop over.

**Commands, results, what surprised me**

Step 1: `build-setup.yml` and `dotnet-build.yml`

- `build-setup.yml` lost `includePreviewVersions: true` and the `NuGetToolInstaller@1` step, and got a `solution` parameter for the restore instead of a typed-in `App.sln`.
- New `dotnet-build.yml` (steps template, same folder): includes `build-setup.yml`, builds one project, and runs `dotnet test` only when `runTests` is `'true'`. `buildArguments` carries the build job's `-p:SourceRevisionId=$(Build.SourceVersion)`.
- Both jobs call it instead of their own setup, build and test steps:

```yaml
# Build job: build only, the tests run in the other job
- template: azure-pipelines-templates/dotnet-build.yml
  parameters:
    solution: 'App.sln'
    project: '**/App.csproj'
    configuration: '$(buildConfiguration)'
    buildArguments: '-p:SourceRevisionId=$(Build.SourceVersion)'
    runTests: 'false'

# Test job: build and test (runTests defaults to 'true')
- template: azure-pipelines-templates/dotnet-build.yml
  parameters:
    solution: 'App.sln'
    project: '**/App.Tests.csproj'
    configuration: '$(buildConfiguration)'
```

- `configuration: '$(buildConfiguration)'` is passed in both calls, so build and `publish --no-build` use the same value. With the template's own default, changing the variable to `Debug` would have made the publish step look for a build that does not exist.
- Verified in a green run: both build steps use `--configuration Release`, the build job has no test step, the test job runs the tests, and the Dev deploy still works with the commit id in the footer.

Step 2: `workspace: clean: outputs`

- The PowerShell step that deleted `bin`/`obj` is gone from the build job. Both jobs now have, under `pool:`:

```yaml
workspace:
  clean: outputs
```

- Verified in a green run: the log of each job shows the workspace being cleaned at the start. Server 2019 accepts `workspace:`.
- The test job used to have no cleanup at all; now both jobs start from clean output folders.

Step 3: `package-steps.yml`

- New steps template with `project`, `configuration`, `devArtifactName` and `prodArtifactName`. It replaces the publish task, the version.txt script and the two upload tasks in the build job.
- The rule "package on `dev`, on `main`, or with `paketBauen=true`" is worked out once, in a first PowerShell step that sets a runtime variable `packageApp` (`true`/`false`). The other steps only read it, so the `or(dev, main, paketBauen)` condition is gone instead of copied three times.
- The two upload tasks stay separate, with fixed artifact names (option A). Only the yes/no answer is decided at run time, never the artifact name.

```yaml
# package-steps.yml, first step
- task: PowerShell@2
  displayName: 'Package: decide whether to package'
  inputs:
    targetType: inline
    script: |
      $branch = '$(Build.SourceBranch)'
      # From the environment, not as $(paketBauen): see "What surprised me".
      $paketBauen = "$env:PAKETBAUEN"
      $package = ($branch -eq 'refs/heads/dev') -or ($branch -eq 'refs/heads/main') -or ($paketBauen -eq 'true')
      Write-Host "Branch $branch, paketBauen '$paketBauen': package = $package"
      Write-Host "##vso[task.setvariable variable=packageApp]$($package.ToString().ToLower())"

# the other steps
condition: and(succeeded(), eq(variables['packageApp'], 'true'))                         # publish, version.txt
condition: and(succeeded(), eq(variables['packageApp'], 'true'), eq(variables['Build.SourceBranch'], 'refs/heads/dev'))  # Dev upload
condition: and(succeeded(), eq(variables['packageApp'], 'true'), ne(variables['Build.SourceBranch'], 'refs/heads/dev'))  # production upload

# build job in azure-pipelines.yml
- template: azure-pipelines-templates/package-steps.yml
  parameters:
    project: '**/App.csproj'
    configuration: '$(buildConfiguration)'
    devArtifactName: 'app-dev-linux-x64'
    prodArtifactName: 'app-linux-x64'
```

Verified in three runs:

| Run | "decide" step | Result |
| --- | --- | --- |
| Feature branch | `package = False` | publish, version.txt and both uploads skipped, no artifact |
| Feature branch, `paketBauen=true` at queue time | `package = True` | only `app-linux-x64` uploaded |
| `dev` after the merge | `package = True` | only `app-dev-linux-x64` uploaded, Deploy-Dev worked |

Step 4: `deploy-stage.yml`

- `deploy-linux-dev.yml` became the stages template `deploy-stage.yml`; the old file is deleted. The stage is now `Deploy_<environmentName>` (display name `Deploy-Dev`), the job `DeployToLinux_<environmentName>`.
- Two parameters were not enough: the host, host key, deploy user, deploy script, inbox and key variable differ per server. Left in the template, a Test server would mean a copy of it. So they are parameters too, plus `branch` for the stage condition. Mapping form, empty defaults.
- The download step reads `${{ parameters.artifactName }}`, so the artifact name is no longer typed into the step.
- Open item from Exercise 1 done: the address is set once as the stage variable `deployHost`, and the rollout gets `serverHost: '$(deployHost)'`.

```yaml
# deploy-stage.yml (excerpt)
stages:
  - stage: Deploy_${{ parameters.environmentName }}
    displayName: 'Deploy-${{ parameters.environmentName }}'
    dependsOn: Build
    condition: and(succeeded(), eq(variables['Build.SourceBranch'], '${{ parameters.branch }}'))
    variables:
      - name: publishRoot
        value: '$(Agent.TempDirectory)/${{ parameters.artifactName }}'
      - name: deployHost
        value: '${{ parameters.deployHost }}'
    jobs:
      - job: DeployToLinux_${{ parameters.environmentName }}
        steps:
          # checkout, REST download, pre-flight, then:
          - template: rollout-steps.yml
            parameters:
              packageFolder: '$(publishRoot)'
              serverHost: '$(deployHost)'
              serverHostKey: '${{ parameters.serverHostKey }}'
              # serverUser, deployScript, incomingFolder, keyVariable passed on the same way

# end of azure-pipelines.yml
- template: azure-pipelines-templates/deploy-stage.yml
  parameters:
    environmentName: 'Dev'
    artifactName: 'app-dev-linux-x64'   # same as devArtifactName in the Build stage
    branch: 'refs/heads/dev'
    deployHost: '192.0.2.10'
    serverHostKey: 'ssh-ed25519 <the server host key>'
    serverUser: 'app-dev-deploy'
    deployScript: '/usr/local/sbin/app-dev-deploy'
    incomingFolder: '/home/app-dev-deploy/incoming'
    keyVariable: 'deployKeyDev'
```

- Verified in a green run on `dev`: Build, then Deploy-Dev; the download step fetched `app-dev-linux-x64`, the same name the Build stage uploaded, and the rollout to the Dev server succeeded.
- The pipeline file did not get shorter from this step (one line became a twelve-line call); the gain is that a second environment is one more call instead of a copied 100-line file.

What surprised me:

- My first green run still had the old build and test tasks next to the template, so everything was built and tested twice. Green does not mean "replaced": count the steps in the log.
- A declared parameter that is never used is silent: `solution` was in `build-setup.yml` while the restore still had the file name typed in. Nothing fails, the parameter just does nothing.
- `serverHost: '$(deployHost)'` works through two template levels: `${{ parameters.serverHost }}` copies the text `$(deployHost)` into the rollout script, and the agent replaces it with the stage variable before PowerShell runs.
- `$(buildConfiguration)` can be passed as a template parameter: the `${{ }}` expansion copies the text `$(buildConfiguration)` into the step, and the agent fills it in at run time.
- `$(name)` in a PowerShell script is text replacement before the script runs. When the variable is not set, the text `$(paketBauen)` stays, and inside double quotes PowerShell runs `$( … )` as a command: "The term 'paketBauen' is not recognized", and the step fails. Variables that may be missing are read with `$env:PAKETBAUEN` (every non-secret variable is also an environment variable, name in upper case), which is simply empty when unset. `$(name)` stays fine for variables that always exist, such as `$(Build.BuildId)`.

Docs: [Template types and usage](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates?view=azure-devops-2019), [Template expressions](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/template-expressions?view=azure-devops-2019), [Runtime parameters](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/runtime-parameters), [Expressions](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/expressions?view=azure-devops-2019), [Workspace clean](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/phases?view=azure-devops-2019#workspace).

## Exercise 3

> Variable group, environment and approval.

**Status:** Skipped. Environments do not exist on my server, and moving the deploy key into a variable group would have meant replacing the key of a working Dev deploy. I did not want to risk the pipeline for an exercise. Nothing in the pipeline was changed.

**What I found before stopping**

| Step | On Azure DevOps Server 2019 | Result |
| --- | --- | --- |
| Variable group with a plain and a secret variable | The Library (Bibliothek) exists | Blocked by the key length, see below |
| Use both in the pipeline, secret only through `env:` | Works in principle | Not done. `rollout-steps.yml` already passes the deploy key only through `env: DEPLOY_KEY` |
| Environments, `deployment:` jobs, approval on `prod` | No Environments hub: the Pipelines menu has Builds, Releases, Library, Task groups and Deployment groups. Environments arrived with Server 2020 | Blocked by Server 2019. The only approvals here are pre-deployment approvals in classic Releases |
| Agent as a non-admin service | The agent is a Windows service, so the check is the service account, not `ps` | Not checked. Command for later: `Get-CimInstance Win32_Service -Filter "Name like 'vstsagent%'" \| Select-Object Name, StartName, State` |

**What surprised me**

- A variable in a variable group may hold at most 4096 characters ("Die Länge der Variablen … ist ungültig"). The deploy key is RSA 4096 in PEM format: 3243 characters as a file, about 4300 as Base64, so it does not fit. As a secret pipeline variable it is accepted. The error message suggests Azure Key Vault or secure files; Key Vault means Azure, and `DownloadSecureFile@1` is a Node task that talks to the server, so it would probably fail the TLS handshake like `DownloadBuildArtifacts@0`.
- The PEM format is a leftover: the setup script made it for the old `SSH@0` / `CopyFilesOverSSH@0` tasks. Since the rollout uses Git's OpenSSH, an ed25519 key works, and its Base64 is about 550 characters.
- A secret cannot be read back from the pipeline settings; it shows only `***`. The source is the key file the setup script wrote. I had two files with the same name (one in WSL, one in my Windows profile) holding different keys. The fingerprints (`ssh-keygen -lf`) of the two files, compared with `sudo ssh-keygen -lf ~app-dev-deploy/.ssh/authorized_keys` on the server, showed which one the Dev deploy uses.
- What belongs in the Library and what in Git: secrets in the Library (one place to rotate, shared by several pipelines, own permissions per group, for example a separate group for the production key). Plain settings such as the server address are better in Git, where a change is reviewed and versioned.

**The way back in, if I pick it up again**

1. New ed25519 key for `app-dev-deploy`; add its public key to `authorized_keys` next to the old one, with the same options in front.
2. Put its Base64 into a variable group as secret `deployKeyDev`; rename the old pipeline variable so the run can only use the group.
3. Green run on `dev`, then remove the old RSA key from the server, the pipeline settings and my PC.
4. In the setup script, `ssh-keygen -t ed25519` instead of `-t rsa -b 4096 -m PEM`.

Docs: [Variable groups](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/variable-groups?view=azure-devops-2019), [Secret variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/variables?view=azure-devops-2019#secret-variables), [Azure DevOps Server 2020 release notes (environments)](https://learn.microsoft.com/en-us/azure/devops/server/release-notes/azuredevops2020).

## Exercise 4

> NuGet caching and PR validation.

**Status:** Done. Parts 1–2 (NuGet cache) skipped: `Cache@2` does not exist on my server. Part 3 (branch policies on `main` and `dev`) and part 4 (PR builds skip the deploy stages) done. `--no-build` on `dotnet test` (gap row 5) closed as won't do.

| Part | On Azure DevOps Server 2019 | Result |
| --- | --- | --- |
| 1. `Cache@2` step for the NuGet packages folder | Pipeline caching arrived with Server 2020 | Skipped |
| 2. Restore timings, cache miss and cache hit | Depends on part 1 | Skipped. Optional on my own PC, see below |
| 3. Branch policy on `main`: build validation, a reviewer, no direct push | Branch policies exist | Done: build validation required, 1 reviewer (self-approval allowed), direct push to `main` rejected |
| 4. PR builds skip the deploy stages | A runtime `condition:` on `Build.Reason` works; only `${{ if }}` under `variables:` fails here | Done: already true by the deploy stage's branch condition, confirmed on a PR run (Build stage only) |

**Why skipping the cache is not a real loss here**

- `Cache@2` is built for Microsoft-hosted agents: every run gets a fresh VM with an empty package folder, so without a cache every restore downloads everything.
- My agent is self-hosted and keeps its global packages folder (`%USERPROFILE%\.nuget\packages`) between runs, so packages are already local after the first build. On a single self-hosted agent, `Cache@2` could even be slower: it packs, uploads and downloads an archive, while `dotnet restore` would find the files locally.
- What a cache would still add on a self-hosted setup: a shared cache for a pool of several agents, a clean package set per dependency state, and less load on the internal feed.
- A homemade cache (zip the folder, publish it as a build artifact, download it in the next run) adds moving parts for no gain over the local folder.

**The same effect without the pipeline, if I want the timings**

On my own PC, not on the build agent (clearing the agent's folder slows down everyone's next build):

```powershell
dotnet nuget locals global-packages --clear
Measure-Command { dotnet restore App.sln }   # cold: everything is downloaded
Measure-Command { dotnet restore App.sln }   # warm: global folder hit
```

**Part 3: branch policy on `main`**

Set up under Repos → Branches → `main` → ⋯ → Branch policies → Buildüberprüfung (build validation):

| Setting | Value | What it does |
| --- | --- | --- |
| Build pipeline | The CI pipeline | Runs for every PR into `main` |
| Anforderung (requirement) | Erforderlich (required) | **Complete** stays blocked until the build is green; "optional" would only show the result |
| Pfadfilter (path filter) | Kein Filter (none) | Every PR triggers the build, also docs-only changes |
| Ablaufdatum (expiration) | Sofort, wenn `main` aktualisiert wird (immediately when `main` is updated) | A green build stops counting as soon as something else is merged into `main`, and a new build is queued |
| Trigger | Automatisch (automatic) | Starts on PR creation and on every push to the PR branch |

And under Minimale Anzahl von Prüfern erforderlich (require a minimum number of reviewers):

| Setting | Value | What it does |
| --- | --- | --- |
| Minimum number of reviewers | 1 | A PR needs one approval before it can be completed |
| Requestors may approve their own changes | On | I can approve my own PR, so the build is the real gate; a second pair of eyes is a habit, not a rule |

**What I learned**

- The validation build does not build my branch on its own: it builds a temporary merge commit of the branch and the current `main` (`refs/pull/<id>/merge`), so it tests `main` as it would look after the merge.
- Why "immediately" expiration: two PRs can each be green on their own and still break `main` together (one renames a method, the other adds a call to the old name). With expiration, the second PR is rebuilt against the first one's changes. The cost is more rebuilds in a busy repo.
- The policy list shows the expiration as "Fixer Ablauf"; the actual option is only visible when the policy is opened.
- On Server 2019 the YAML `pr:` trigger is ignored for Azure Repos: PR builds come only from this branch policy.
- Self-approval is a trade-off: it keeps me unblocked when no colleague is around, but it means the reviewer policy only records an approval and does not force a review. Turn it off once someone else regularly reviews my PRs.
- Test: a direct `git push origin main` was rejected as expected, so changes reach `main` only through a pull request.

**Part 4: PR builds do not deploy, merges into `dev` do**

What I want: a PR into `dev` that is green and completed ends up on the Dev server automatically. That already works, in two runs of the same pipeline:

| | PR build (validation build) | CI build |
| --- | --- | --- |
| Started by | The build validation policy, on PR creation and every push to the PR branch | The YAML `trigger:`, when a commit lands on `dev` or `main` |
| Code | A temporary merge of the PR branch and the target (`refs/pull/<id>/merge`) | The real commit on the branch |
| `Build.Reason` | `PullRequest` | `IndividualCI` or `BatchedCI` |
| Job | Answer "is this safe to merge?" and unlock **Complete** | Build what is really on the branch; on `dev` also deploy |
| Deploys | No | Yes, on `dev` |

The deploy stage template already has `condition: and(succeeded(), eq(variables['Build.SourceBranch'], '<branch>'))`. A PR build's source branch is `refs/pull/<id>/merge`, never `refs/heads/dev`, so it skips the deploy without an extra `Build.Reason` check.

Decision: deploy after the merge, never the PR build itself, because:

- The Dev server would run code that is on no branch and may still be rejected or changed.
- Two open PRs would overwrite each other on the one Dev server.
- A deploying PR build needs the deploy key, so any unreviewed code in a PR could read it.
- Per-PR environments ("review apps") need Environments, which Server 2019 does not have.

The cost: merged code is built twice, in the PR and again on `dev`. Reusing the PR build's output would need pipeline artifacts, also missing on Server 2019.

Checked:

- A PR run in the run list shows the Build stage only.
- `dev` has the same build validation policy as `main`, so everything that reaches the Dev server was built first.

Docs: [Cache task](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/cache-v2), [Pipeline caching](https://learn.microsoft.com/en-us/azure/devops/pipelines/release/caching), [Branch policies (Server 2019)](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops-2019).

## Exercise 5

> Shared template repo and a hardened pipeline.

**Status:** Skipped. I did not want to add an extra repo: a template repo is shared infrastructure, and with one app using these templates it would only be versioning practice. Nothing in the pipeline was changed.

What I would have found on Server 2019, if I pick it up again:

- Templates from another repo (`resources: repositories`, pinned with `ref: refs/tags/v1.0.0`) should work, but were not tested.
- Environment authorisation and the stretch (`extends` with a required-template check) arrived with Server 2020, so they are not possible here.
- Restrictions that should work without a new repo: "Allow access to all pipelines" off on the variable group, and a review of the project's Build Service permissions under Repos → ⋯ → Security.

Docs: [Templates from other repositories (Server 2019)](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates?view=azure-devops-2019#store-templates-in-other-repositories), [Git repository permissions](https://learn.microsoft.com/en-us/azure/devops/repos/git/set-git-repository-permissions?view=azure-devops-2019).
