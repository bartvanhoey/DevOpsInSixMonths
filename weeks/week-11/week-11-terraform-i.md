[← Week 10](../week-10/week-10-helm-kustomize-and-troubleshooting.md) | [Overview](../../README.md) | [My notes](week-11-notes.md) | [Exercises](week-11-exercises.md) | [Week 12 →](../week-12/week-12-terraform-ii-modules-state-and-pipelines.md)

# Week 11 - Terraform I

*Phase 3: Infrastructure as code and GitOps (Weeks 11-16)*

- [ ] **Done**

**Goal:** Describe a small, hardened VPS in code, create it with one command, and destroy it with one command, without leaking secrets or state into Git.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-11-exercises.md](week-11-exercises.md); your results and write-ups go in [week-11-notes.md](week-11-notes.md). Session 5 is the weekend session.

**Reading:**

- *[Terraform: Up & Running](https://www.terraformupandrunning.com/)* (Brikman): the chapters on getting started with Terraform and on how to manage Terraform state.
- Terraform documentation (or the [OpenTofu documentation](https://opentofu.org/docs/), which mirrors it): the [Language](https://developer.hashicorp.com/terraform/language) section (resources, variables, outputs, locals, data sources, expressions) and the [CLI](https://developer.hashicorp.com/terraform/cli) pages for `init`, `plan`, `apply`, `destroy`, `fmt` and `validate`.
- Terraform documentation: the [State](https://developer.hashicorp.com/terraform/language/state) section, and the page on [sensitive data in state](https://developer.hashicorp.com/terraform/language/state/sensitive-data).
- The documentation of the [Hetzner Cloud provider](https://registry.terraform.io/providers/hetznercloud/hcloud/latest/docs) in the Terraform Registry (or the registry page of your provider): the provider configuration and the pages for the server, SSH key and firewall resources. Resource arguments change over time, so always use the current docs.
- [Hetzner Cloud documentation](https://docs.hetzner.cloud/) (or your VPS provider's): API tokens, server types and pricing.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Why IaC, the declarative model, install and first mechanics | 1.5 h | 1 |
| 2 | Language: variables, outputs, locals, data sources, graph | 1.5 h | 2 |
| 3 | State, the plan/apply/destroy cycle and `.gitignore` | 1 h | 3 |
| 4 | The Hetzner provider: token, SSH key, firewall, server | 1.5 h | 4 |
| 5 (weekend) | The hardened VPS, outputs and cost discipline | 1.5-2 h | 5 + deliverable |

## Session 1: Why IaC and the first mechanics (Exercise 1)

- **Why infrastructure as code:**
  - Reproducible: the same code gives the same servers.
  - Reviewable: infrastructure changes go through pull requests like application code.
  - Documented: the code is the description of what exists.
  - Recoverable and disposable: you can destroy and rebuild. This is the "cattle, not pets" idea, and the rebuild-from-Git lesson that runs until week 26.
- **Declarative vs imperative:** you describe the desired end state; Terraform compares it to what it knows (state) and to reality (through the provider APIs) and computes the changes. A Bash script that creates a server is imperative: run it twice and you get two servers, or an error.
- **Terraform or OpenTofu?** OpenTofu is a community-governed fork of Terraform; both use HCL, the same provider ecosystem and the same workflow. **This plan uses Terraform** because it is what most teams and job descriptions still name. Everything here works with the `tofu` command: replace `terraform` with `tofu` and it behaves the same for these exercises. Be aware that features and licenses diverge over time; check the current docs of the tool you pick, and use the one your team or employer uses if that is already decided.
- **Building blocks:**
  - **Provider:** a plugin that talks to an API (Hetzner, Azure, local files). Declared in `required_providers` with a source and a version constraint, downloaded by `terraform init`.
  - **Resource:** a thing to manage. `resource "<type>" "<name>" { ... }`.
  - **Data source:** read-only lookup of something that exists (`data "<type>" "<name>"`).
  - **Variable, local, output:** inputs, named intermediate values, and results to print or export.
- **Files:** by convention `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf` (or `providers.tf`). Terraform reads every `.tf` file in the directory; the split is only for people.
- **Try the mechanics without a cloud:** the `local` provider (files), the `random` provider (random names and passwords) and the built-in `terraform_data` resource (it replaces the older `null_resource`; check your version) let you practice init, plan, apply, state and destroy for free.
- **Install:** use the official install method for your platform (HashiCorp's package repository for Ubuntu, or a version manager); you recorded the version in week 1. Pin the version you use in `required_version`.

**Write down:** the Terraform version, and one sentence on declarative vs imperative in your own words.

## Session 2: The language (Exercise 2)

- **Variables:** `variable "name" { type = string, description = "...", default = ..., sensitive = true, validation { ... } }`. Set them with `-var`, a `*.tfvars` file (`terraform.tfvars` and `*.auto.tfvars` load automatically; other names need `-var-file`) or environment variables named `TF_VAR_<name>`.
- **Locals:** `locals { name_prefix = "${var.project}-${var.env}" }`, used as `local.name_prefix`. Good for avoiding repeated expressions.
- **Outputs:** `output "ip" { value = hcloud_server.main.ipv4_address }`. Mark secrets `sensitive = true` (the CLI then hides them, but they are still in state).
- **Expressions and functions:** string interpolation, `for_each` and `count` for multiple resources, conditional `cond ? a : b`, `file()`, `templatefile()`, `merge()`, `lookup()`. Use `terraform console` to try them.
- **Types:** string, number, bool, list, set, map, object. Use `type` constraints, so a typo is an error at validate time and not an API error.
- **Dependency graph:** references create dependencies automatically (a server referencing an SSH key waits for the key). Terraform builds a graph and creates independent resources in parallel. Use `depends_on` only when the dependency is not visible in a reference. `terraform graph` prints the graph in DOT format.
- **`fmt` and `validate`:** `terraform fmt -recursive` formats code (run it in a pre-commit hook or the pipeline, week 12). `terraform validate` checks syntax and types without calling any API.
- **Pitfalls:** `count` vs `for_each` when items are removed from the middle of a list (resources get renumbered; prefer `for_each` with stable keys); mixing tabs and spaces does not matter, but `fmt` will complain; unknown values at plan time that are only known after apply.

**Write down:** one example of an implicit dependency in your code and how you saw it in `terraform graph`.

## Session 3: State and the cycle (Exercise 3)

- **The cycle:** `terraform init` (providers, backend), `terraform plan` (what would change, nothing is changed), `terraform apply` (do it; shows the plan and asks for confirmation), `terraform destroy` (remove everything in this configuration). Save a plan with `terraform plan -out=tfplan` and apply exactly that with `terraform apply tfplan`, which is what pipelines do (week 12).
- **Reading a plan:** `+` create, `-` destroy, `~` update in place, `-/+` replace (destroy and create). A replace of a server means a new IP and lost data; read plans carefully for it. The summary line `Plan: X to add, Y to change, Z to destroy` is the first thing to check.
- **State:** a file (`terraform.tfstate` by default, local) that maps your resource addresses to real object IDs and records their attributes. Terraform needs it to know what it manages. Without it, the next apply would try to create everything again.
- **Why state is sensitive:** it contains all attributes in plain text, including passwords, tokens and private keys that resources generate or are given. Treat it like a secret. **Never commit it.** Remote state with encryption and locking is week 12.
- **Inspecting state:** `terraform state list`, `terraform state show <address>`, `terraform show`. Avoid editing state by hand; the `terraform state` subcommands and `terraform import` exist for repairs.
- **Drift:** if someone changes a resource in the provider's console, the next plan shows the difference (`terraform plan` refreshes by default). Decide: update the code to match, or apply to revert.
- **Lock file:** `.terraform.lock.hcl` records provider versions and checksums. **Commit it.** Do not commit the `.terraform/` directory.
- **`.gitignore` for Terraform:** at least `.terraform/`, `*.tfstate`, `*.tfstate.*`, `crash.log`, `*.tfvars` (if it holds secrets), `*.tfplan`, and optionally `override.tf`. Commit a `terraform.tfvars.example` with placeholders instead.

**Write down:** what the plan said when you changed an argument that forces replacement, and how you recognised it.

## Session 4: The Hetzner provider (Exercise 4)

- **Prepare:** you created the account and an API token in week 1. In the Hetzner Cloud console create a project and a read-write API token for it. Put the token in a password manager and pass it through an environment variable. The provider documentation names the variable the provider reads (commonly `HCLOUD_TOKEN`); verify in the current docs. Alternatively define `variable "hcloud_token" { sensitive = true }` and set `TF_VAR_hcloud_token`. Never write the token into a `.tf` file or a committed `.tfvars`.
- **Provider setup:** a `required_providers` block with source `hetznercloud/hcloud` and a version constraint, then a `provider "hcloud" {}` block. Look up the current version constraint syntax and provider version in the registry documentation.
- **Resources you need** (check the provider docs for exact argument names, which can change):
  - `hcloud_ssh_key`: your **public** key, read with `file("~/.ssh/id_ed25519.pub")`. Never upload a private key.
  - `hcloud_firewall`: inbound rules (SSH from your own IP address range only, later 80 and 443 for ingress), with ICMP optional. Attach it to the server.
  - `hcloud_server`: name, image (for example a current Ubuntu LTS image name), server type (pick a small, cheap, current type from the console or docs; names and pricing change), location, the SSH key, the firewall, and `user_data` for first-boot hardening.
- **Your IP in the firewall:** keep it a variable (`admin_cidr`, for example `203.0.113.7/32` as a placeholder in docs) and do not hard-code it. A home IP changes; allow yourself to update it and apply again. Careful: a wrong value locks you out until you fix the firewall (which you can do in the console).
- **Hardening in `user_data`:** a small cloud-init file that creates a non-root user with your key, disables root login and password authentication for SSH, and enables `ufw` and automatic security updates. cloud-init gets its own week (13); for now copy the idea of your LinuxInSixMonths hardening checklist and keep the file small and readable. Use `templatefile()` if you want to insert variables.
- **Local-VM alternative if you have no VPS:** run a VM with Multipass or libvirt. Providers for libvirt exist in the registry, but they are community-maintained and vary in quality; the simplest alternative is to read the Hetzner code along with the docs and practise the mechanics with the `local`, `random` and `terraform_data` resources (Exercises 1 to 3), and harden a Multipass VM with the same cloud-init file (`multipass launch --cloud-init <file>`). You lose the real API experience, but you keep the habits: variables, plan, apply, destroy, state.
- **Cost awareness:** Hetzner bills by the hour with a monthly cap, but a forgotten server still costs money, and an unused primary IP can too. Rule: **destroy after every exercise** (`terraform destroy`), then confirm in the provider console that nothing is left. Set a budget or calendar reminder.

**Write down:** which server type, image and location you chose, and the monthly price of the server and any attached extras.

## Session 5 (weekend): The hardened VPS and outputs (Exercise 5)

- **Compose it:** one directory `terraform/hetzner-vps/` with `versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`, a `cloud-init.yaml` (or template), a `.gitignore` and a `README.md` with the exact commands.
- **Outputs:** `ipv4` of the server (and `ipv6` if you use it), plus a ready-made `ssh` command string built from the user and the IP. Outputs make the result usable by scripts: `terraform output -raw ipv4`.
- **Verify it from outside:** SSH works with your key and the non-root user, root login and password login are refused, a port that the firewall does not allow does not answer (check with a scan from WSL2 using `nmap` or `nc` against your own server only).
- **Idempotence check:** run `terraform plan` again after apply. Expect `No changes`. If it shows changes, find out why (often a computed attribute or `user_data` that changes between runs).
- **Destroy and recreate:** run `terraform destroy`, confirm in the console it is gone, then `terraform apply` again. Note how long the full cycle takes; this is your first "rebuild from Git" timing. The VPS will be used again for a second k3s node, public ingress and the remote-state and module work in week 12; you will recreate it each time.
- **Review your own code** as if it were a pull request: no secrets, versions pinned, variables described, `fmt` and `validate` clean.

## Deliverable

In `devops-platform-lab`: `terraform/hetzner-vps/` with code that creates a hardened VPS (SSH key, firewall, cloud-init hardening) and destroys it again, with outputs for the IP, a `.gitignore` that keeps state and secrets out of Git, a committed `.terraform.lock.hcl`, and a README with the commands, the cost note and the destroy-after-use rule.

## What you should be able to explain at the end of the week

- Why infrastructure as code beats console clicks and scripts, and what declarative means.
- What provider, resource, data source, variable, local and output are, and how the dependency graph is built.
- What the `plan`, `apply` and `destroy` steps do, and how to read a plan, including a replacement.
- What state is, why it is sensitive, and what you must and must not commit.
- How the token reaches the provider without being written into code.
- Whether you picked Terraform or OpenTofu, and why the commands are the same.

---

[← Week 10](../week-10/week-10-helm-kustomize-and-troubleshooting.md) | [Overview](../../README.md) | [My notes](week-11-notes.md) | [Exercises](week-11-exercises.md) | [Week 12 →](../week-12/week-12-terraform-ii-modules-state-and-pipelines.md)
