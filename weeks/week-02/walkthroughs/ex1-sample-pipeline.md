[← Week 2 - Pipelines as code](../week-02-pipelines-as-code.md) | [My notes](../week-02-notes.md) | [Exercises](../week-02-exercises.md#exercise-1-multi-stage-pipeline-for-a-net-app)

# Week 2 - Sample: package pipeline and Dev deploy stage

My result for [Exercise 1](../week-02-exercises.md#exercise-1-multi-stage-pipeline-for-a-net-app): a real work pipeline, anonymised. The app is called `App`, and server addresses, users and keys are placeholders. Why it looks the way it does, and what failed on the way, is in [my notes](../week-02-notes.md#exercise-1).

**Context:**

- On-prem Azure DevOps Server 2019, one self-hosted Windows agent in the pool `Default`. That is why it uses build artifacts, two fixed-name publish tasks and a PowerShell REST download (see the notes).
- `dev`: build, tests, the Dev package (artifact `app-dev-linux-x64`) and an automatic rollout to the Dev server.
- `main`: build, tests and the production package (artifact `app-linux-x64`). Production is a separate pipeline, started by hand.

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
    jobs:
      - job: App
        dependsOn: App_Tests
        pool: 'Default'

        steps:
          # The agent workspace persists between runs; remove stale build output first.
          - task: PowerShell@2
            displayName: 'Clean previous build output'
            inputs:
              targetType: 'inline'
              script: |
                Get-ChildItem -Path '$(Build.SourcesDirectory)' -Recurse -Directory -Force |
                  Where-Object { $_.Name -in @('bin', 'obj') } |
                  ForEach-Object { Remove-Item -Path $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }

          - template: azure-pipelines-templates/build-setup.yml

          # The commit goes into the assembly as SourceRevisionId: the footer shows its first 7 characters.
          - task: DotNetCoreCLI@2
            displayName: 'Build App (dotnet build)'
            inputs:
              command: build
              projects: '**/App.csproj'
              arguments: '--configuration $(buildConfiguration) --no-restore -p:SourceRevisionId=$(Build.SourceVersion)'

          # Package: on 'dev' (for the Dev rollout), on 'main', or when the run is started with paketBauen=true.
          # Framework-dependent and without a RID: the .NET runtime comes from the server's package manager.
          # --no-build reuses the Release build above.
          - task: DotNetCoreCLI@2
            displayName: 'Package App (dotnet publish)'
            condition: and(succeeded(), or(eq(variables['Build.SourceBranch'], 'refs/heads/dev'), eq(variables['Build.SourceBranch'], 'refs/heads/main'), eq(variables['paketBauen'], 'true')))
            inputs:
              command: publish
              publishWebProjects: false
              projects: '**/App.csproj'
              arguments: '--configuration $(buildConfiguration) --no-build --output $(Build.ArtifactStagingDirectory)\app'
              zipAfterPublish: false
              modifyOutputPath: false

          # Tells you on the server which build runs: /opt/app/version.txt. The deploy script checks
          # that the build id in here is the one it was asked to roll out.
          - task: PowerShell@2
            displayName: 'Write version.txt into the package'
            condition: and(succeeded(), or(eq(variables['Build.SourceBranch'], 'refs/heads/dev'), eq(variables['Build.SourceBranch'], 'refs/heads/main'), eq(variables['paketBauen'], 'true')))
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

          # The package leaves the agent: stored with the run, so any agent can download it later.
          # Dev gets its own artifact name, so the production deploy pipeline can never pick up a dev build. Two
          # tasks with fixed names rather than a conditional variable: Azure DevOps Server 2019 failed to load the
          # pipeline with ${{ if }} entries under variables.
          - task: PublishBuildArtifacts@1
            displayName: 'Upload artifact: app-dev-linux-x64'
            condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/dev'))
            inputs:
              PathtoPublish: '$(Build.ArtifactStagingDirectory)\app'
              ArtifactName: 'app-dev-linux-x64'
              publishLocation: 'Container'

          - task: PublishBuildArtifacts@1
            displayName: 'Upload artifact: app-linux-x64'
            condition: and(succeeded(), ne(variables['Build.SourceBranch'], 'refs/heads/dev'), or(eq(variables['Build.SourceBranch'], 'refs/heads/main'), eq(variables['paketBauen'], 'true')))
            inputs:
              PathtoPublish: '$(Build.ArtifactStagingDirectory)\app'
              ArtifactName: 'app-linux-x64'
              publishLocation: 'Container'

      - job: App_Tests

        pool: 'Default'

        steps:
          - template: azure-pipelines-templates/build-setup.yml

          - task: DotNetCoreCLI@2
            displayName: 'Build App.Tests (dotnet build)'
            inputs:
              command: build
              projects: '**/App.Tests.csproj'
              arguments: '--configuration $(buildConfiguration) --no-restore'

          # A red test stops the package and the Dev rollout: the build job and the Deploy stage depend on it.
          - task: DotNetCoreCLI@2
            displayName: 'Run unit tests (dotnet test)'
            inputs:
              command: test
              projects: '**/App.Tests.csproj'
              arguments: '--configuration $(buildConfiguration) --no-restore'

  - template: azure-pipelines-templates/deploy-linux-dev.yml
```

## azure-pipelines-templates/build-setup.yml

The shared setup steps, included by both jobs: long paths, the .NET SDK, and a restore that can read the private NuGet feed.

```yaml
steps:
  # Idempotent machine-wide registry setting, kept here (not agent provisioning) as insurance
  # against a reimaged or newly added agent silently hitting MAX_PATH failures again.
  - task: PowerShell@2
    displayName: 'Powershell script to fix PathTooLongException'
    inputs:
      targetType: inline
      script: Set-ItemProperty 'HKLM:\System\CurrentControlSet\Control\FileSystem' -Name 'LongPathsEnabled' -value 1

  - task: UseDotNet@2
    displayName: 'Use .NET 10'
    inputs:
      version: 10.0.x
      includePreviewVersions: true

  - task: NuGetToolInstaller@1
    displayName: Use latest Nuget 6
    inputs:
      versionSpec: 6.x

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
        dotnet restore "$(Build.Repository.LocalPath)\App.sln" --configfile "$(Build.Repository.LocalPath)\nuget.config" --verbosity normal
        if ($LASTEXITCODE -ne 0) { throw "dotnet restore failed ($LASTEXITCODE)" }
```

Points worth knowing:

- Writing to `HKLM` needs an admin agent account. Once the agent runs as a non-admin user (Exercise 3), this setting belongs in the agent setup instead.
- `includePreviewVersions: true` dates from before .NET 10 was released; now it can pull in a preview SDK unnoticed.
- `NuGetToolInstaller@1` is probably unused: `dotnet restore` does not need `nuget.exe`.
- The restore is a script, not a task: the `VSS_NUGET_*` variables hand the build's token to the Azure Artifacts Credential Provider for the private feed, and the `$LASTEXITCODE` check makes a failed restore fail the step (Windows PowerShell does not do that by itself).

## azure-pipelines-templates/deploy-linux-dev.yml

```yaml
# Automatic rollout to the Dev server. Runs only on 'dev' and only when the whole Build stage (build AND tests)
# succeeded. It downloads the Dev package (build artifact app-dev-linux-x64) that the Build stage stored
# with this run, so it works on any agent in the pool: the package does not have to be on this agent's disk.
# Build artifacts are used, the same kind the production package uses, because they work on the on-prem Azure DevOps
# Server. PublishBuildArtifacts stores it; a REST call downloads it (see the download step).
#
# Secret pipeline variable (Pipelines > the package pipeline > Edit > Variables): deployKeyDev = the private key of
# app-dev-deploy, Base64-encoded (setup-deploy-user.sh dev prints it).
stages:
  - stage: Deploy_dev
    dependsOn: Build
    condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/dev'))
    variables:
      # Agent.TempDirectory is emptied by the agent after every job, so no stale package survives a run.
      - name: publishRoot
        value: '$(Agent.TempDirectory)/app-dev-linux-x64'
      - name: deployHost
        value: '192.0.2.10'
    jobs:
      - job: DeployToLinux_dev

        pool: 'Default'

        steps:
          # Checkout only for deploy/pipeline/package-tar.cs.
          - checkout: self
            fetchDepth: 1

          # Build once, deploy many: fetch the package the Build stage of this run published. Nothing is rebuilt.
          # Via REST rather than DownloadBuildArtifacts@0: its Node/OpenSSL on Server 2019 fails the TLS handshake
          # with the DevOps server ("bad signature"), as in azure-pipelines-deploy.yml. PowerShell uses .NET.
          - task: PowerShell@2
            displayName: 'Download artifact: app-dev-linux-x64'
            env:
              SYSTEM_ACCESSTOKEN: $(System.AccessToken)
            inputs:
              targetType: inline
              script: |
                $ErrorActionPreference = 'Stop'
                [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                $headers = @{ Authorization = "Bearer $env:SYSTEM_ACCESSTOKEN" }
                $name = 'app-dev-linux-x64'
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
                  throw 'The Dev package is missing or incomplete on agent $(Agent.Name): $(publishRoot)/version.txt does not exist. Check that the Build stage published the artifact app-dev-linux-x64.'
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

          # serverHostKey: the server's public host key. Compare its fingerprint with
          # ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub on the server.
          - template: rollout-steps.yml
            parameters:
              packageFolder: '$(publishRoot)'
              serverHost: '192.0.2.10'
              serverHostKey: 'ssh-ed25519 <the server host key>'
              serverUser: 'app-dev-deploy'
              deployScript: '/usr/local/sbin/app-dev-deploy'
              incomingFolder: '/home/app-dev-deploy/incoming'
              keyVariable: 'deployKeyDev'
```

## azure-pipelines-templates/rollout-steps.yml

The shared rollout steps, included by the Dev deploy stage and by the production deploy pipeline: pack the package, copy it over SSH, and run the deploy script on the server.

```yaml
# Packs a finished package folder into a tar.gz and rolls it out to a Linux server over SSH. Used by the Dev stage
# (deploy-linux-dev.yml) and by the production deploy (azure-pipelines-deploy.yml): one code path
# for both, so what is tested on Dev is what runs on production.
#
# The actual rollout is done by the deploy script on the server (deploy/linux/app-deploy.sh). It belongs
# to root and cannot be replaced from here -- that is why sudo may run it without a password.
#
# Parameters:
#   packageFolder   folder that holds the published app and version.txt
#   serverHost      address of the server
#   serverHostKey   the line `ssh-keyscan -t ed25519 <host>` prints, without the host name (pinned, see below)
#   serverUser      deploy user on the server (app-deploy or app-dev-deploy)
#   deployScript    path of the deploy script on the server
#   incomingFolder  inbox of the deploy user
#   keyVariable     NAME of the secret pipeline variable that holds the private key, Base64-encoded

# Mapping form: the on-prem Azure DevOps Server does not accept the list form (- name: x / type: string).
# All parameters are required; an empty default makes a missing one fail loudly further down.
parameters:
  packageFolder: ''
  serverHost: ''
  serverHostKey: ''
  serverUser: ''
  deployScript: ''
  incomingFolder: ''
  keyVariable: ''

steps:
  # One archive instead of hundreds of single files over SFTP. The build id comes from version.txt in the package,
  # not from an input: it is the one the script checks again on the server.
  # The agent has no tar.exe (older than Windows 10 1803), so the archive is made by a small file-based C# app,
  # which needs the .NET 10 SDK. The deploy jobs never install it themselves, so it is made sure of here instead
  # of relying on whatever the agent happens to have.
  - task: UseDotNet@2
    displayName: 'Use .NET 10'
    inputs:
      version: 10.0.x
      includePreviewVersions: true

  - task: PowerShell@2
    displayName: 'Pack the package'
    env:
      DOTNET_NOLOGO: 'true'
      DOTNET_CLI_TELEMETRY_OPTOUT: 'true'
    inputs:
      targetType: inline
      script: |
        $ErrorActionPreference = 'Stop'
        $app = '${{ parameters.packageFolder }}'
        $version = Get-Content (Join-Path $app 'version.txt') -ErrorAction Stop
        $id = ($version | Where-Object { $_ -like 'build=*' }) -replace '^build=', ''
        if ($id -notmatch '^\d+$') { throw "version.txt in the package names no build id." }
        $out = Join-Path "$(Build.ArtifactStagingDirectory)" 'upload'
        New-Item -ItemType Directory -Force $out | Out-Null
        $tar = Join-Path $out "app-$id.tar.gz"
        dotnet run "$(Build.SourcesDirectory)\deploy\pipeline\package-tar.cs" -- $app $tar
        if ($LASTEXITCODE -ne 0) { throw "Packing the package failed ($LASTEXITCODE)." }
        Write-Host ($version -join ' | ')
        Write-Host "##vso[task.setvariable variable=deployBuildId]$id"

  # Git's OpenSSH instead of CopyFilesOverSSH@0/SSH@0: their Node/OpenSSL on Server 2019 fails already at the
  # server's host key. The agent has Git for Windows with OpenSSH. The key therefore comes from a secret variable
  # (Base64 of the private key), not from a service connection. The host key is pinned: a foreign server aborts
  # instead of receiving the package.
  # Exit codes of the script: 0 rolled out, 4 rolled back, otherwise an error.
  - task: PowerShell@2
    displayName: 'Roll out'
    env:
      DEPLOY_KEY: $(${{ parameters.keyVariable }})
    inputs:
      targetType: inline
      # Git's ssh writes messages to stderr; with "stop" PowerShell would abort on them.
      errorActionPreference: continue
      script: |
        $git = 'C:\Program Files\Git\usr\bin'
        $key = "$env:DEPLOY_KEY".Trim()
        if (-not $key -or $key -like '$(*') { throw "The secret variable ${{ parameters.keyVariable }} is missing (setup-deploy-user.sh, step 4)." }

        # Everything in one folder, and only relative paths for ssh/scp: Git's tools read "C:" as a host name.
        $work = Join-Path "$(Agent.TempDirectory)" 'rollout'
        Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
        New-Item -ItemType Directory $work | Out-Null
        Push-Location $work
        try {
          [IO.File]::WriteAllBytes("$work\key", [Convert]::FromBase64String($key))
          [IO.File]::WriteAllText("$work\known_hosts", "${{ parameters.serverHost }} ${{ parameters.serverHostKey }}`n")
          Copy-Item "$(Build.ArtifactStagingDirectory)\upload\app-$(deployBuildId).tar.gz" $work
          $options = '-i', 'key', '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
                     '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile=known_hosts'
          $target = '${{ parameters.serverUser }}@${{ parameters.serverHost }}'

          & "$git\scp.exe" @options "app-$(deployBuildId).tar.gz" "${target}:${{ parameters.incomingFolder }}/"
          if ($LASTEXITCODE -ne 0) { throw "Copying to the server failed ($LASTEXITCODE)." }

          & "$git\ssh.exe" @options $target 'sudo ${{ parameters.deployScript }} $(deployBuildId)'
          switch ($LASTEXITCODE) {
            0 { Write-Host "Rolled out." }
            4 { throw "Failed and rolled back -- the old version runs again." }
            default { throw "${{ parameters.deployScript }} ended with $LASTEXITCODE." }
          }
        } finally {
          Pop-Location
          Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
        }
```

Points worth knowing:

- Old-style parameters (`name: ''`): Azure DevOps Server 2019 rejects the typed list form, so there are no types and no `values:` checks.
- `${{ parameters.x }}` is filled in when the YAML is expanded; `$(x)` just before a step runs. `$(${{ parameters.keyVariable }})` combines both: the name at expansion time, the secret value at run time, masked.
- `##vso[task.setvariable variable=deployBuildId]` hands the build id from the "Pack" step to the "Roll out" step.
- Host key pinning: `StrictHostKeyChecking=yes` with a `known_hosts` file written from the parameter, so the package only goes to the server with exactly this key.
- The key file lives in a temporary folder that `finally` deletes, whether the rollout succeeds or fails.
- The deploy script on the server owns the rollback: exit code 4 means "failed, old version restored".
- `includePreviewVersions: true` is here too; see the improvements table in the notes.

**What to look at:**

- `dependsOn: App_Tests` on the build job: a red test means no package.
- The two publish tasks with opposite branch conditions: one artifact name per purpose, so a dev build can never reach production.
- The deploy stage's `condition`: only `dev` deploys, and only when the whole Build stage succeeded.
- The REST download plus the `version.txt` pre-flight check: the deploy uses exactly the package this run built, on whichever agent it lands.
