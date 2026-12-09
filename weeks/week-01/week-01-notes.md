[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](week-01-devops-and-sre-mindset-lab-and-dora-baseline.md)

# Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline: notes

**Status:** Done (exercise 4 skipped)

## Site Reliability Engineering (SRE)

My reading notes on the Google SRE book, one file per chapter:

- [Chapter 1: Introduction](walkthroughs/ch01-introduction.md)
- [Chapter 3: Embracing Risk](walkthroughs/ch03-embracing-risk.md)
- [Chapter 5: Eliminating Toil](walkthroughs/ch05-eliminating-toil.md)

## Exercises

### Exercise 1

> Pi 5 with Ubuntu Server, hardened.

**Status:** Done. The Pi runs Ubuntu Server 26.10 at 192.168.0.194, with key-only SSH, unattended upgrades and a firewall that allows only SSH. All "Done when" checks pass. Known risk: 26.10 is not an LTS release.

The full write-up, with every command, its output and why it is needed, is in [ex1-raspberry-pi5.md](walkthroughs/ex1-raspberry-pi5.md).

### Exercise 2

> Tools in WSL2 and the lab repo.

**Status:** Done. All eight tools print a version, recorded in `docs/tool-versions.md`, and `devops-platform-lab` has its first commit with a clean `git status`.

The full write-ups, with every command, its output and why it is needed, are in [ex2a-wsl2-tools.md](walkthroughs/ex2a-wsl2-tools.md) (the tools) and [ex2b-lab-repo.md](walkthroughs/ex2b-lab-repo.md) (the repo).

**Why the tools go in WSL2, not on the Pi**

WSL2 is my workstation: the place I run commands from. The Pi is a target those commands act on. The plan's lab table says the same: WSL2 is for "kubectl, helm, terraform, ansible, git, all CLIs", and the Pi only runs k3s.

These are all client tools that talk to the Pi (or the VPS, or Azure) over the network:

| Tool | Runs in WSL2, talks to… | How |
| --- | --- | --- |
| `kubectl`, `helm` | the k3s cluster on the Pi | Kubernetes API on port 6443, using the kubeconfig I copy in week 6 |
| `ansible` | the Pi and the VPS | SSH. Ansible is agentless: the target only needs SSH and Python, which Ubuntu already has |
| `terraform` | the Hetzner API (VPS) | HTTPS. Terraform can't provision the physical Pi at all |
| `az` | my Azure DevOps Server | HTTPS (REST API, for the DORA numbers in exercise 3) |
| `jq`, `yq`, `shellcheck` | nothing; they work on local files and output | used while I write scripts, manifests and pipelines |

Why not on the Pi:

- **Servers should be replaceable.** In week 13 I rebuild the Pi from Git with cloud-init and Ansible. Anything installed on it by hand is gone after a rebuild, and the tools would disappear with it. The workstation is the stable part.
- **This is how production works.** You don't log into production servers to run Helm or Terraform. You run them from a workstation or a pipeline. The fewer tools on a server, the less there is to patch and attack.
- **The Pi has little to spare.** It has 8 GB of RAM and an SD card, and k3s plus the observability stack later on will need all of it.
- **My editor is in WSL2.** The manifests, Terraform files and playbooks live in `devops-platform-lab` in WSL2, so the tools that read them belong there too.

One exception in week 6: k3s comes with its own built-in kubectl. On the Pi, `sudo k3s kubectl get nodes` works without installing anything. It's handy for a quick check while logged in. Day to day, I use the `kubectl` in WSL2.

### Exercise 3

> DORA baseline from Azure DevOps.

**Status:** Done. `docs/dora-baseline.md` has the four metrics with period, sample size, method and gaps.

The full write-up, with every command, its output and why it is needed, is in [ex3-dora-baseline.md](walkthroughs/ex3-dora-baseline.md).

### Exercise 4

> Service inventory and toil log.

**Status:** Skipped. I chose not to do the service inventory and the toil log this week. The empty templates stay in `docs/` in `devops-platform-lab` in case I pick them up later.

_Commands, results, what surprised me._

### Exercise 5

> Baseline report and ops journal.

**Status:** Done. `docs/baseline.md` in `devops-platform-lab` has my short answers on DevOps vs SRE and on toil, the lab inventory and the DORA summary. `docs/ops-journal.md` has the week 1 entry, plus tables for rollbacks, hotfixes and incidents.

_Commands, results, what surprised me._
