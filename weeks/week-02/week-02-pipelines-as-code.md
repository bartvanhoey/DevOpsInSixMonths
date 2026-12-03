[Overview](../../README.md) | [My notes](week-02-notes.md) | [Exercises](week-02-exercises.md) | [← Week 1](../week-01/week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [Week 3 →](../week-03/week-03-linux-performance-for-sre.md)

# Week 2 - Pipelines as code

*Phase 1: Foundations for DevOps and SRE (Weeks 1-4)*

- [ ] **Done**

**Goal:** Turn pipelines into reviewed, reusable, versioned code: a shared template repo and an app pipeline that consumes it, with approvals, caching and PR validation.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-02-exercises.md](week-02-exercises.md); your results and write-ups go in [week-02-notes.md](week-02-notes.md).

**Reading:**

- Azure DevOps documentation: [YAML schema reference](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/), ["Templates"](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates) (the template types and template expressions), ["Environments"](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/environments), ["Approvals and checks"](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals), ["Pipeline caching"](https://learn.microsoft.com/en-us/azure/devops/pipelines/caching/), ["Secure your pipelines"](https://learn.microsoft.com/en-us/azure/devops/pipelines/security/overview) (the security overview), ["Branch policies"](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies-overview).
- *[The DevOps Handbook](https://itrevolution.com/product/the-devops-handbook-second-edition/)*: the part on the deployment pipeline (build once, deploy many).
- *[Accelerate](https://itrevolution.com/product/accelerate/)*: the chapter on technical practices (continuous delivery and version control).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Multi-stage YAML pipelines and the existing .NET pipeline | 1.5 h | 1 |
| 2 | Templates: steps, jobs, stages and parameters | 1.5 h | 2 |
| 3 | Variables, secrets, environments, approvals and agents | 1.5 h | 3 |
| 4 | Caching, branch policies and PR validation | 1 h | 4 |
| 5 (weekend) | Pipeline security and the shared template repo | 1.5-2 h | 5 + deliverable |

## Session 1: Multi-stage YAML pipelines (Exercise 1)

- **Structure:** `trigger`, `pr`, `pool`, `variables`, then `stages` which contain `jobs` which contain `steps`. A stage is a unit of approval and ordering, a job is a unit that runs on one agent, a step is a task or script.
- **Dependencies:** stages run in order by default; use `dependsOn` and `condition` to build a graph (for example a deploy stage that only runs on `main`).
- **Build once, deploy many:** build and test in a Build stage, publish the result as a pipeline artifact, and let every later stage consume that same artifact. Never rebuild per environment.
- **Classic release pipelines vs YAML:** YAML lives in Git, is reviewed in pull requests and has history. That is the point of this week.
- **On-prem caveat:** Azure DevOps Server lags behind the cloud service. Some keywords and checks exist only in newer server versions, so verify each feature against your server's version in its documentation before you rely on it.
- **Pitfalls:**
  - Indentation errors: use an editor with YAML validation, and the pipeline editor's validate function.
  - `condition` on a job replaces the default `succeeded()`; write `and(succeeded(), ...)` if you still want that.
  - Macro (`$(var)`), template (`${{ }}`) and runtime (`$[ ]`) expressions are evaluated at different times.

**Write down:** your current .NET pipeline as stages and jobs on one line each, and which parts are copy-pasted in other repos.

## Session 2: Templates (Exercise 2)

- **Four template kinds:** `steps`, `jobs`, `stages` and `variables` templates. You include them with `template:` and pass `parameters:`.
- **Parameters:** typed (`string`, `boolean`, `number`, `object`, `step`, and others in the schema reference), with defaults and optional `values:` to restrict input. They are expanded at compile time with `${{ parameters.name }}`.
- **Template expressions:** `${{ if }}`, `${{ else }}` and `${{ each }}` let a template generate steps or jobs from parameters.
- **Templates in another repository:** declare `resources: repositories:` with a `name` and `type: git`, and reference the file as `template: path/file.yml@alias`. Pin the template repo to a tag with `ref: refs/tags/v1.0.0` so a template change cannot break every consumer at once.
- **Versioning:** treat the template repo like a library: semantic version tags, a changelog, and a deprecation path.
- **Extends templates:** `extends:` forces a pipeline to use a template, which is the basis for enforced standards (see session 5).
- **Pitfalls:**
  - Template expressions cannot read runtime values such as step outputs.
  - Over-parameterising makes a template harder to use than copy-paste. Start small and add a parameter when a second consumer needs it.

**Write down:** which steps in your pipeline are identical across repos and would become the first template.

## Session 3: Variables, secrets, environments and agents (Exercise 3)

- **Variables:** pipeline YAML variables, **variable groups** (shared, defined in the Library) and runtime parameters. Mark secrets as secret: they are masked in logs and not passed to scripts automatically (map them through `env:`).
- **Secrets on-prem without Key Vault:** secret variables in a variable group (stored encrypted by the server), or secure files for certificates and keys. Restrict who can use and edit a group, and require approval to use it in a pipeline. Never put a secret in YAML, in Git, or in a command line argument visible in logs. Week 15 comes back to real secret management.
- **Environments:** a named deployment target with history. Use `deployment` jobs with `environment:` so that runs show up per environment. **Approvals and checks** (manual approval, branch control, business hours and others, depending on your server version) are configured on the environment, not in YAML, so a pipeline author cannot remove them.
- **Deployment strategies:** `runOnce` is the common one; `rolling` and `canary` exist for some target types. The Kubernetes weeks come later.
- **Self-hosted agents and pools:** an agent is a process you run; a pool is a group of agents. Use demands or separate pools to route work (for example a Linux pool and a Windows pool). Run the agent as an unprivileged user, as a systemd service, and keep it patched. Ephemeral or containerised agents reduce the leftover state between runs.
- **Pitfalls:**
  - The agent user's permissions are the pipeline's permissions. Do not run it as root or with broad sudo.
  - Agents that keep state (a cache of NuGet packages, old Docker images) cause "works on this agent" bugs; clean up regularly.

**Write down:** where your secrets live today and who can read them.

## Session 4: Caching, branch policies and PR validation (Exercise 4)

- **Pipeline caching:** the `Cache@2` task restores a directory by key and saves it at the end of the job. For NuGet, key on a hash of your lock files or project files and `restoreKeys` for partial hits. The `NUGET_PACKAGES` environment variable points the restore at a folder you can cache. Check the task's documentation for current inputs.
- **Measure, do not assume:** compare the restore step's duration with and without a cache hit. A cache that saves five seconds is not worth the complexity.
- **PR validation:** a branch policy on `main` with a build validation policy runs a pipeline for each pull request. Make it fast: build and unit tests only, no deployment.
- **Branch policies:** require a minimum number of reviewers, linked work items, resolved comments, and a passing build. Forbid direct pushes to `main`. These policies are what make "reviewed code" real.
- **Pitfalls:**
  - Fork or branch PRs and secrets: keep PR builds free of production secrets.
  - A required build that is flaky trains people to ignore it. Fix or remove flaky tests.

**Write down:** the p50 build time before and after caching.

## Session 5 (weekend): Pipeline security and the template repo (Exercise 5)

- **Least privilege:** the build service identity should only have the access it needs. Check the scope of the job access token (project-scoped vs collection-scoped) in your server's settings, and limit what the pipeline can read.
- **Protected resources:** environments, service connections, variable groups, secure files and agent pools can each be restricted so that a pipeline must be explicitly authorised before it uses them. Prefer "authorise specific pipelines" over "grant access to all pipelines".
- **Required templates:** a check on a protected resource can require that a pipeline extends a given template. This lets the platform team enforce a standard without reviewing every pipeline.
- **Threat model in one line:** anyone who can edit a pipeline can run code on your agents with the pipeline's permissions. Reviews on pipeline changes matter as much as reviews on app code.
- **Shared template repo:** move the common steps into one repo (for example `pipeline-templates`) with `steps/`, `jobs/` and `stages/` folders, a README with usage examples, and a version tag. Convert one real .NET pipeline to consume it and compare line counts.

**Write down:** the three resources in your setup that should be restricted but are not.

## Deliverable

A shared template repo (steps, jobs or stages templates with parameters, tagged with a version) and one app pipeline that consumes it from a pinned tag, with build validation on `main`, caching, and a deployment job tied to an environment with an approval.

## What you should be able to explain at the end of the week

- The difference between a stage, a job and a step, and when each expression type is evaluated.
- How a template in another repo is referenced and why you pin it to a tag.
- Where approvals and checks live and why they are not in the YAML.
- What a cache key is and how to tell whether the cache helps.
- Why pipeline edit rights are effectively code execution rights on your agents.

---

[Overview](../../README.md) | [My notes](week-02-notes.md) | [Exercises](week-02-exercises.md) | [← Week 1](../week-01/week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [Week 3 →](../week-03/week-03-linux-performance-for-sre.md)
