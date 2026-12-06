[← Week 11](../week-11/week-11-terraform-i.md) | [Overview](../../README.md) | [My notes](week-12-notes.md) | [Exercises](week-12-exercises.md) | [Week 13 →](../week-13/week-13-cloud-init-packer-and-golden-images.md)

# Week 12 - Terraform II: modules, state and pipelines

*Phase 3: Infrastructure as code and GitOps (Weeks 11-16)*

- [ ] **Done**

**Goal:** Structure Terraform into a reusable module, keep its state safe in a remote backend, and run plan and apply from an Azure DevOps pipeline with a review and an approval gate.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-12-exercises.md](week-12-exercises.md); your results and write-ups go in [week-12-notes.md](week-12-notes.md).

**Reading:**

- *[Terraform: Up & Running](https://www.terraformupandrunning.com/)* (Brikman): the chapters on modules, on managing state, and on working with teams and pipelines.
- The OpenTofu or Terraform documentation: the sections on [modules](https://developer.hashicorp.com/terraform/language/modules), [backends](https://developer.hashicorp.com/terraform/language/backend) and [state](https://developer.hashicorp.com/terraform/language/state), [`moved`](https://developer.hashicorp.com/terraform/language/moved) and [`import`](https://developer.hashicorp.com/terraform/language/import) blocks, and the [`terraform test`](https://developer.hashicorp.com/terraform/cli/commands/test) command.
- The documentation of the backend you pick (an S3-compatible bucket or Azure Storage), starting from the [backend documentation](https://developer.hashicorp.com/terraform/language/backend): read how locking works for that backend.
- The Azure DevOps documentation on [environments](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/environments), [approvals and checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals), and [pipeline artifacts](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pipeline-artifacts).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Module structure, inputs and outputs, versions | 1.5 h | 1 |
| 2 | Remote state, locking, environment layout | 1.5 h | 2 |
| 3 | Refactoring (`moved`, `import`), drift, break it on purpose | 1.5 h | 3 |
| 4 | Validation, tests and linting | 1 h | 4 |
| 5 (weekend) | Pipeline: plan on PR, gated apply | 2 h | 5 + deliverable |

## Session 1: Modules (Exercise 1)

- A **module** is a directory of `.tf` files that you call with a `module` block. Your root configuration is also a module (the "root module").
- A sensible layout for the lab repo:

```text
terraform/
├── modules/
│   └── vps/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       └── versions.tf
└── envs/
    ├── dev/
    │   ├── main.tf
    │   ├── backend.tf
    │   └── terraform.tfvars
    └── prod/
```

- **Inputs** are `variable` blocks with a `type`, a `description` and (where sensible) a `default` and `validation`. **Outputs** are `output` blocks: the module's public interface (for example the server IP). Mark outputs that contain secrets as `sensitive = true`.
- **Keep modules small and opinionated.** A module that exposes every provider argument as a variable is just a worse copy of the provider. Expose what differs between environments (name, size, location, SSH keys) and fix the rest.
- **Versions:** put `required_version` and `required_providers` (with a version constraint such as `~> 1.x`, using the current provider release) in `versions.tf`. Commit `.terraform.lock.hcl` so every run uses the same provider builds. Use `terraform init -upgrade` deliberately, in its own pull request. Pin the CLI version in the pipeline too (week 1 asked you to record versions).
- **Pitfall:** do not put `provider` blocks with credentials inside a module. Providers are configured in the root; the token comes from an environment variable such as `HCLOUD_TOKEN`, never from a file in Git.
- Modules can come from a local path or from a Git repository pinned to a tag. A local path is fine for the lab.

**Write down:** the inputs and outputs of your VPS module and why each exists.

## Session 2: Remote state and environments (Exercise 2)

- **State** maps your configuration to real resources and may contain secrets in plain text. Treat the state file like a credential: private bucket, encryption, least-privilege access, never in Git.
- **Remote backend:** state lives in shared storage so a pipeline and you see the same truth. For a small setup use an S3-compatible bucket (many VPS providers offer one) with the `s3` backend, or an Azure Storage blob container with the `azurerm` backend. Backend arguments differ between Terraform and OpenTofu versions and between providers' S3 flavours, so check the backend documentation for the exact settings. Do not copy a blog snippet blindly.
- **Locking:** a lock stops two runs from writing state at the same time. The `azurerm` backend locks with a blob lease. The `s3` backend needs a locking mechanism: recent releases can use a lock file in the bucket, older setups used a DynamoDB table. Check the current docs for what your tool version and storage support. A pipeline that runs `apply` twice in parallel without locking can corrupt state.
- **Backend credentials** come from environment variables or the pipeline, not from `backend.tf`. Keep non-secret settings (bucket, key) in `backend.tf` or in `-backend-config` files.
- **Migrate local state to remote:** add the `backend` block and run `terraform init -migrate-state`. Verify with `terraform state list` before you delete the local file.
- **Workspaces vs directories:** workspaces give several states from one configuration, but they are easy to mix up (you may be in the wrong workspace without noticing). Recommendation: one directory per environment (`envs/dev`, `envs/prod`) calling the same module, each with its own backend key. It costs a little duplication and gives clear diffs, separate permissions and separate pipelines.
- **Useful state commands:** `terraform state list`, `terraform state show ADDRESS`, `terraform state mv`, `terraform state rm`. Prefer `moved` blocks over `state mv` because they are reviewed in Git.

**Write down:** where your state lives, how it is locked and who can read it.

## Session 3: Refactoring, drift and breaking it (Exercise 3)

- **`moved` block:** tells Terraform that a resource changed address (for example into a module) so it is renamed in state and not destroyed and recreated.

```hcl
moved {
  from = hcloud_server.web
  to   = module.vps.hcloud_server.web
}
```

- **`import` block** (Terraform 1.5 and later; OpenTofu has an equivalent, check its docs): brings an existing resource under management, with `to` (the address) and `id` (the provider's import id, found in the provider docs for that resource). `terraform plan -generate-config-out=FILE` can draft the resource block for you; treat the result as a starting point and clean it up.
- **Drift** is when reality differs from state or code (someone changed or deleted something by hand). `terraform plan` shows it. In automation use `terraform plan -detailed-exitcode`: exit code 0 means no changes, 1 means error, 2 means changes present. A scheduled pipeline that runs this and alerts on exit code 2 is a simple drift detector.
- **`terraform apply -refresh-only`** updates state to match reality without changing infrastructure. Use it when the manual change was intended and you will adjust the code to match.
- **Break it on purpose:**
  - Delete the server in the provider console and run `plan`. Read what Terraform wants to do and why.
  - Delete your local state file (before you have a remote backend, or on a copy) and run `plan`: Terraform wants to create everything again. Recover with `import` blocks or `terraform import`.
- **Pitfall:** `terraform destroy` and "replace" actions on stateful resources (volumes, databases) are the dangerous lines in a plan. Learn to read `-/+` (destroy and create) and `forces replacement`.
- `lifecycle { prevent_destroy = true }` guards critical resources; `ignore_changes` is for attributes that something else manages. Use both sparingly and comment why.

**Write down:** the plan output after you deleted the server by hand, and how you got back to a clean plan.

## Session 4: Validation, tests and linting (Exercise 4)

- **Input validation:** `validation` blocks in variables reject bad input early with a clear message. `precondition` and `postcondition` blocks in `lifecycle` check assumptions about resources.
- **`terraform fmt -check` and `terraform validate`** are the cheapest pipeline checks. Run both on every pull request.
- **`terraform test`** (Terraform 1.6 and later; OpenTofu has its own equivalent) runs `.tftest.hcl` files. A test file has `run` blocks that use `command = plan` (no real resources, fast, free) or `command = apply` (creates and destroys real resources). Start with plan-based tests of your validation rules and outputs.
- **Linting:** `tflint` (with the plugin for your provider) finds provider-specific mistakes such as invalid server types. **Policy and security scanning:** `checkov` or `trivy config` scan Terraform for risky settings (open firewall rules, unencrypted storage). At overview level: run one of them once, read the findings, and fix or suppress each with a written reason.
- **Pitfall:** a scanner that fails the pipeline on 40 old findings gets switched off. Start by failing only on new or high-severity findings, or fix the baseline first.

**Write down:** one validation rule you added and one scanner finding you fixed or accepted, with the reason.

## Session 5 (weekend): Pipeline with plan on PR and gated apply (Exercise 5)

- **Shape of the pipeline:**
  - A **validate/plan stage** runs on every pull request: `fmt -check`, `init`, `validate`, lint, `plan -out=tfplan`, then publishes the plan as a pipeline artifact and the human-readable `terraform show` output in the logs.
  - An **apply stage** runs only on the main branch, as a deployment job that targets an Azure DevOps **environment** with an **approval** check. It downloads the exact plan artifact and runs `terraform apply tfplan`. What a human approved is what gets applied.
- **Azure Repos note:** for Azure Repos Git, the `pr:` trigger in YAML is not used. Pull request validation is a **build validation branch policy** on the target branch. Check the documentation for your server version.
- **Plan files** can contain secrets in plain text. Restrict who can read pipeline artifacts and set a short retention.
- **Stale plans:** if main changes between plan and apply, Terraform refuses a plan made from an older state. That is a feature: re-run the plan.
- **Secrets for providers:** store the provider token and the backend credentials as secret variables or in a variable group (or a linked secret store), and map them explicitly to environment variables in the step (`HCLOUD_TOKEN`, backend credentials). Secret variables are not exposed to scripts automatically; you must map them. Never `echo` them.
- **Agent prerequisites:** the self-hosted agent needs the pinned Terraform or OpenTofu binary and network access to the provider registry (or a configured provider mirror), the provider API and the state backend. An on-prem agent behind a proxy often needs a mirror; check the CLI configuration documentation.
- **Branch protection:** the approval gate is only meaningful if people cannot push straight to main. Use branch policies.

**Write down:** who can approve an apply, who can edit the pipeline, and who can read the state.

## Deliverable

In `devops-platform-lab`: a Terraform module for the VPS (`terraform/modules/vps`), an environment directory using it with remote state and a committed lock file, and an Azure DevOps pipeline with plan on pull request and an apply gated by an environment approval. Include a short `terraform/README.md` describing the layout and how to run it.

## What you should be able to explain at the end of the week

- What belongs in a module and what belongs in the root configuration.
- Where state lives, how it is locked and why it must be protected.
- Why directory-per-environment is usually safer than workspaces.
- How a `moved` block, an `import` block and a drift plan differ, and when you use each.
- How the pipeline makes sure that what was approved is what gets applied.

---

[← Week 11](../week-11/week-11-terraform-i.md) | [Overview](../../README.md) | [My notes](week-12-notes.md) | [Exercises](week-12-exercises.md) | [Week 13 →](../week-13/week-13-cloud-init-packer-and-golden-images.md)
