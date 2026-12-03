[← Week 12 - Terraform II: modules, state and pipelines](week-12-terraform-ii-modules-state-and-pipelines.md) | [My notes](week-12-notes.md)

# Week 12 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-12-terraform-ii-modules-state-and-pipelines.md).

**Lab note:** these exercises use the VPS from week 11 (hcloud provider; OpenTofu commands are the same as Terraform's). **No VPS?** Use any provider you can create and destroy cheaply, or use the `local` and `random` providers for exercises 1 to 4 (a module that writes a file is enough to practise state, `moved` and drift). The pipeline exercise works the same.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | A VPS module with inputs and outputs | 1 |
| 2 | Remote state with locking | 2 |
| 3 | Drift, `moved`, `import`: break it on purpose | 3 |
| 4 | Validation, a test and a linter | 4 |
| 5 | Pipeline: plan on PR, gated apply | 5 |

## Exercise 1: A VPS module with inputs and outputs

**Task:**

1. Move your week 11 server definition into `terraform/modules/vps/` with `variables.tf`, `outputs.tf`, `versions.tf` and `main.tf`.
2. Create `terraform/envs/dev/` that calls the module. Provider configuration and the token (`HCLOUD_TOKEN` as an environment variable) stay in the environment directory.
3. Pin `required_version` and the provider version, and commit `.terraform.lock.hcl`.
4. Use `moved` blocks so an existing server is not recreated when it moves into the module.

```bash
cd terraform/envs/dev
terraform init
terraform fmt -recursive
terraform validate
terraform plan
```

**Done when:**

- `terraform plan` in `envs/dev` reports no changes for an already existing server (thanks to `moved`), or a clean create for a fresh one.
- The module has at least three variables with types and descriptions, and an output with the server's IPv4 address.
- `.terraform.lock.hcl` is committed and `.terraform/` and `*.tfstate*` are in `.gitignore`.

**Hints:**

- `terraform providers lock` can add lock entries for more platforms (for example `linux_amd64` and `linux_arm64`) so the lock file works on both your WSL2 box and an arm64 agent.
- If `plan` wants to destroy and recreate the server, check the `moved` addresses with `terraform state list`.

**Stretch:** add a second module call with a different name and size and confirm the two do not interfere.

## Exercise 2: Remote state with locking

**Task:**

1. Create a private bucket (S3-compatible) or an Azure Storage container for state, with versioning or soft delete turned on if the service offers it. Create credentials that can access only that bucket.
2. Add a `backend` block to `envs/dev/backend.tf` with non-secret settings only. Check the backend documentation for the exact arguments for your storage and tool version.
3. Run `terraform init -migrate-state` and confirm the state moved.
4. Prove that locking works: start a long `plan` or `apply` in one terminal and run `plan` in a second one.

```bash
terraform init -migrate-state
terraform state list
terraform plan -lock-timeout=10s
```

**Done when:**

- `terraform state list` still shows your resources and the local `terraform.tfstate` is removed or empty.
- The second run fails with a "state is locked" style message (or waits, then fails after the timeout), and succeeds after the first run ends.
- Credentials are not in any committed file.

**Hints:**

- Locking for the `s3` backend depends on your tool version and the storage; read the current backend documentation to see which locking option applies to you.
- To simulate a held lock without a long apply, you can start `terraform apply` and leave it at the confirmation prompt.
- If a lock stays after a crashed run, `terraform force-unlock LOCK_ID` removes it. Use it only when you are sure no run is active.

**Stretch:** give the pipeline credentials write access to the state and your personal credentials read-only access, then check that `apply` from your laptop is refused.

## Exercise 3: Drift, moved, import: break it on purpose

**Task:**

1. **Drift:** delete the server in the provider console (or change a tag or a label by hand). Run `terraform plan -detailed-exitcode` and note the exit code. Run `terraform apply` to restore it.
2. **Lose state and recover:** work on a copy to stay safe. Copy `envs/dev` to a scratch directory with a local backend (or empty the state key on purpose in a test bucket path), run `plan` and see that it wants to create everything. Add an `import` block for the existing server, run `plan`, then `apply`.
3. **Rename:** rename a resource in code, first without a `moved` block (read the destroy and create plan, do not apply), then with one.

```bash
terraform plan -detailed-exitcode; echo "exit code: $?"
terraform plan -generate-config-out=generated.tf
terraform apply -refresh-only
```

**Done when:**

- You recorded the exit codes: 0 (clean), 2 (changes) and, if you made a syntax error on purpose, 1.
- After recovery `terraform plan` shows "No changes" and the state lists the server.
- The rename plan without `moved` shows a destroy and create, and with `moved` shows only a state move.

**Hints:**

- The import id for each resource type is in the provider documentation, on the resource's page. For many hcloud resources it is the numeric id shown by the provider API or the `hcloud` CLI.
- `-generate-config-out` writes a draft of the resource. Remove computed arguments the provider rejects and compare with your module.
- After the exercise, remove or merge the `import` blocks; they are meant to be temporary.

**Stretch:** write a scheduled pipeline (daily) that runs `plan -detailed-exitcode` and fails on exit code 2, so drift shows up as a red run.

## Exercise 4: Validation, a test and a linter

**Task:**

1. Add a `validation` block to one module variable (for example the server name must match a pattern, or the server type must be in an allowed list).
2. Write `tests/vps.tftest.hcl` in the module with at least two `run` blocks using `command = plan`: one with valid input that checks an output or attribute, and one with invalid input where you expect the failure (`expect_failures`).
3. Run `terraform test`.
4. Run `tflint` (with the plugin for your provider) and one of `checkov` or `trivy config` on the `terraform/` directory. Fix or explicitly suppress each finding with a comment.

```bash
terraform test
tflint --init && tflint --recursive
trivy config terraform/
```

**Done when:**

- `terraform test` passes, and breaking the validation rule makes the second test (or the first) fail as expected.
- You have a short list of scanner findings, each marked as fixed or accepted with a reason.

**Hints:**

- The `terraform test` syntax is in the "tests" section of the documentation; the file extension must be `.tftest.hcl`. OpenTofu's test command has its own documentation, check it if you use `tofu`.
- With `command = plan` and a provider that needs credentials, provide a dummy token variable or use `mock_provider` if your version supports it (check the docs).
- Run linters from the repo root. If the `trivy` or `checkov` command differs in your version, check its `--help`.

**Stretch:** add a custom rule to `tflint` or a policy that forbids firewall rules open to the world on port 22.

## Exercise 5: Pipeline with plan on PR and gated apply

**Task:**

1. Create `pipelines/terraform.yml` (or similar) using your week 2 templates where they fit. Stages:
   - `Plan`: install or verify the pinned tool version, `fmt -check`, `init`, `validate`, lint, `plan -out=tfplan`, `show` the plan in the log, and publish `tfplan` as a pipeline artifact.
   - `Apply`: a deployment job with `environment: terraform-dev`, running only on the main branch, that downloads the artifact and runs `terraform apply tfplan`.
2. In Azure DevOps create the environment `terraform-dev` and add an **Approvals** check with yourself (or a colleague) as approver.
3. Add a build validation branch policy on `main` that runs the `Plan` stage for pull requests.
4. Store the provider token and the backend credentials as secret variables (or a variable group) and map them to environment variables in the steps.
5. Make a small change through a pull request, review the plan, merge, approve and watch the apply.

```yaml
# sketch of the apply stage, adapt to your templates and server version
- stage: Apply
  dependsOn: Plan
  condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
  jobs:
    - deployment: apply
      environment: terraform-dev
      strategy:
        runOnce:
          deploy:
            steps:
              - download: current
                artifact: tfplan
              - script: terraform -chdir=terraform/envs/dev apply "$(Pipeline.Workspace)/tfplan/tfplan"
                env:
                  HCLOUD_TOKEN: $(HCLOUD_TOKEN)
```

**Done when:**

- A pull request shows a plan run; the plan output is readable in the log and the artifact is attached.
- After merge the apply waits for approval, and only runs after it. The applied change matches the reviewed plan.
- A run on a branch other than main never reaches `Apply`.
- The token does not appear in any log (secrets are masked, and you never print them).

**Hints:**

- Run `init` in the `Apply` job too: the plan artifact does not include `.terraform/`. Publish the lock file and run the same `init`, or publish the whole working directory as the artifact (it contains no state when you use a remote backend).
- `terraform -chdir=DIR` avoids `cd` in scripts.
- The self-hosted agent needs the binary and access to the registry, the provider API and the backend. If the registry is blocked, look up provider mirrors in the CLI configuration documentation.
- Environment approvals and checks are configured on the environment, not in YAML.

**Stretch:** add a `terraform-prod` environment with a second approver and a separate state key, so promoting a change is a pipeline run and not a command on a laptop.
