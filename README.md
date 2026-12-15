# DevOps in 6 Months

**Read it as a website, with a sidebar for all 26 weeks:** [bartvanhoey.github.io/DevOpsInSixMonths](https://bartvanhoey.github.io/DevOpsInSixMonths/)

A 26-week plan for a .NET developer who builds CI/CD pipelines and wants to become a DevOps / SRE engineer with a strong focus on Linux: from "I maintain pipelines" to "I run, automate and reliably operate systems".

This repo is the second step after [LinuxInSixMonths](https://github.com/bartvanhoey/LinuxInSixMonths). That plan teaches the Linux server skills (shell, systemd, hardening, nginx/TLS, Bash, Docker, Ansible, basic monitoring). This plan builds the platform and reliability layer on top: Kubernetes, infrastructure as code, GitOps, observability and SRE practice. Everything runs on and is debugged from Linux.

## How to use this plan

- **Prerequisite:** the core of LinuxInSixMonths (at least weeks 1-16, ideally also Docker and Ansible, weeks 17-24). Where this plan revisits a topic, it only recaps what you need and then goes further.
- **Time budget:** about 6-8 hours per week, for example four evenings of one hour plus one longer weekend session. Missing a week is fine; shift everything and keep going.
- **Every week has three files:**
  - **The week file** (`week-NN-<topic>.md`): goal, reading, the topics to study per session, and the deliverable.
  - **The exercises** (`week-NN-exercises.md`): hands-on tasks. Each has a "done when" check, hints, and a stretch goal. Infrastructure work usually has more than one right answer, so you get checks and hints instead of one fixed solution.
  - **Your notes** (`week-NN-notes.md`): a template for commands, results and what surprised you.
  - **Your walkthroughs** (`walkthroughs/`, optional): longer step-by-step write-ups, one per exercise, named `exN-<topic>.md` (`exNa-`, `exNb-` when an exercise has more than one), and reading notes with one file per book chapter, named `chNN-<topic>.md`. The notes file links to them, so the week folder itself stays at three files.
- **Keep tasks and results apart.** This works the same in every week:
  1. The exercises file holds only the tasks. Do not add your steps, output or answers to it.
  2. Write the steps, commands, output and conclusions in `walkthroughs/exN-<topic>.md`. Start it with links to the week file, your notes and the exercise, then a `# Week N - <title>` heading. A short result can go straight in the notes instead.
  3. In the notes, add the exercise under `## Exercises` with its status, the result in a few sentences and a link to the walkthrough.

  [Week 3, exercise 1](weeks/week-03/walkthroughs/ex1-cpu-load.md) is an example. The website adds new walkthroughs to the sidebar by itself.
- **Learn by doing real work.** Every week ends with a deliverable you can show. If you can only read about it, you have not finished the week.
- **Keep one lab repo** (manifests, Terraform, playbooks, dashboards, runbooks) next to this one. It becomes your portfolio. Your cheat sheet is [cheatsheet.md](cheatsheet.md).
- **Use your job as the lab.** Your on-prem Azure DevOps setup is the training ground: measure DORA metrics there, add OpenTelemetry to one app, define an SLO for one service.
- **Break things on purpose** (weeks 12, 23, 25), then find the cause from your dashboards.

### A realistic expectation

Six months of steady work makes you a capable practitioner who can build and operate a small production platform and apply SRE practices to your own services. Real SRE judgment comes from years of production incidents. The game days, postmortems and the capstone compress that experience as far as practice can.

## The lab

| Part | What | Used for |
| --- | --- | --- |
| **WSL2 (Ubuntu LTS)** | Your daily dev box (from the Linux plan). | kubectl, helm, terraform, ansible, git, all CLIs. |
| **Raspberry Pi 5, 8 GB** | Ubuntu Server for Raspberry Pi (64-bit), running k3s. | The Kubernetes cluster, GitOps, observability, chaos. |
| **A small VPS** (Hetzner Cloud suggested, any provider works) | 1-2 cheap instances (a few euros per month) you may destroy and recreate. | Terraform weeks, a second k3s node, public ingress with TLS. |
| **Your Azure DevOps Server** | Your existing on-prem setup. | DORA baseline, pipelines, the self-hosted agent. |

**Notes for the Pi 5 (arm64):**

- **Storage:** the Pi boots from an SD card for now. Use an A2-rated card of 64 GB or more.
  - **Buy a USB 3 SSD (240-256 GB) before week 17.** Prometheus, Loki and Tempo write constantly and will be slow or wear out an SD card. Week 17 includes migrating k3s data to the SSD.
- **Architecture:** all images for the Pi must be arm64. Week 5 teaches multi-arch builds with `docker buildx`. Exercises that pull third-party images say when to check for an arm64 variant.
- **Terraform cannot provision a physical Pi.** The Terraform weeks use the VPS. For the Pi you use cloud-init and Ansible, which teaches the same "rebuild from Git" lesson (week 13).
- **Cooling and power:** use a proper cooler and the official 27 W power supply, or the Pi throttles and browns out under load.
- **No VPS?** Run two Multipass or libvirt VMs on your PC instead. Exercises that need a VPS say what to change.

## Overview

| Phase | Focus | Weeks | What you get |
| --- | --- | --- | --- |
| [1](#phase-1-foundations-for-devops-and-sre) | **Foundations** | 1-4 | Mindset, lab, DORA baseline, pipelines as code, Linux performance and container internals. |
| [2](#phase-2-containers-and-kubernetes) | **Containers and Kubernetes** | 5-10 | Multi-arch images, k3s on the Pi, services, probes, storage, Helm. |
| [3](#phase-3-infrastructure-as-code-and-gitops) | **IaC and GitOps** | 11-16 | Terraform, cloud-init, Argo CD, secrets, supply-chain security, pipeline to cluster. |
| [4](#phase-4-observability) | **Observability** | 17-21 | Prometheus, Grafana, OpenTelemetry, Loki, alerts that matter. |
| [5](#phase-5-sre-practice) | **SRE practice** | 22-26 | SLOs, incidents, release safety, chaos, capstone. |

## Weekly plan

### Phase 1: Foundations for DevOps and SRE

*Weeks 1-4. Mindset, lab, DORA baseline, pipelines as code, Linux performance and container internals.*

- [Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](weeks/week-01/week-01-devops-and-sre-mindset-lab-and-dora-baseline.md): Set up the lab and measure where you stand today.
- [Week 2 - Pipelines as code](weeks/week-02/week-02-pipelines-as-code.md): Turn pipelines into reviewed, reusable, versioned code.
- [Week 3 - Linux performance for SRE](weeks/week-03/week-03-linux-performance-for-sre.md): Find the bottleneck with a method instead of guessing.
- [Week 4 - Linux internals for containers](weeks/week-04/week-04-linux-internals-for-containers.md): Understand namespaces, cgroups and capabilities, the base of every container.

### Phase 2: Containers and Kubernetes

*Weeks 5-10. Multi-arch images, k3s on the Pi, services, probes, storage, Helm.*

- [Week 5 - Container images done right](weeks/week-05/week-05-container-images-done-right.md): Small, safe, multi-arch images with scanning and an SBOM.
- [Week 6 - k3s and the Kubernetes basics](weeks/week-06/week-06-k3s-and-the-kubernetes-basics.md): Run a real cluster on the Pi and deploy to it.
- [Week 7 - Services, Ingress and configuration](weeks/week-07/week-07-services-ingress-and-config.md): Expose an app and feed it configuration.
- [Week 8 - Probes, resources and scheduling](weeks/week-08/week-08-probes-resources-and-scheduling.md): Make workloads self-healing and well-behaved.
- [Week 9 - Storage and stateful workloads](weeks/week-09/week-09-storage-and-stateful-workloads.md): Run a database in the cluster and back it up.
- [Week 10 - Helm, Kustomize and troubleshooting](weeks/week-10/week-10-helm-kustomize-and-troubleshooting.md): Package deployments and debug them quickly.

### Phase 3: Infrastructure as code and GitOps

*Weeks 11-16. Terraform, cloud-init, Argo CD, secrets, supply-chain security, pipeline to cluster.*

- [Week 11 - Terraform I](weeks/week-11/week-11-terraform-i.md): Describe and create servers from code.
- [Week 12 - Terraform II: modules, state and pipelines](weeks/week-12/week-12-terraform-ii-modules-state-and-pipelines.md): Structure Terraform and run it safely from a pipeline.
- [Week 13 - cloud-init, Packer and golden images](weeks/week-13/week-13-cloud-init-packer-and-golden-images.md): Make every server reproducible from its first boot.
- [Week 14 - GitOps with Argo CD](weeks/week-14/week-14-gitops-with-argo-cd.md): Let Git be the source of truth for the cluster.
- [Week 15 - Secrets and supply-chain security](weeks/week-15/week-15-secrets-and-supply-chain-security.md): Keep secrets out of Git and prove what you ship.
- [Week 16 - Pipeline to cluster](weeks/week-16/week-16-pipeline-to-cluster.md): Commit to a running, promoted deployment, fully automated.

### Phase 4: Observability

*Weeks 17-21. Prometheus, Grafana, OpenTelemetry, Loki, alerts that matter.*

- [Week 17 - Metrics with Prometheus](weeks/week-17/week-17-metrics-with-prometheus.md): Collect and query metrics, on an SSD.
- [Week 18 - Grafana and the golden signals](weeks/week-18/week-18-grafana-and-the-golden-signals.md): Dashboards that answer questions.
- [Week 19 - OpenTelemetry for .NET](weeks/week-19/week-19-opentelemetry-for-dotnet.md): Traces, metrics and logs from your own app.
- [Week 20 - Logs with Loki](weeks/week-20/week-20-logs-with-loki.md): Search logs and connect them to traces.
- [Week 21 - Alerting that matters](weeks/week-21/week-21-alerting-that-matters.md): Page on symptoms users feel, not on causes.

### Phase 5: SRE practice

*Weeks 22-26. SLOs, incidents, release safety, chaos, capstone.*

- [Week 22 - SLIs, SLOs and error budgets](weeks/week-22/week-22-slis-slos-and-error-budgets.md): Define "reliable enough" for one service.
- [Week 23 - Incident response and postmortems](weeks/week-23/week-23-incident-response-and-postmortems.md): Handle an incident calmly and learn from it.
- [Week 24 - Release safety](weeks/week-24/week-24-release-safety.md): Ship changes with small blast radius and a way back.
- [Week 25 - Chaos, backups and capacity](weeks/week-25/week-25-chaos-backups-and-capacity.md): Prove it survives, restores and scales.
- [Week 26 - Capstone and review](weeks/week-26/week-26-capstone-and-review.md): Rebuild the platform from nothing and re-measure.

## Final self-check: what I can do after 26 weeks

- [ ] Measure the four DORA metrics for a real service and explain what moves them.
- [ ] Write reusable multi-stage Azure DevOps pipelines with templates, environments and approvals.
- [ ] Diagnose CPU, memory, disk and network bottlenecks on Linux with a method (USE) and standard tools.
- [ ] Explain namespaces, cgroups v2 and capabilities, and what a container really is.
- [ ] Build small, non-root, multi-arch images with a scan and an SBOM.
- [ ] Run k3s, deploy an app with probes, limits, Ingress, config and persistent storage, and debug it with kubectl.
- [ ] Package deployments with Helm or Kustomize.
- [ ] Create and destroy servers with Terraform (remote state, modules) and configure them with cloud-init and Ansible.
- [ ] Run GitOps with Argo CD: Git is the source of truth and drift is corrected automatically.
- [ ] Keep secrets out of Git (SOPS or similar) and sign images and verify them.
- [ ] Run Prometheus, Grafana, Loki and Tempo, and instrument a .NET app with OpenTelemetry.
- [ ] Write alerts on symptoms and burn rates, each linked to a runbook.
- [ ] Define SLIs, SLOs and an error budget for a service and use the budget to decide.
- [ ] Run an incident (roles, timeline, communication) and write a blameless postmortem.
- [ ] Release with canary or blue/green, roll back, and migrate a database without downtime.
- [ ] Restore from backup, survive a chaos experiment, and rebuild the whole platform from Git.

## Lint Markdown before pushing

The repo has a `pre-push` hook in `.githooks/` that runs markdownlint on the same files as the CI check. Git does not use it automatically; enable it once per clone (requires Node.js in WSL):

```bash
git config core.hooksPath .githooks
```

To run the check by hand: `.githooks/pre-push`.

## Resources

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* and *[The Site Reliability Workbook](https://sre.google/workbook/table-of-contents/)* (Google, free online): the core of Phase 5.
- *[Accelerate](https://itrevolution.com/product/accelerate/)* (Forsgren, Humble, Kim): the DORA metrics and why they matter.
- *[The DevOps Handbook](https://itrevolution.com/product/the-devops-handbook-second-edition/)*.
- *[Observability Engineering](https://www.oreilly.com/library/view/observability-engineering/9781492076438/)* (Majors, Fong-Jones, Miranda): Phase 4.
- *[Kubernetes in Action](https://www.manning.com/books/kubernetes-in-action)* (Marko Lukša) and the official [Kubernetes documentation](https://kubernetes.io/docs/concepts/): Phase 2.
- *[Terraform: Up & Running](https://www.terraformupandrunning.com/)* (Yevgeniy Brikman) and the [Terraform](https://developer.hashicorp.com/terraform/language) / [OpenTofu](https://opentofu.org/docs/) documentation: Phase 3.
- *[Systems Performance](https://www.brendangregg.com/systems-performance-2nd-edition-book.html)* (Brendan Gregg) and [brendangregg.com](https://www.brendangregg.com/linuxperf.html): week 3 and beyond.
- Optional certifications: CKA or CKAD (Kubernetes, see the [CNCF curriculum](https://github.com/cncf/curriculum)), AZ-400 (Azure DevOps Engineer), LFCS (Linux). Check the current exam versions before you book one.

**Connecting to your other goals:** platform work and AI work fit together. Internal developer platforms, golden-path templates and AI-assisted operations are hybrid-role territory, and your plugin marketplace is already platform engineering.

## Licence

This plan is licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). You may copy, adapt and share it, also commercially, as long as you credit "DevOps in 6 Months by Bart Van Hoey", link to this repo and say whether you changed anything. The full licence text is in the `LICENSE` file.
