[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](../week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](../week-01-notes.md) | [Exercises](../week-01-exercises.md#exercise-1-pi-5-with-ubuntu-server-hardened)

# Week 1 - Raspberry Pi 5 setup and hardening

My write-up of [Exercise 1](../week-01-exercises.md#exercise-1-pi-5-with-ubuntu-server-hardened): Ubuntu Server on the Pi 5, reachable over SSH with a key only, and hardened.

## 1. Flash the SD card (Raspberry Pi Imager)

I flashed the SD card with Ubuntu Server 26.10 (64-bit) for Raspberry Pi, set the hostname to `ubuntu-pi5`, created a user, added my SSH public key, and disabled password login. I booted it, assigned a fixed IP via DHCP reservation on my router (192.168.0.194), and logged in from WSL2 using `ssh`.

**Why:** the Imager's settings are applied by cloud-init on the first boot. The Pi comes up already reachable over SSH with my key, and password login never exists, not even for a moment.

## 2. Boot, reserve the IP, connect

I reserved the Pi's IP on the router and added an SSH alias in WSL, so `ssh ubuntu-pi5` connects with the right user and key.

**Why:** a DHCP reservation keeps the IP from changing, so later scripts, kubeconfigs and Ansible inventories won't break. `IdentitiesOnly yes` makes SSH offer only this key, not every key in `~/.ssh`.

Add the content below to ~/.ssh/config in WSL

```text
Host ubuntu-pi5
  HostName 192.168.0.194
  User bartvanhoey
  IdentityFile ~/.ssh/id_ed25519
  IdentitiesOnly yes
```

What each line does:

- `Host ubuntu-pi5`: the alias I type, as in `ssh ubuntu-pi5`.
- `HostName`: the real address the alias points to (the reserved IP).
- `User`: the user to log in as, so I don't have to type `bartvanhoey@`.
- `IdentityFile`: the private key to use for this host.
- `IdentitiesOnly yes`: offer only that key. Without it, SSH tries every key it finds, and the server can drop the connection after too many failed attempts.

## 3. Harden the Pi

I updated the system, turned on automatic security updates, blocked root and password logins over SSH, and enabled a firewall that allows only SSH.

**Why:** even a lab machine is a real server on my network. Patches close known holes, key-only SSH stops password guessing, and a default-deny firewall means only ports I open on purpose are reachable. The settings go in `00-hardening.conf` because sshd uses the first value it reads, so this file wins over cloud-init's `50-cloud-init.conf`.

```bash
sudo apt update && sudo apt full-upgrade -y

# Unattended upgrades
sudo apt install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades     # answer Yes
sudo unattended-upgrade --dry-run -d | tail

# SSH: no root, no passwords
sudo tee /etc/ssh/sshd_config.d/00-hardening.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
EOF

sudo sshd -t && sudo systemctl restart ssh
sudo sshd -T | grep -Ei 'permitrootlogin|passwordauth|kbdinteractive'

# Firewall: allow SSH *before* enabling
sudo ufw allow OpenSSH        # or: sudo ufw limit OpenSSH
#(rate-limits brute force)
sudo ufw enable
sudo ufw status verbose
```

What each part does:

- **Update:** `apt update` refreshes the package lists. `apt full-upgrade -y` installs all updates, including ones that add or remove packages (for example a new kernel).
- **Unattended upgrades:**
  - `apt install unattended-upgrades` installs the service that installs security updates automatically every day.
  - `dpkg-reconfigure -plow unattended-upgrades` turns it on (it writes `/etc/apt/apt.conf.d/20auto-upgrades`).
  - `unattended-upgrade --dry-run -d` does a test run with debug output and installs nothing. It shows whether the config works.
- **SSH hardening:**
  - `tee … <<'EOF'` writes the lines up to `EOF` into a new drop-in file. `sudo tee` is used because a plain `>` redirect would run without root rights. The quotes around `'EOF'` stop the shell from expanding anything in the text.
  - `PermitRootLogin no` blocks logging in as root, so an attacker would need to know my username too.
  - `PasswordAuthentication no` and `KbdInteractiveAuthentication no` switch off both kinds of password login. `PubkeyAuthentication yes` keeps key login on.
  - `sshd -t` checks the config for errors. Only if it passes (`&&`) does `systemctl restart ssh` load the new config, so a typo can't lock me out.
  - `sshd -T` prints the settings sshd actually uses after reading all config files. The `grep` keeps only the three I care about.
- **Firewall:**
  - `ufw allow OpenSSH` opens port 22. It comes before `ufw enable`, because enabling a default-deny firewall first would cut off my own SSH session.
  - `ufw limit OpenSSH` is an alternative that also blocks an IP after 6 connection attempts within 30 seconds.
  - `ufw enable` turns the firewall on and starts it at every boot.
  - `ufw status verbose` shows the rules and the default policies (deny incoming, allow outgoing).

Result: `sshd -T` shows the hardening is active, and `ufw` allows only SSH.

```text
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
```

```text
Status: active
Logging: on (low)
Default: deny (incoming), allow (outgoing), disabled (routed)
New profiles: skip

To                         Action      From
--                         ------      ----
22/tcp (OpenSSH)           ALLOW IN    Anywhere
22/tcp (OpenSSH (v6))      ALLOW IN    Anywhere (v6)
```

## 4. Check the "Done when" conditions (from WSL)

I tested from the outside that key login works and that a login without a key is refused.

**Why:** a config file only says what should happen. Testing from another machine proves the hardening actually works.

```bash
ssh ubuntu-pi5 'echo ok'                  # works
ssh -o PubkeyAuthentication=no ubuntu-pi5 # must say "Permission denied (publickey)"
```

What each command does:

- `ssh ubuntu-pi5 'echo ok'` logs in with my key, runs one command and exits. Seeing `ok` proves key login works.
- `ssh -o PubkeyAuthentication=no ubuntu-pi5` tells my SSH client not to use keys, so the only way left in is a password. The server must refuse. `(publickey)` in the error means public key is the only login method the server accepts.

Result: the login without a key is refused, so only key-based login works.

```text
$ ssh -o PubkeyAuthentication=no ubuntu-pi5
bartvanhoey@192.168.0.194: Permission denied (publickey).
```

## 5. Pi facts

I recorded the OS, kernel, architecture, memory, root device, cgroup version and cloud-init status.

**Why:** this is the baseline for later weeks. `aarch64` means every image I run needs an arm64 variant (week 5). cgroups v2 is what k3s and container limits build on (weeks 4 and 6). The SD card as root device is why Prometheus and Loki move to an SSD in week 17.

| Fact | Command | Value |
| --- | --- | --- |
| OS | `lsb_release -a` | Ubuntu 26.10 (stonking) |
| Kernel | `uname -r` | `7.3.0-1003-raspi` |
| Architecture | `uname -m` | `aarch64` |
| Memory | `free -h` | 7.7 GiB total, no swap |
| Root device | `findmnt /` | `/dev/mmcblk0p2` (SD card), ext4 |
| cgroups | `stat -fc %T /sys/fs/cgroup` | `cgroup2fs` (v2) |
| cloud-init | `cloud-init status` | `status: done` |

What surprised me: `cloud-init.log` is readable only by root, so the stretch grep needs `sudo`. Long commands also break when a paste wraps them over several lines.

## 6. Known risk: not an LTS release

**Why this is written down:** a known risk only gets managed if it's on paper, together with what will make me act on it.

The Pi runs Ubuntu 26.10, an interim release with 9 months of support (end of life around July 2027). That is close to the end of this 26-week plan, and k3s and most Helm charts are tested mainly on LTS releases. I chose to keep it. If something breaks because of the release, or support ends before the plan is finished, I will reflash with 26.04 LTS. Week 13 (cloud-init) is a good moment to rebuild anyway.
