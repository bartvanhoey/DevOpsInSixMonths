[Overview](../../README.md) | [My notes](week-01-notes.md) | [Exercises](week-01-exercises.md) | [Week 2 →](../week-02/week-02-pipelines-as-code.md)

# Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline

*Phase 1: Foundations for DevOps and SRE (Weeks 1-4)*

- [ ] **Done**

**Goal:** Set up the lab and measure where you stand today, so that you can see progress in six months.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-01-exercises.md](week-01-exercises.md); your results and write-ups go in [week-01-notes.md](week-01-notes.md).

**Reading:**

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): Ch. 1 [Introduction](https://sre.google/sre-book/introduction/), Ch. 3 [Embracing Risk](https://sre.google/sre-book/embracing-risk/), Ch. 5 [Eliminating Toil](https://sre.google/sre-book/eliminating-toil/).
- *[Accelerate](https://itrevolution.com/product/accelerate/)*: Ch. 2 Measuring Performance (the four key metrics).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | DevOps and SRE: what they are and are not | 1 h | 5 (part 1) |
| 2 | The lab: Pi 5, VPS, WSL2 tools | 2 h | 1 + 2 |
| 3 | DORA metrics and where the data lives | 1.5 h | 3 |
| 4 | Service inventory and a toil log | 1 h | 4 |
| 5 (weekend) | Baseline report and a first ops journal entry | 1.5-2 h | 5 + deliverable |

## Session 1: DevOps and SRE (Exercise 5, part 1)

- **DevOps** is a culture and set of practices that shortens the path from commit to production and shares ownership between dev and ops. The CALMS summary: Culture, Automation, Lean, Measurement, Sharing.
- **SRE** is a concrete way to run it: treat operations as a software problem. The key ideas are:
  - **SLOs and error budgets** decide how much risk is acceptable, and replace arguments with numbers.
  - **Toil** (manual, repetitive, automatable work that scales with the service) is measured and reduced; Google's guideline is to keep it under 50% of an SRE's time.
  - **Blameless postmortems** fix systems and processes, not people.
  - **Observability** lets you ask new questions about a running system.
- **Where you are now:** you build and maintain pipelines (the "delivery" part). The gap is running systems, defining infrastructure as code, and operating reliably. The 26 weeks cover those in that order.
- **Three ways** (The DevOps Handbook): flow (fast left to right), feedback (fast right to left), continual learning.

**Write down:** one sentence on how DevOps and SRE differ, in your own words.

## Session 2: The lab (Exercises 1 and 2)

- **Pi 5:** flash Ubuntu Server for Raspberry Pi (64-bit) with Raspberry Pi Imager. In the imager's settings set the hostname, your user, your SSH public key, and disable password login. Give it a fixed IP or a DHCP reservation on your router. Ubuntu's Pi images use cloud-init for this first-boot setup, which returns in week 13.
- **Hardening:** apply what you did in LinuxInSixMonths week 9 (SSH keys, `ufw`, unattended upgrades). Use the same checklist; do not skip it because "it is only a lab".
- **VPS:** create it later (week 11, with Terraform). For now only create the account and an API token and keep them in a password manager, never in Git.
- **Tools in WSL2:** `kubectl`, `helm`, `terraform` or `tofu`, `ansible`, `jq`, `yq`, `shellcheck`, `az`. Install them one at a time and record the exact versions; you will pin them in week 12.
- **The lab repo:** one Git repo for everything you build (`devops-platform-lab`). A simple layout is `terraform/`, `ansible/`, `k8s/`, `apps/`, `observability/`, `runbooks/`, `docs/`.

**Write down:** the Pi's IP, OS version (`lsb_release -a`), kernel (`uname -r`) and architecture (`uname -m`: expect `aarch64`).

## Session 3: DORA metrics (Exercise 3)

DORA's four key metrics measure software delivery performance:

| Metric | Question | Measured how |
| --- | --- | --- |
| Deployment frequency | How often do we deploy to production? | Count successful production deployments per week. |
| Lead time for changes | How long from commit to running in production? | Median of (deploy time - commit time). |
| Change failure rate | What share of deployments cause a failure? | Failed or rolled-back deployments / all deployments. |
| Time to restore | How long to recover from a failure? | Median time from detection to recovery. |

- **Where the data is:** the Azure DevOps REST API (builds, releases or pipeline runs, commits linked to a run). Your server's supported `api-version` depends on its version, so check it in the server's documentation; do not copy a cloud example blindly.
- **Be honest about gaps.** If "failure" and "restore" are not recorded anywhere today, that is a finding: write down how you will start recording them.
- **Use the numbers carefully.** They are for finding bottlenecks and tracking your own progress, not for ranking people.

**Write down:** which of the four you can measure today, and which need new data.

## Session 4: Service inventory and toil (Exercise 4)

- **Service inventory:** pick one real internal app. Note its users, dependencies, how it is built and deployed, who is called when it breaks, and how you currently find out it is down. This app becomes your main subject for SLOs (week 22) and OpenTelemetry (week 19).
- **Toil log:** for one week, write down every manual, repetitive ops task: what, how long, how often. Toil has these traits: manual, repetitive, automatable, tactical (no lasting value), and it grows with the service. Pick the biggest item as your first automation target.

**Write down:** the top 3 toil items with minutes per week.

## Session 5 (weekend): Baseline report (Exercise 5)

- Collect everything into one baseline page in the lab repo: the lab inventory, the DORA numbers (with their gaps), the service inventory and the top toil items.
- Start an **ops journal** (`docs/ops-journal.md`): a dated entry for what you did, what broke and what you learned. Keep it up for 26 weeks; it feeds the postmortems in week 23.

## Deliverable

A `devops-platform-lab` repo with a baseline report (`docs/baseline.md`): lab inventory, DORA numbers for one service, a service inventory and a top-3 toil list.

## What you should be able to explain at the end of the week

- What SRE adds to DevOps, in one minute.
- The four DORA metrics and what you can and cannot measure today.
- What toil is and which of your tasks count as toil.

---

[Overview](../../README.md) | [My notes](week-01-notes.md) | [Exercises](week-01-exercises.md) | [Week 2 →](../week-02/week-02-pipelines-as-code.md)
