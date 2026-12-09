[Overview](../../README.md) | [My notes](week-01-notes.md) | [Exercises](week-01-exercises.md) | [Week 2 →](../week-02/week-02-pipelines-as-code.md)

# Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline

*Phase 1: Foundations for DevOps and SRE (Weeks 1-4)*

- [ ] **Done**

**Goal:** Set up the lab and measure where you stand today, so that you can see progress in six months.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-01-exercises.md](week-01-exercises.md); your results and write-ups go in [week-01-notes.md](week-01-notes.md).

## Status

Start here. Work through the exercises in this order; each links to its task and to my step-by-step walkthrough.

| Status | Exercise | Task | Walkthrough |
| --- | --- | --- | --- |
| Done | 1. Pi 5 with Ubuntu Server, hardened | [Exercise 1](week-01-exercises.md#exercise-1-pi-5-with-ubuntu-server-hardened) | [Raspberry Pi 5](walkthroughs/ex1-raspberry-pi5.md) |
| Done | 2. Tools in WSL2 and the lab repo | [Exercise 2](week-01-exercises.md#exercise-2-tools-in-wsl2-and-the-lab-repo) | [Tools in WSL2](walkthroughs/ex2a-wsl2-tools.md), [lab repo](walkthroughs/ex2b-lab-repo.md) |
| Done | 3. DORA baseline from Azure DevOps | [Exercise 3](week-01-exercises.md#exercise-3-dora-baseline-from-azure-devops) | [DORA baseline](walkthroughs/ex3-dora-baseline.md) |
| Started | 4. Service inventory and toil log | [Exercise 4](week-01-exercises.md#exercise-4-service-inventory-and-toil-log) | - |
| To do | 5. Baseline report and ops journal | [Exercise 5](week-01-exercises.md#exercise-5-baseline-report-and-ops-journal) | - |

Reading notes on the Google SRE book: [chapter 1](walkthroughs/ch01-introduction.md), [chapter 3](walkthroughs/ch03-embracing-risk.md), [chapter 5](walkthroughs/ch05-eliminating-toil.md).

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

DORA (DevOps Research and Assessment, the research team now at Google) found four metrics that together show how well a team delivers software. The first two measure speed, the last two stability:

| | Metric | Question | Measured how |
| --- | --- | --- | --- |
| Speed | Deployment frequency | How often do we deploy to production? | Count successful production deployments per week. |
| Speed | Lead time for changes | How long from commit to running in production? | Median of (deploy time - commit time). |
| Stability | Change failure rate | What share of deployments cause a failure? | Failed or rolled-back deployments / all deployments. |
| Stability | Time to restore | How long to recover from a failure? | Median time from detection to recovery. |

DORA's main finding is that speed and stability go together: teams that deploy often in small batches also fail less and recover faster.

This week's job is a **baseline**: measure one real service before the plan changes anything. In week 26 you measure again the same way, and the difference shows what the six months changed. So what matters is a method you can repeat, not good numbers.

- **Where the data is:** the Azure DevOps REST API. Every pipeline run has a result, a start and finish time, and the commit it built (`sourceVersion`). Your server's supported `api-version` depends on its release, so check it in the server's documentation; do not copy `7.1` from a cloud example blindly.
- **Read access only:** a PAT with Build (Read) and Code (Read), kept in an environment variable (`read -s ADO_PAT`), never in a file in Git.
- **Use the median, not the average.** One run that waited over a long weekend pulls an average way up.

How each metric maps to the pipeline data, and the catch:

| Metric | From the runs | The catch |
| --- | --- | --- |
| Deployment frequency | Successful production runs, grouped by week (`jq` + `strftime("%G-W%V")`) | If the pipeline also builds non-production branches, filter on branch or stage. |
| Lead time | `finishTime` minus the time of the first commit in the run | The run only gives the latest commit. For the first one you need `/builds/{id}/changes`, which is why the PAT needs Code (Read). |
| Change failure rate | Failed or rolled-back runs / all production runs | A failed build isn't a deployment that broke production. Say which definition you used. |
| Time to restore | From a failed run to the next successful one | Only an approximation. Real time to restore starts when users are hit, which is in an incident log, not the pipeline. |

- **Be honest about gaps.** You can probably measure deployment frequency well, lead time reasonably, and the other two only roughly. That is an expected result. For each metric you can't measure properly, write down what data is missing and how you will start collecting it. Alerting (week 21), postmortems (week 23) and release safety (week 24) fill those gaps on purpose.
- **Use the numbers carefully.** They are for finding bottlenecks and tracking your own progress, never for ranking people. Once a metric becomes a target, people optimise the number instead of the delivery.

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
