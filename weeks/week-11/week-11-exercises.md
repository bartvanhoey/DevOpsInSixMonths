[← Week 11 - Terraform I](week-11-terraform-i.md) | [My notes](week-11-notes.md)

# Week 11 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-11-terraform-i.md). Exercises 1 to 3 cost nothing and need no cloud account. Exercises 4 and 5 create a real VPS: **destroy it at the end of each session.** If you have no VPS, do them against the local-VM alternative described in the hints, or read along and keep the code unapplied.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Install Terraform and practise the cycle locally | 1 |
| 2 | Variables, locals, outputs, data sources and the graph | 2 |
| 3 | State, drift and the Git hygiene | 3 |
| 4 | Hetzner provider: token, SSH key, firewall, server | 4 |
| 5 | The hardened VPS, outputs and a destroy/recreate cycle | 5 |

## Exercise 1: Install Terraform and practise the cycle locally

**Task:**

1. Install Terraform (or OpenTofu) in WSL2 using the official instructions and note the version. State in your notes which one you use.
2. Create `terraform/playground/` with a `versions.tf` that pins `required_version` and the `local` and `random` providers.
3. Write a configuration that creates a `random_pet` and a `local_file` whose content contains the pet name, plus a `terraform_data` resource that runs a `local-exec` provisioner echoing a message.
4. Run `init`, `fmt`, `validate`, `plan`, `apply`, then change the content and `plan` again, then `destroy`.

```bash
terraform version
mkdir -p terraform/playground && cd terraform/playground
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
cat hello.txt
terraform destroy
```

```hcl
terraform {
  required_version = ">= 1.5"
  required_providers {
    local  = { source = "hashicorp/local" }
    random = { source = "hashicorp/random" }
  }
}

resource "random_pet" "name" {
  length = 2
}

resource "local_file" "hello" {
  filename = "${path.module}/hello.txt"
  content  = "hello from ${random_pet.name.id}\n"
}
```

**Done when:**

- `apply` creates `hello.txt` and `plan` immediately afterwards says `No changes`.
- After you edit the content, `plan` shows one change (`~` update or `-/+` replace) and you can say which, and why.
- `destroy` removes the file and the state is empty (`terraform state list` prints nothing).
- Your notes record the version, and whether you picked Terraform or OpenTofu and why.

**Hints:**

- Pin provider versions with a constraint such as `~> 3.0`; look up the current major version in the provider documentation or `terraform init` output and the lock file.
- The `local-exec` provisioner is a last resort in real code, but fine for seeing when resources are created. Check the current docs for the exact `terraform_data` arguments.
- If you use OpenTofu, replace `terraform` with `tofu` everywhere; the files and workflow stay the same.

**Stretch:** run `terraform graph | dot -Tsvg > graph.svg` (needs `graphviz`) and find the edge from `local_file` to `random_pet`.

## Exercise 2: Variables, locals, outputs, data sources and the graph

**Task:**

1. In the playground, add `variables.tf` with a string variable `project` (with a `validation` block that requires lowercase letters and dashes), a list variable `files` (for example `["a", "b", "c"]`), and a sensitive variable `secret_note`.
2. Use `locals` for a `name_prefix`, use `for_each` over `toset(var.files)` to create one `local_file` per entry, and read one of them back with a `local_file` data source (or `file()`).
3. Add `outputs.tf`: a map of created file names, and a sensitive output. Observe how Terraform prints each.
4. Set values three ways: a default, a `terraform.tfvars` file, and a `TF_VAR_` environment variable. Prove which wins.
5. Use `terraform console` to try `templatefile`, `merge` and a conditional.

```bash
terraform plan -var 'project=Bad_Name'        # expect a validation error
TF_VAR_project=lab terraform plan
terraform output
terraform output -json | jq
terraform console
> upper("abc")
> merge({a=1}, {b=2})
> var.project == "lab" ? "yes" : "no"
terraform graph
```

**Done when:**

- A bad `project` value fails `validate` or `plan` with your own error message.
- The sensitive output prints as `<sensitive>` with `terraform output` but you can retrieve it deliberately with `terraform output -raw <name>`.
- Your notes list the precedence you observed (default, tfvars, environment variable, `-var`).
- Removing `"b"` from the list destroys exactly one file, and the other two are untouched. Explain why `for_each` is safer than `count` here.

**Hints:**

- Variable precedence is documented in the Terraform Language page on input variables: `-var` and `-var-file` beat `terraform.tfvars`, which beats environment variables, which beat defaults. Check it yourself.
- The sensitive flag only hides values in CLI output; open `terraform.tfstate` and find the value in plain text.
- Run `terraform fmt` before every `plan`.

