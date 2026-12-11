[← Week 2 - Pipelines as code](../week-02-pipelines-as-code.md) | [My notes](../week-02-notes.md#exercise-2) | [Exercises](../week-02-exercises.md#exercise-2-extract-templates-and-parameters)

# Week 2 - Sample: the pipeline split into templates

My result for [Exercise 2](../week-02-exercises.md#exercise-2-extract-templates-and-parameters): the pipeline of [Exercise 1](ex1-sample-pipeline.md), split into four templates. Same app, same anonymisation: the app is called `App`, and server addresses, users and keys are placeholders. How I got there, step by step, is in [my notes](../week-02-notes.md#exercise-2).

**Context:**

- On-prem Azure DevOps Server 2019. Every template uses the old mapping form for parameters (`name: default`): the server rejects the typed list form (`- name:` / `type:`), so there are no types, no `values:` and no runtime parameters.
- Behaviour is unchanged from Exercise 1: `dev` builds, tests, packages and deploys to the Dev server; `main` builds the production package; `paketBauen=true` builds the production package on any branch.
- `azure-pipelines.yml` went from 117 to 69 lines (81 to 49 without comments and blank lines).

| File | Kind | Replaces |
| --- | --- | --- |
| `dotnet-build.yml` | steps | setup, build and test in both jobs |
| `build-setup.yml` | steps | unchanged role, now with a `solution` parameter; included by `dotnet-build.yml` |
| `package-steps.yml` | steps | publish, version.txt and the two uploads, with the package rule worked out once |
| `deploy-stage.yml` | stages | `deploy-linux-dev.yml`; a second environment is one more call |
| `rollout-steps.yml` | steps | unchanged, see the [Exercise 1 sample](ex1-sample-pipeline.md#azure-pipelines-templatesrollout-stepsyml) |

## azure-pipelines.yml

```yaml
# Package pipeline. Guide: docs/deployment-linux.md.
#
#   dev   build, tests, the Dev package (artifact app-dev-linux-x64), and (when green) an automatic
#         rollout of that artifact to the Dev server
#   main  build, tests, and the production package (artifact app-linux-x64, with version.txt).
#         A push to main NEVER deploys: production is rolled out by azure-pipelines-deploy.yml on a click.
#   any   with paketBauen=true (a variable settable when running the pipeline) the production package is
#         built to check it before a merge. It is never deployed from there.

trigger:
  - dev
  - main

variables:
  buildConfiguration: 'Release'

stages:
  - stage: Build
    displayName: 'Build and package'
    jobs:
      - job: App
        displayName: 'Build and package the app'
        dependsOn: App_Tests
        pool: 'Default'
        workspace:
          clean: outputs

        steps:
          # The commit goes into the assembly as SourceRevisionId: the footer shows its first 7 characters.
          - template: azure-pipelines-templates/dotnet-build.yml
            parameters:
              solution: 'App.sln'
              project: '**/App.csproj'
              configuration: '$(buildConfiguration)'
              buildArguments: '-p:SourceRevisionId=$(Build.SourceVersion)'
              runTests: 'false'

          - template: azure-pipelines-templates/package-steps.yml
            parameters:
              project: '**/App.csproj'
              configuration: '$(buildConfiguration)'
              devArtifactName: 'app-dev-linux-x64'
              prodArtifactName: 'app-linux-x64'

      - job: App_Tests
        displayName: 'Unit tests'
        pool: 'Default'
        steps:
          # A red test stops the package and the Dev rollout: the build job and the Deploy stage depend on it.
          - template: azure-pipelines-templates/dotnet-build.yml
            parameters:
              solution: 'App.sln'
              project: '**/App.Tests.csproj'
              configuration: '$(buildConfiguration)'

  # Secret pipeline variable deployKeyDev = private key of app-dev-deploy, Base64
  # (setup-deploy-user.sh dev prints it). Host key fingerprint:
  # <the fingerprint> (ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub).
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

## azure-pipelines-templates/dotnet-build.yml

```yaml
# Setup + restore, build one project, and optionally run its tests.
# Mapping form: Azure DevOps Server 2019 does not accept the list form (- name: x / type: string).
parameters:
  solution: ''            # for the restore, e.g. App.sln
  project: ''             # the project to build, e.g. **/App.csproj
  configuration: 'Release'
  buildArguments: ''      # extra arguments for dotnet build
  runTests: 'true'

steps:
  # Same folder, so no path prefix: template paths are relative to this file.
  - template: build-setup.yml
    parameters:
      solution: ${{ parameters.solution }}

  - task: DotNetCoreCLI@2
    displayName: 'Build ${{ parameters.project }} (dotnet build)'
    inputs:
      command: build
      projects: '${{ parameters.project }}'
      arguments: '--configuration ${{ parameters.configuration }} --no-restore ${{ parameters.buildArguments }}'

  - ${{ if eq(parameters.runTests, 'true') }}:
      - task: DotNetCoreCLI@2
        displayName: 'Run unit tests (dotnet test)'
        inputs:
          command: test
          projects: '${{ parameters.project }}'
          arguments: '--configuration ${{ parameters.configuration }} --no-restore'
```

## azure-pipelines-templates/build-setup.yml

```yaml
# Shared setup: long paths, the .NET SDK, and a restore that can read the private NuGet feed.
# Mapping form: Azure DevOps Server 2019 does not accept the list form (- name: x / type: string).
parameters:
  solution: ''   # path relative to the repo root, e.g. App.sln

steps:
  # Needs an admin agent; moves to the agent setup in Exercise 3.
  - task: PowerShell@2
    displayName: 'Enable long paths (registry)'
    inputs:
      targetType: inline
      script: Set-ItemProperty 'HKLM:\System\CurrentControlSet\Control\FileSystem' -Name 'LongPathsEnabled' -value 1

  - task: UseDotNet@2
    displayName: 'Use .NET 10 SDK'
    inputs:
      version: 10.0.x

  # The internal feed CompanyLibraries needs the build's own token. nuget.config maps Company.* to that feed.
  - task: PowerShell@2
    displayName: 'Restore Nuget Packages'
    env:
      SYSTEM_ACCESSTOKEN: $(System.AccessToken)
    inputs:
      targetType: inline
      script: |
        $token = $env:SYSTEM_ACCESSTOKEN
        $feed = "https://devops-server:8080/DefaultCollection/_packaging/CompanyLibraries/nuget/v3/index.json"
        $env:VSS_NUGET_ACCESSTOKEN = $token
        $env:VSS_NUGET_URI_PREFIXES = "https://devops-server:8080/"
        $endpoints = @{ endpointCredentials = @( @{ endpoint = $feed; username = "AzureDevOps"; password = $token } ) } | ConvertTo-Json -Compress
        $env:VSS_NUGET_EXTERNAL_FEED_ENDPOINTS = $endpoints
        dotnet restore "$(Build.Repository.LocalPath)\${{ parameters.solution }}" --configfile "$(Build.Repository.LocalPath)\nuget.config" --verbosity normal
        if ($LASTEXITCODE -ne 0) { throw "dotnet restore failed ($LASTEXITCODE)" }
```

## azure-pipelines-templates/package-steps.yml

```yaml
# Packages one project: publish (no rebuild), version.txt, and upload as a build artifact.
# Packages only on 'dev' (for the Dev rollout), on 'main', or when the run is started with paketBauen=true.
# The first step works that out once; the other steps read its answer (packageApp).
# Two upload tasks with fixed artifact names, never a name computed at run time: a dev build can never
# reach production.
# Mapping form: Azure DevOps Server 2019 does not accept the list form (- name: x / type: string).
parameters:
  project: ''             # e.g. **/App.csproj
  configuration: 'Release'
  devArtifactName: ''     # e.g. app-dev-linux-x64
  prodArtifactName: ''    # e.g. app-linux-x64

steps:
  - task: PowerShell@2
    displayName: 'Package: decide whether to package'
    inputs:
      targetType: inline
      script: |
        $branch = '$(Build.SourceBranch)'
        # From the environment, not as $(paketBauen): when the variable is not set, the macro stays as text
        # and PowerShell runs it as a command. An unset variable is simply empty here.
        $paketBauen = "$env:PAKETBAUEN"
        $package = ($branch -eq 'refs/heads/dev') -or ($branch -eq 'refs/heads/main') -or ($paketBauen -eq 'true')
        Write-Host "Branch $branch, paketBauen '$paketBauen': package = $package"
        Write-Host "##vso[task.setvariable variable=packageApp]$($package.ToString().ToLower())"

  # Framework-dependent and without a RID: the .NET runtime comes from the server's package manager.
  # --no-build reuses the build of dotnet-build.yml.
  - task: DotNetCoreCLI@2
    displayName: 'Package: publish (framework-dependent)'
    condition: and(succeeded(), eq(variables['packageApp'], 'true'))
    inputs:
      command: publish
      publishWebProjects: false
      projects: '${{ parameters.project }}'
      arguments: '--configuration ${{ parameters.configuration }} --no-build --output $(Build.ArtifactStagingDirectory)\app'
      zipAfterPublish: false
      modifyOutputPath: false

  # Tells you on the server which build runs. The deploy script checks that the build id in here
  # is the one it was asked to roll out.
  - task: PowerShell@2
    displayName: 'Package: write version.txt'
    condition: and(succeeded(), eq(variables['packageApp'], 'true'))
    inputs:
      targetType: inline
      script: |
        $lines = @(
          "build=$(Build.BuildId)",
          "number=$(Build.BuildNumber)",
          "commit=$(Build.SourceVersion)",
          "built=$((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))"
        )
        [IO.File]::WriteAllText("$(Build.ArtifactStagingDirectory)\app\version.txt", ($lines -join "`n") + "`n")

  # Stored with the run, so any agent can download it later.
  - task: PublishBuildArtifacts@1
    displayName: 'Upload: Dev package (${{ parameters.devArtifactName }})'
    condition: and(succeeded(), eq(variables['packageApp'], 'true'), eq(variables['Build.SourceBranch'], 'refs/heads/dev'))
    inputs:
      PathtoPublish: '$(Build.ArtifactStagingDirectory)\app'
      ArtifactName: '${{ parameters.devArtifactName }}'
      publishLocation: 'Container'

  - task: PublishBuildArtifacts@1
    displayName: 'Upload: production package (${{ parameters.prodArtifactName }})'
    condition: and(succeeded(), eq(variables['packageApp'], 'true'), ne(variables['Build.SourceBranch'], 'refs/heads/dev'))
    inputs:
      PathtoPublish: '$(Build.ArtifactStagingDirectory)\app'
      ArtifactName: '${{ parameters.prodArtifactName }}'
      publishLocation: 'Container'
```

## azure-pipelines-templates/deploy-stage.yml

```yaml
# Deploy stage for one Linux environment (Dev now, Test later): download this run's build artifact over REST,
# pre-flight checks, then rollout-steps.yml. Runs only on the given branch and only when the whole Build stage
# (build AND tests) succeeded.
# REST download, not DownloadBuildArtifacts@0: its Node/OpenSSL on Server 2019 fails the TLS handshake with the
# DevOps server ("bad signature"). PowerShell uses .NET.
#
# Mapping form: Azure DevOps Server 2019 does not accept the list form (- name: x / type: string).
# All parameters are required; an empty default makes a missing one fail loudly further down.
parameters:
  environmentName: ''   # Dev, Test: stage Deploy_<name>, job DeployToLinux_<name>. Letters, digits, _ only.
  artifactName: ''      # build artifact to deploy; must match the name package-steps.yml uploads
  branch: ''            # the only branch that deploys here, e.g. refs/heads/dev
  deployHost: ''        # server address
  serverHostKey: ''     # 'ssh-ed25519 AAAA...', pinned (see rollout-steps.yml)
  serverUser: ''        # deploy user on the server
  deployScript: ''      # deploy script on the server
  incomingFolder: ''    # inbox of the deploy user
  keyVariable: ''       # NAME of the secret variable with the Base64 private key, e.g. deployKeyDev

stages:
  - stage: Deploy_${{ parameters.environmentName }}
    displayName: 'Deploy-${{ parameters.environmentName }}'
    dependsOn: Build
    condition: and(succeeded(), eq(variables['Build.SourceBranch'], '${{ parameters.branch }}'))
    variables:
      # Agent.TempDirectory is emptied by the agent after every job, so no stale package survives a run.
      - name: publishRoot
        value: '$(Agent.TempDirectory)/${{ parameters.artifactName }}'
      # The one place the address is written; the pre-flight check and the rollout both read it.
      - name: deployHost
        value: '${{ parameters.deployHost }}'
    jobs:
      - job: DeployToLinux_${{ parameters.environmentName }}
        pool: 'Default'
        steps:
          # Checkout only for deploy/pipeline/package-tar.cs.
          - checkout: self
            fetchDepth: 1

          # Build once, deploy many: fetch the package the Build stage of this run published. Nothing is rebuilt.
          - task: PowerShell@2
            displayName: 'Download artifact: ${{ parameters.artifactName }}'
            env:
              SYSTEM_ACCESSTOKEN: $(System.AccessToken)
            inputs:
              targetType: inline
              script: |
                $ErrorActionPreference = 'Stop'
                [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                $headers = @{ Authorization = "Bearer $env:SYSTEM_ACCESSTOKEN" }
                $name = '${{ parameters.artifactName }}'
                $uri = "$(System.TeamFoundationCollectionUri)$(System.TeamProjectId)/_apis/build/builds/$(Build.BuildId)/artifacts?artifactName=$name&api-version=5.1"
                $artifact = Invoke-RestMethod -Headers $headers -Uri $uri
                if (-not $artifact.resource.downloadUrl) { throw "Build $(Build.BuildId) has no artifact $name." }

                $zip = Join-Path "$(Agent.TempDirectory)" "$name.zip"
                Invoke-WebRequest -UseBasicParsing -Headers $headers -Uri $artifact.resource.downloadUrl -OutFile $zip
                # The zip holds the folder $name, which is publishRoot.
                Remove-Item -Recurse -Force '$(publishRoot)' -ErrorAction SilentlyContinue
                Expand-Archive -Path $zip -DestinationPath "$(Agent.TempDirectory)" -Force
                Remove-Item $zip
                Write-Host "Package of build $(Build.BuildId) unpacked to $(publishRoot)."

          - task: PowerShell@2
            displayName: 'Pre-flight: package, tools, server'
            inputs:
              targetType: 'inline'
              script: |
                $ErrorActionPreference = 'Stop'
                # Fail early, before the key is written or the server is touched, and say what is wrong.
                # 1. The downloaded package must be complete: version.txt is written last in the Build stage.
                if (-not (Test-Path '$(publishRoot)/version.txt')) {
                  throw 'The ${{ parameters.environmentName }} package is missing or incomplete on agent $(Agent.Name): $(publishRoot)/version.txt does not exist. Check that the Build stage published the artifact ${{ parameters.artifactName }}.'
                }
                # 2. ssh and scp: Git for Windows, or OpenSSH in PATH.
                foreach ($tool in 'ssh', 'scp') {
                  if (-not (Test-Path "C:\Program Files\Git\usr\bin\$tool.exe") -and -not (Get-Command $tool -ErrorAction SilentlyContinue)) {
                    throw "$tool was not found on agent '$(Agent.Name)'. Install Git for Windows (C:\Program Files\Git\usr\bin) or OpenSSH on the agent."
                  }
                }
                # 3. The server must be reachable from this agent on the ssh port.
                $client = New-Object System.Net.Sockets.TcpClient
                $reachable = $false
                try {
                  $iar = $client.BeginConnect('$(deployHost)', 22, $null, $null)
                  $reachable = $iar.AsyncWaitHandle.WaitOne(5000) -and $client.Connected
                } catch {
                  $reachable = $false
                } finally {
                  $client.Close()
                }
                if (-not $reachable) {
                  throw "Agent '$(Agent.Name)' cannot reach $(deployHost):22 within 5 seconds. Check the network or VPN between the agent and the server."
                }
                Write-Host "Pre-flight OK on agent '$(Agent.Name)': package downloaded, ssh/scp found, $(deployHost):22 reachable."

          # serverHostKey: compare its fingerprint with ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub on the server.
          - template: rollout-steps.yml
            parameters:
              packageFolder: '$(publishRoot)'
              serverHost: '$(deployHost)'
              serverHostKey: '${{ parameters.serverHostKey }}'
              serverUser: '${{ parameters.serverUser }}'
              deployScript: '${{ parameters.deployScript }}'
              incomingFolder: '${{ parameters.incomingFolder }}'
              keyVariable: '${{ parameters.keyVariable }}'
```

**What to look at:**

- `${{ parameters.x }}` is filled in when the YAML is expanded, before the run; `$(x)` when a step starts. Passing `'$(buildConfiguration)'` or `'$(deployHost)'` as a parameter value works because the expansion only copies the text.
- `runTests` is a string, not a boolean: without types, `eq(parameters.runTests, 'true')` compares text. The `${{ if }}` in `dotnet-build.yml` leaves the test step out of the expanded pipeline instead of skipping it at run time.
- `package-steps.yml` decides "package or not" in one PowerShell step and hands the answer on as the runtime variable `packageApp`; `paketBauen` is read as `$env:PAKETBAUEN`, because `$(paketBauen)` stays as text when the variable is not set.
- The artifact names stay fixed per upload task: only the yes/no is decided at run time, so a dev build can never reach production.
- `deploy-stage.yml` builds its stage and job names from `environmentName`, and writes the server address once, as the stage variable `deployHost`.
- Template paths are relative to the including file: `dotnet-build.yml` includes `build-setup.yml` without a folder prefix.
