[← Week 13 - cloud-init, Packer and golden images](week-13-cloud-init-packer-and-golden-images.md) | [My notes](week-13-notes.md)

# Week 13 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-13-cloud-init-packer-and-golden-images.md).

**Lab note:** exercise 5 rebuilds the Pi (reflashing the SD card wipes it: back up k3s data and anything not in Git first) or a fresh VPS. If you do not want to wipe the Pi, use a fresh VPS or a Multipass VM and keep the Pi steps as the documented second path. For exercise 4 you need a provider account for a real build; without one it is an overview exercise.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | A cloud-init file, validated and tested in a VM | 1 |
| 2 | cloud-init from Terraform on the VPS | 2 |
| 3 | The Pi: user-data plus an Ansible playbook | 3 |
| 4 | A Packer template for a golden image | 4 |
| 5 | Rebuild from scratch and write the runbook | 5 |

## Exercise 1: A cloud-init file, validated and tested in a VM

**Task:**

1. Write `user-data.yaml` starting with `#cloud-config` that: creates your admin user with your SSH public key and passwordless sudo, disables SSH password login, sets the hostname, updates packages, installs `ufw` and `python3`, writes a marker file with `write_files`, and runs one `runcmd` line that records the date.
2. Validate it with `cloud-init schema`.
3. Boot a throwaway VM with it and inspect the result.

```bash
cloud-init schema --config-file user-data.yaml
multipass launch 24.04 --name ci-test --cloud-init user-data.yaml
multipass exec ci-test -- cloud-init status --long
multipass exec ci-test -- sudo cat /var/log/cloud-init-output.log
```

**Done when:**

- `cloud-init schema` reports the file as valid.
- `cloud-init status --long` in the VM shows `status: done` and no errors, and your marker file and user exist.
- You can name the log line that shows your `runcmd` ran.

**Hints:**

- No Multipass? Use a libvirt VM or any cloud image with a NoCloud seed. Check the cloud-init documentation for the NoCloud data source.
- If the user is missing, the YAML is probably invalid or does not start with `#cloud-config`. Run the schema check again, and read `/var/log/cloud-init.log` for warnings.
- Delete the VM afterwards with `multipass delete ci-test --purge`.

**Stretch:** introduce a deliberate typo (a wrong module key), see what `cloud-init schema` says, then fix it. Add a `bootcmd` and observe that it runs on every boot.

## Exercise 2: cloud-init from Terraform on the VPS

**Task:**

1. Put your baseline user-data in `terraform/modules/vps/user-data.yaml.tftpl` and pass it with `templatefile()` into the server's `user_data` argument (variables: hostname, SSH public key, admin user).
2. Plan and apply a fresh server from your module and log in with your key.
3. Change one line of the template and read the plan.

```bash
terraform plan
terraform apply
ssh ADMIN@$(terraform output -raw ipv4_address) cloud-init status --long
```

**Done when:**

- The new server comes up reachable with your key, password login refused, the hostname set.
- You can explain from the plan output whether the template change replaces the server or not, and why.
- No secret (API tokens, passwords) is in the template or in your Git history.

**Hints:**

- If you need to inspect the user-data a running server actually received, use `cloud-init query userdata` on it.
- Keep `ssh_pwauth: false` and put a firewall rule for SSH in the VPS module or in cloud-init, not both with conflicting rules.
- No VPS? Use `multipass` or a libvirt VM as in exercise 1; skip the Terraform step and keep the template.

**Stretch:** make the cloud-init file run `ansible-pull` against your lab repo once at first boot (install `git` and `ansible` through `packages`), and check that the playbook ran.

## Exercise 3: The Pi: user-data plus an Ansible playbook

**Task:**

1. Create `ansible/pi/cloud-init/user-data` and `network-config` in the lab repo for the Pi: user, SSH key, hostname, SSH hardening, Python. No passwords or tokens.
2. Create an Ansible role or playbook `ansible/pi/site.yml` that does the rest: `ufw`, unattended upgrades, kernel and cgroup settings k3s needs on a Pi (take the exact requirements from the k3s documentation), and the k3s install with its configuration file.
3. Run it twice against the current Pi, in check mode first.

