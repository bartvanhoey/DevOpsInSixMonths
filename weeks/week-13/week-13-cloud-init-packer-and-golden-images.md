[← Week 12](../week-12/week-12-terraform-ii-modules-state-and-pipelines.md) | [Overview](../../README.md) | [My notes](week-13-notes.md) | [Exercises](week-13-exercises.md) | [Week 14 →](../week-14/week-14-gitops-with-argo-cd.md)

# Week 13 - cloud-init, Packer and golden images

*Phase 3: Infrastructure as code and GitOps (Weeks 11-16)*

- [ ] **Done**

**Goal:** Make every server reproducible from its first boot: configure it with cloud-init, understand when to bake an image instead, and rebuild a machine from Git with one documented command sequence.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-13-exercises.md](week-13-exercises.md); your results and write-ups go in [week-13-notes.md](week-13-notes.md).

**Reading:**

- The [cloud-init documentation](https://cloudinit.readthedocs.io/en/latest/): the sections on user-data formats, modules, boot stages, and the `cloud-init` command line (`status`, `schema`, `clean`).
- The Ubuntu documentation for Raspberry Pi (start from the [Ubuntu Raspberry Pi page](https://ubuntu.com/download/raspberry-pi)): how the `system-boot` partition and cloud-init are used on first boot.
- The [Packer documentation](https://developer.hashicorp.com/packer/docs): core concepts (builders or sources, provisioners, post-processors) and the plugin for your provider.
- The Ansible documentation: [`ansible-pull`](https://docs.ansible.com/ansible/latest/cli/ansible-pull.html), [dynamic inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_dynamic_inventory.html) and inventory plugins.
- *[Terraform: Up & Running](https://www.terraformupandrunning.com/)* (Brikman): the parts on server provisioning and immutable infrastructure.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | cloud-init: stages, modules, debugging | 1.5 h | 1 |
| 2 | cloud-init from Terraform on the VPS | 1.5 h | 2 |
| 3 | The Pi: user-data on system-boot plus Ansible | 1.5 h | 3 |
| 4 | Packer and golden images, mutable vs immutable | 1 h | 4 |
| 5 (weekend) | Rebuild from scratch and write the runbook | 2 h | 5 + deliverable |

## Session 1: cloud-init (Exercise 1)

- **cloud-init** runs on the first boot of a cloud image (and on Ubuntu Pi images). It reads **user-data** (what you provide) and **metadata** (what the platform provides) and configures the machine once per instance.
- **User-data formats:** the most useful is `#cloud-config` (YAML; the first line must be exactly that). A shell script starting with `#!` also works, but modules are more declarative and idempotent.
- **Common modules:** `users`, `ssh_authorized_keys`, `package_update`, `package_upgrade`, `packages`, `write_files`, `runcmd`, `bootcmd`, `timezone`, `ssh_pwauth`, `power_state`.
- **Stages:** the boot goes through a generator, then `init-local`, `init` (network), `modules:config` and `modules:final`. Modules run in the stage they are listed under in the image's cloud-init configuration; `runcmd` runs late in the final stage.
- **Once per instance:** most modules run on the first boot of an instance only. `runcmd` is once per instance, `bootcmd` is every boot. Editing user-data on an already booted machine does nothing unless cloud-init sees a new instance or you clean its state.
- **Debugging commands:**

```bash
cloud-init status --long          # state, errors and per-stage info
cloud-init status --wait          # block until finished (useful in scripts)
cloud-init schema --config-file user-data.yaml   # validate your file
sudo cloud-init schema --system   # validate what the machine actually got
cloud-init query userdata         # show the user-data used
sudo less /var/log/cloud-init.log
sudo less /var/log/cloud-init-output.log   # output of runcmd scripts
```

- **Test loop:** validate with `cloud-init schema`, then boot a throwaway VM (Multipass accepts `--cloud-init FILE`) and read `cloud-init status --long`. `sudo cloud-init clean --logs` (add `--reboot` if you want it to rerun) resets a test machine.
- **Pitfalls:**
  - A YAML typo can make the whole file silently ignored; check the schema first.
  - File permissions in `write_files` need quoting (`'0644'`) and an owner.
  - cloud-init is for the first-boot baseline. Do not put the whole platform in `runcmd`; hand over to Ansible.
  - Secrets in user-data are readable by anyone who can read instance metadata or `/var/lib/cloud`. Keep tokens out of it, or make them short-lived.

**Write down:** what each stage does and where you look first when a `runcmd` line did not run.

## Session 2: cloud-init from Terraform (Exercise 2)

- On the VPS, pass user-data through the server resource's `user_data` argument. Use `file()` for a static file or `templatefile()` to fill in values (hostname, SSH key). The provider passes it to the platform's metadata service.
- A good baseline for a cloud-init file: create your admin user with your SSH key, disable password login and root login, install `ufw`, unattended upgrades and Python (for Ansible), enable the firewall for SSH only, and set the hostname.
- **Changing `user_data` on an existing server** usually forces Terraform to replace the server, because cloud-init only applies it at first boot. Read the plan; the provider docs say which arguments force replacement. That is the idempotence lesson: first boot configuration is for a new server, ongoing changes go through Ansible or a replacement.
- **Idempotence:** running the same configuration twice must give the same end state. Modules such as `packages` and `users` are idempotent. A `runcmd` with `echo >> file` is not; use `write_files` or guard commands.
- **Mutable vs immutable:**
  - Mutable servers are changed in place (Ansible over SSH). Fast, but they drift over time into snowflakes.
  - Immutable servers are replaced, never patched: build a new image, replace the server. Slower to change, much easier to reason about and to roll back.
  - Most real setups mix: a baked base image plus cloud-init for per-instance settings plus a config tool for the rest.

**Write down:** which parts of your VPS setup are in cloud-init, which would go into Ansible, and why.

## Session 3: The Pi, cloud-init and Ansible (Exercise 3)

- The Pi cannot be created by Terraform. The same lesson is available anyway: **rebuild it from Git**.
- Ubuntu Server for Raspberry Pi has a FAT partition labelled `system-boot` (mounted at `/boot/firmware` on the running system). It contains `user-data` and `network-config` that cloud-init reads on first boot. Raspberry Pi Imager's settings write these files for you (week 1). You can also edit them yourself on the card before the first boot.
- **Workflow:** keep `user-data` and `network-config` for the Pi in the lab repo (for example `ansible/pi/cloud-init/`). Without secrets: your SSH public key is fine; passwords and tokens are not.
- **Division of work:** cloud-init does the minimum to be reachable (user, SSH key, hostname, network, SSH hardening, Python). Ansible does everything else: packages, ufw, unattended upgrades, kernel parameters k3s needs (check the k3s documentation for the Raspberry Pi requirements such as cgroup settings in the boot command line), the k3s install and its configuration.
- **arm64 caveat:** all binaries and images must be arm64. Ansible roles that download a binary must pick the architecture (`ansible_architecture` is `aarch64`).
- **Ansible pull vs push:**
  - Push (the default): a control node runs `ansible-playbook` against hosts over SSH. Simple, central, needs inbound SSH.
  - Pull: the machine runs `ansible-pull` from a Git repository (for example from a cron job or systemd timer, or first boot via cloud-init). Good for machines behind NAT or many machines, but harder to see results centrally.
  - For the lab: push from WSL2 is fine; try pull once to understand it.
- **Inventory for generated servers:** Terraform can write an inventory with `templatefile()` and a `local_file` resource, or you use an inventory plugin that reads Terraform state (the `cloud.terraform` collection provides one; check its documentation). `ansible-inventory --graph` shows what Ansible sees.

**Write down:** the exact split between cloud-init and Ansible for the Pi, and the file that holds each part.

## Session 4: Packer and golden images (Exercise 4)

- **Packer** builds machine images from code. Concepts:
  - **Source (builder):** starts a temporary machine from a base image and captures it. For Hetzner Cloud the plugin creates a snapshot that you can use as the server image later.
  - **Provisioners:** run inside that temporary machine (shell scripts, Ansible).
  - **Post-processors:** act on the result (for example write a manifest file).
- **Commands:** `packer init`, `packer fmt`, `packer validate`, `packer build`. Credentials come from environment variables, as with Terraform.
- **Why bake images:** faster boot (no installing at first boot), the same bits everywhere, and updates by rebuild. Pair it with cloud-init for what must differ per instance (hostname, keys).
- **An image pipeline** is simply: change in Git, then pipeline runs `packer validate` and `build`, tags the image with a version or date, then Terraform is pointed at the new image in a pull request. Old snapshots cost money; delete them with a retention rule.
- **arm64:** an image is per architecture. Check the provider's documentation for Arm server types and whether the Packer plugin supports them. For a Raspberry Pi SD card image, community Packer builders exist, but that is its own project: at overview level, note that building a custom Pi image is possible and that cloud-init plus Ansible on the official image is the practical route.
- **If you have no account or builder for it:** this session is overview level. Read the plugin docs, write the template, run `packer validate`, and describe what `build` would do.
- **Molecule** (overview): a framework to test Ansible roles in disposable containers or VMs: `molecule test` creates an instance, converges the role, runs it again to check idempotence, and verifies. Look at one example; you do not need to adopt it this week.

**Write down:** which of your servers should be baked images and which can stay cloud-init plus Ansible, and why.

## Session 5 (weekend): Rebuild from scratch (Exercise 5)

- Pick the Pi (reflash the SD card) or a fresh VPS (Terraform destroy and apply). Write the runbook **before** you start and fix it as reality disagrees.
- The aim is a short, ordered command sequence from empty machine to running k3s that anyone with access can follow: prepare cloud-init file, flash or create, wait for `cloud-init status --wait`, run the Ansible playbook, fetch the kubeconfig, verify with `kubectl get nodes`.
- Time the whole thing. This number returns in week 26.
- **Back up what you cannot rebuild:** the k3s data and any secrets. Anything not in Git or a backup is lost on a rebuild; list it.

## Deliverable

A runbook `runbooks/rebuild-from-scratch.md` in `devops-platform-lab` that rebuilds the Pi (or a fresh VPS) with cloud-init and Ansible, k3s included, as one command sequence, plus the cloud-init file(s) and playbook it uses, and a measured rebuild time.

## What you should be able to explain at the end of the week

- What cloud-init does in each boot stage and how to debug it.
- Why first-boot configuration and ongoing configuration are separated.
- Mutable versus immutable infrastructure, with a trade-off for each.
- What Packer builds and when a golden image beats cloud-init plus Ansible.
- Ansible push versus pull, and how a Terraform-created server reaches an Ansible inventory.

---

[← Week 12](../week-12/week-12-terraform-ii-modules-state-and-pipelines.md) | [Overview](../../README.md) | [My notes](week-13-notes.md) | [Exercises](week-13-exercises.md) | [Week 14 →](../week-14/week-14-gitops-with-argo-cd.md)