**Stretch:** add a `precondition` or a `check` block (see the current docs for the syntax) that fails when the list of files is empty.

## Exercise 3: State, drift and the Git hygiene

**Task:**

1. Look at `terraform.tfstate` in an editor and find the content of a resource and the sensitive value. Write down in one sentence why this file must never be committed.
2. Make the playground a Git repo directory (the lab repo is fine), write a `.gitignore` for Terraform, and prove with `git status` that state, `.terraform/` and `*.tfvars` are ignored while `.terraform.lock.hcl` is tracked. Add a `terraform.tfvars.example`.
3. Create drift: change a generated file by hand. Run `plan` and read how Terraform reports it. Decide whether to apply (revert) or to change the code.
4. Use `terraform state list`, `terraform state show`, and `terraform state rm` on one resource, then `terraform import` or a re-apply to bring it back, and describe what each did.
5. Save a plan with `-out`, change the code, and try to apply the saved plan; note what happens.

```bash
terraform state list
terraform state show local_file.hello
echo "tampered" > hello.txt
terraform plan
terraform state rm local_file.hello
terraform plan                          # what does it want to do now?
terraform plan -out=tfplan && terraform show tfplan
git check-ignore -v terraform.tfstate .terraform terraform.tfvars
git status --short
```

```text
# .gitignore (a starting point)
.terraform/
*.tfstate
*.tfstate.*
crash.log
*.tfplan
tfplan
*.tfvars
!terraform.tfvars.example
override.tf
override.tf.json
```

**Done when:**

- `git check-ignore` confirms that state and tfvars are ignored, and `.terraform.lock.hcl` shows up as trackable.
- Your notes describe the drift output and your decision.
- You can explain what `state rm` does (the resource stays in reality, but Terraform forgets it) and what the next plan therefore wants to do.
- `git log` shows a commit with `.gitignore` and no state files; if a state file was ever committed, you know it must be treated as leaked (rotate any secrets inside it).

**Hints:**

- Some teams commit `.tfvars` files that contain no secrets; the rule here is stricter on purpose: only the example file is committed.
- `terraform import` uses a resource-specific ID syntax; the provider documentation lists it at the bottom of each resource page. For `local_file` re-applying is simpler.
- Saved plans can contain sensitive values too, so `*.tfplan` is ignored.

**Stretch:** install a pre-commit check (a small script in `.githooks/` or `pre-commit`) that fails when a file matching `*.tfstate` or `*.tfvars` is staged.

## Exercise 4: Hetzner provider: token, SSH key, firewall, server

**Task:**