```bash
ansible-inventory -i ansible/inventory.yml --graph
ansible-playbook -i ansible/inventory.yml ansible/pi/site.yml --check --diff
ansible-playbook -i ansible/inventory.yml ansible/pi/site.yml
ansible-playbook -i ansible/inventory.yml ansible/pi/site.yml
```

**Done when:**

- The second real run reports `changed=0` (idempotent).
- The files in Git are enough to know what the Pi's boot partition must contain; you can point at each setting and say which file sets it.
- `ansible-lint` (if installed) has no errors on the playbook.

**Hints:**

- On the running Pi the boot partition is mounted at `/boot/firmware`; the label is `system-boot`. Compare your `user-data` with the file there.
- Make tasks idempotent: use modules (`apt`, `lineinfile`, `copy`, `systemd`) instead of `command`, or add `creates:` and `changed_when`.
- Pick the k3s binary by architecture (`aarch64` on the Pi) when you download anything.
- Changing the kernel command line needs a reboot; handle it with a handler and `reboot` module, and make sure Ansible waits for the Pi to come back.

**Stretch:** run the same playbook against a Multipass VM (amd64) by parameterising the architecture, to prove it is not Pi-specific.

## Exercise 4: A Packer template for a golden image

**Task:**

1. Write a Packer template (HCL) with a required plugins block, a source for your provider (for Hetzner Cloud, the `hcloud` plugin: base image, location, server type, snapshot name, SSH user) and a build that provisions it with a shell script or your Ansible role (baseline packages, hardening).
2. Run `packer init`, `packer fmt` and `packer validate`.
3. If you have an account: run `packer build`, then create a server from the resulting snapshot in Terraform (reference the snapshot by name or id).

```bash
packer init .
packer fmt -check .
packer validate .
HCLOUD_TOKEN=... packer build .
```

**Done when:**

- `packer validate` passes.
- With an account: a snapshot exists and a server created from it boots with the baseline already installed (check with `dpkg -l` for a package you baked in).
- Without an account: a written description of what `build` would do, and what you would put in the image and what in cloud-init.

**Hints:**

- Exact argument names depend on the plugin version; read the plugin's documentation for the current ones.
- A snapshot is for one architecture. If you want an Arm image, choose an Arm server type and Arm base image and check the plugin supports it.
- Delete test snapshots afterwards: they are billed.
- Do not bake secrets or SSH host keys unique to one machine into an image; cloud-init regenerates host keys on first boot for most images, but check your base image.

**Stretch:** add a `manifest` post-processor and have the pipeline write the new image id to a file that a Terraform variable reads.

## Exercise 5: Rebuild from scratch and write the runbook

**Task:**

1. Back up what Git does not hold: the kubeconfig, any k3s data you care about, and a list of manual settings.
2. Write `runbooks/rebuild-from-scratch.md` first, as the step list you intend to follow.
3. Rebuild the Pi (reflash the SD card with the Ubuntu image, copy your `user-data` and `network-config` to `system-boot`, boot) or a fresh VPS (Terraform apply). Follow only the runbook. Whenever you deviate, fix the runbook.
4. Time it from "start" to `kubectl get nodes` showing Ready.

```bash
cloud-init status --wait
ansible-playbook -i ansible/inventory.yml ansible/pi/site.yml
scp ADMIN@ubuntu-pi5:/etc/rancher/k3s/k3s.yaml ./kubeconfig-pi   # kubeconfig; adjust server address
KUBECONFIG=./kubeconfig-pi kubectl get nodes -o wide
```

**Done when:**

- The node reports `Ready` and `kubectl get nodes -o wide` shows the arm64 Pi (or your VPS) with the k3s version you expect.
- The runbook is a numbered sequence with commands, expected output and a measured total time.
- A second person (or you, a day later, without the shell history) could follow it.

**Hints:**

- The kubeconfig from k3s points at `127.0.0.1`; replace it with the node's address before using it from WSL2. The file is root-readable on the node; copy it with `sudo` or a root-readable path and protect the copy.
- Keep a "what is not in Git" section in the runbook: it is your gap list and your backup list.
- If the Pi does not boot after reflashing, check the power supply and the SD card first, then the serial or HDMI output.

**Stretch:** make the sequence a single `make rebuild` target or script with `set -euo pipefail` that stops at the first failing step.