1. In the Hetzner Cloud console (or your provider's), create a project and an API token with read and write rights. Store it in a password manager.
2. Create `terraform/hetzner-vps/` with `versions.tf` (provider `hetznercloud/hcloud`, pinned) and a provider block with no token in code. Export the token in your shell from the password manager, using the variable name that the provider documentation lists (commonly `HCLOUD_TOKEN`; verify), or via `TF_VAR_hcloud_token`.
3. Declare `hcloud_ssh_key` (your public key via `file()`) and run `init` and `plan`. Read the plan and check that no secret appears.
4. Add `hcloud_firewall` with an inbound rule for SSH from `var.admin_cidr` only.
5. Add `hcloud_server` using the key and the firewall. Pick a small current server type, a current Ubuntu LTS image and a location from the console or docs. Apply, then connect with SSH.
6. **Destroy it** when done.

```bash
read -rs HCLOUD_TOKEN && export HCLOUD_TOKEN     # paste the token; it stays out of history and files
# find your public IP with any method you trust (router status page, your ISP portal)
terraform init
terraform plan -var 'admin_cidr=<your-ip>/32'
terraform apply -var 'admin_cidr=<your-ip>/32'
ssh root@$(terraform output -raw ipv4)    # first, as the provider's default; hardening comes in Exercise 5
terraform destroy -var 'admin_cidr=<your-ip>/32'
```

```hcl
# sketch only: check the provider documentation for current argument names
resource "hcloud_ssh_key" "main" {
  name       = "${local.name_prefix}-key"
  public_key = file(pathexpand(var.ssh_public_key_path))
}

resource "hcloud_firewall" "ssh" {
  name = "${local.name_prefix}-fw"
  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "22"
    source_ips = [var.admin_cidr]
  }
}
```

**Done when:**

- `terraform plan` shows the three resources to be created, and `apply` finishes and prints the server IP.
- You can SSH to the server with your key, and a connection attempt from another IP (or with the firewall rule removed in a test) is blocked.
- After `destroy`, the Hetzner console shows no servers, keys or firewalls from this exercise.
- `git status` in the lab repo shows no token, state or tfvars.

**Hints:**

- The token variable name, resource names, argument names, image names and server type names are in the provider docs for the version you pinned. Do not copy a blog post; names and types change.
- Look up your public IP in your router or with any tool you trust. If you use an IPv6 network, include that rule in the firewall.
- If SSH hangs, the firewall most likely does not contain your current IP; update `admin_cidr` and apply again.
- If the provider rejects your SSH key, it may already exist in the project (keys must be unique); delete the old one in the console or use a different name.
- **Local-VM alternative:** without a VPS, do steps 1 to 5 as a reading exercise against the docs and keep the code unapplied; then run Multipass instead: `multipass launch --name tf-lab --cloud-init <file>` for the hardening in Exercise 5, `multipass delete --purge tf-lab` for the destroy. You lose the API workflow but keep the code review habit.

**Stretch:** add `hcloud_server` labels (for example `project=devops-platform-lab`) through a `local.common_labels` map, so that you can find leftovers in the console by label.

## Exercise 5: The hardened VPS, outputs and a destroy/recreate cycle

**Task:**

1. Add a `cloud-init.yaml` (or `templatefile`) used as the server's `user_data` that: creates a non-root sudo user with your public key, disables root login and SSH password authentication, enables `ufw` (allow 22, deny the rest for now) and turns on unattended security updates.
2. Add outputs: `ipv4`, `admin_user`, and `ssh_command` (a string like `ssh <user>@<ip>`).
3. Write the README for the directory: prerequisites, token handling, `init`/`plan`/`apply`/`destroy` commands, the cost note and the rule to destroy after use.
4. Apply and verify from WSL2: login as the new user works, root login and password login are refused, a non-allowed port is closed, and `cloud-init status` on the server says `done`.
5. Run `terraform plan` again and confirm `No changes`.
6. Destroy, confirm in the console, apply again, and time the whole cycle. Destroy again at the end.

```bash
terraform fmt -recursive && terraform validate
terraform apply -var 'admin_cidr=<your-ip>/32'
terraform output
ssh "$(terraform output -raw admin_user)@$(terraform output -raw ipv4)" 'cloud-init status --wait; sudo ufw status; sudo sshd -T | grep -iE "permitrootlogin|passwordauthentication"'
ssh -o PubkeyAuthentication=no "$(terraform output -raw admin_user)@$(terraform output -raw ipv4)"   # expect a refusal
ssh root@"$(terraform output -raw ipv4)"                                                            # expect a refusal
terraform plan -var 'admin_cidr=<your-ip>/32'
time terraform destroy -auto-approve -var 'admin_cidr=<your-ip>/32'
```

```yaml
#cloud-config
users:
  - name: ${admin_user}
    groups: [sudo]
    shell: /bin/bash
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    ssh_authorized_keys:
      - ${ssh_public_key}
ssh_pwauth: false
disable_root: true
package_update: true
packages: [ufw, unattended-upgrades]
runcmd:
  - ufw default deny incoming
  - ufw allow 22/tcp
  - ufw --force enable
  - sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
  - systemctl restart ssh
```

**Done when:**

- A fresh `apply` from an empty state gives a server you can reach as the new user, with the hardening verified by the commands above.
- Both the root login and the password login attempts are refused.
- A second `plan` reports no changes, and `destroy` leaves nothing behind in the console.
- The repo has `.gitignore`, the lock file, the README and no secrets; you ticked the **Done** box in the week file.

**Hints:**

- A cloud-init `${...}` placeholder works when you render the file with `templatefile()`; escape literal `${` in shell lines as `$${`. Keep the first version static and add the template once the basics work.
- The SSH service is called `ssh` on Ubuntu (and `sshd` on other distributions). Check yours.
- Ubuntu cloud images may already disable password login by default; verify with `sshd -T` instead of assuming.
- Whether `ufw` fits next to the provider's firewall is a design question: the cloud firewall is outside the VM and cannot be disabled from inside it, `ufw` is a second layer. Note your view.
- If a plan shows a replacement because `user_data` changed, remember that changing `user_data` normally replaces the server; that is the immutable infrastructure idea, and the reason cloud-init and golden images come in week 13.

**Stretch:** add a second server of a different name using `for_each` over a map of names, apply, and use `terraform output -json` with `jq` to produce an Ansible inventory file; destroy both afterwards.
