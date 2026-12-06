[Overview](../../README.md) | [My notes](week-26-notes.md) | [Exercises](week-26-exercises.md) | [← Week 25](../week-25/week-25-chaos-backups-and-capacity.md)

# Week 26 - Capstone and review

*Phase 5: SRE practice (Weeks 22-26)*

- [ ] **Done**

**Goal:** Rebuild the platform from nothing using only what is in Git and your backups, time it, learn from what breaks, and measure how far you have come since week 1.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-26-exercises.md](week-26-exercises.md); your results and write-ups go in [week-26-notes.md](week-26-notes.md).

**Reading:**

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): re-read the chapter on [Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) and the one on [Embracing Risk](https://sre.google/sre-book/embracing-risk/), now that you have run the practices.
- *[Accelerate](https://itrevolution.com/product/accelerate/)*: the chapter on measuring performance, to re-read before you compare your DORA numbers.
- Your own ops journal (`docs/ops-journal.md`) from week 1 onwards. It is the best reading of the week.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Plan the rebuild and write the command sequence | 1 h | 1 |
| 2 | Rebuild part 1: wipe, VPS, cloud-init, Ansible, k3s | 2 h | 2 |
| 3 | Rebuild part 2: Argo CD, apps, secrets, observability | 2 h | 3 |
| 4 | Re-measure: DORA, SLO and budget | 1 h | 4 |
| 5 (weekend) | Final review, cheat sheet, next steps, portfolio | 1.5-2 h | 5 + 6 + deliverable |

## Session 1: Plan the rebuild (Exercise 1)

- **The idea:** a platform you cannot rebuild is a pet. Rebuilding from Git proves that your documentation, automation and backups are real. The week 25 restore drill was a rehearsal; this is the full run.
- **Write the sequence before you start,** as one runbook (`runbooks/rebuild.md`) in the order things depend on each other:
  1. Prerequisites outside the cluster: Git access, the SOPS/age key, the restic password, API tokens, the Terraform state backend access.
  2. VPS: `terraform destroy`, then `terraform apply` (week 11), with cloud-init for first boot.
  3. Pi: re-flash the SSD (Ubuntu Server, cloud-init user data), then Ansible (week 13) for hardening, packages and node settings.
  4. k3s install on the Pi (and the VPS as agent, if you use it).
  5. Argo CD bootstrap: install Argo CD, then apply the root application (app of apps).
  6. Secrets: provide the decryption key so that encrypted secrets in Git become usable (week 15).
  7. Platform apps: ingress, certificates, storage, then observability (Prometheus, Grafana, Loki, Tempo), then the Blazor app and PostgreSQL.
  8. Data: restore PostgreSQL from the off-Pi backup (week 25).
  9. Verify: SLI back to normal, dashboards, alerts firing test, the app serving over TLS.
- **Define "done":** a precise condition you can check, for example "the app answers over HTTPS, dashboards show data, the restored database has the expected row counts, and a test alert reaches my channel".
- **Safety:** before wiping the Pi, make a final backup, copy it off the Pi, and verify that you can read it from somewhere else. Keep the old SSD content untouched if you have a second drive. Record the start time.
- **Pitfalls:** a bootstrap step that exists only in your head or shell history; secrets that only live on the machine you are about to wipe; a Terraform state that lives on the VPS you are destroying.

**Write down:** the command sequence as you intend to run it, and your definition of done.

## Session 2: Rebuild part 1 (Exercise 2)

- **Start the stopwatch,** and keep a timeline as in a game day: every step with the time it started and ended, and every surprise.
- **Wipe and recreate:** `terraform destroy` and `terraform apply` for the VPS, re-flash the Pi, boot it with cloud-init, run the Ansible playbooks, install k3s with your documented command.
- **When something breaks,** do not fix it silently. Write down what broke, why, and where the fix belongs: into the repo or the runbook, so that the next rebuild runs clean. A fix that exists only in your terminal does not count.
- **Check each layer** before building on it: `ssh` works with your key, `ufw` rules are as designed, `kubectl get nodes` shows Ready, the right k3s version, the storage class exists.
- **Pitfalls:** impatience (waiting a minute saves an hour of confusion); manual changes "just to get going" that are never written back.

**Write down:** the elapsed time to a working k3s node, and the first three things that did not go as planned.

## Session 3: Rebuild part 2 (Exercise 3)

- **Argo CD bootstrap:** install Argo CD, apply the root application, and watch it create the others. The sync order matters (CRDs before resources that use them, ingress and certificates before apps that need TLS); check that your sync waves or the app-of-apps structure handle this, and fix the ordering in Git if not.
- **Secrets:** supply the decryption key by the documented route. Never commit the key; this is the step that most often exposes a gap.
- **Observability:** Prometheus, Grafana, Loki, Tempo, your rules and dashboards come from Git. Check that the SLO recording rules (week 22) and alerts exist after the sync, without clicking.
- **Data and app:** restore PostgreSQL from the off-Pi backup, then start the app and verify with your definition of done.
- **Stop the stopwatch** when the definition of done is met, and record the total time and the time per phase.
- **Compare the total with your RTO** from week 25: was the RTO realistic?

**Write down:** total rebuild time, time per phase, and the list of everything that broke.

## Session 4: Re-measure (Exercise 4)

- **DORA metrics:** recompute the four metrics with the same method as `docs/baseline.md` from week 1: deployment frequency, lead time for changes, change failure rate and time to restore. Use the same service, the same data source and, where you can, the same query. Place before and after side by side, and be honest about sample size and data gaps. Time to restore can now also use your game day and rebuild numbers.
- **Interpret carefully:** the lab has few real users and a different release pattern from work. The numbers show what you changed in your own way of working, not a ranking. Note which improvements are real (for example lead time down because deployment is automated by Argo CD) and which are artefacts of the lab.
- **SLO and budget review:** how much of the budget was spent in the last 30 days, including your experiments? Did the SLO match what you actually care about? Did the burn-rate alerts fire usefully, and did any page for nothing? Change the target or the SLI if the evidence says so, and write down why.
- **Toil:** compare the toil log of week 1 with now: minutes per week saved.

**Write down:** the before/after DORA table and one decision you take about the SLO.

## Session 5 (weekend): Final review, cheat sheet, next steps, portfolio (Exercises 5 and 6)

### Postmortem-style review of the rebuild

Write the review of the rebuild as a blameless postmortem, using the template from week 23. Treat the rebuild like an incident that you chose to run:

- **Summary** and **impact** (total time, compared with the RTO).
- **Timeline** from your stopwatch notes.
- **Contributing factors** for each thing that broke: missing documentation, ordering, hidden manual state, version drift, secrets.
- **What went well, what went badly, where you got lucky.**
- **Action items** as issues with owners and dates: the bootstrap gaps, the runbook corrections, automation to shorten the time. Close what you can this week.

### Cheat sheet

Update your cheat sheet (the one you have grown through the weeks) with the commands you now use without looking: `kubectl` debugging, `helm` and Argo CD basics, Terraform workflow, Ansible runs, PromQL patterns (rate, histogram_quantile, the burn-rate and `predict_linear` forms), `restic`, `tc`, `stress-ng`, `sysctl`. One page that you would give to a colleague.

### What I would do next

Write a short, specific plan:

- **Certifications:** CKA or CKAD for Kubernetes depth, AZ-400 (DevOps Engineer Expert) because you work with Azure DevOps, LFCS for Linux. Check each exam's current curriculum on the vendor's site before you choose; pick the one that matches the job you want.
- **Apply at work:** pick one thing from this repo that would help your team (for example a runbook for the pipeline agents, an SLO for one internal app, or a postmortem habit) and propose it with the numbers you collected.
- **Platform engineering:** golden-path templates (a standard pipeline, a standard service skeleton, a standard dashboard) so that other teams get the good defaults without doing the work you did.
- **AI-assisted ops:** where an assistant helps (explaining logs, drafting runbooks and postmortems, writing queries) and where you must verify and keep control (anything that changes systems, anything involving secrets). Keep the human decisions with the human.

### Portfolio README

Make the `devops-platform-lab` repo readable to a stranger: what it is, an architecture diagram or list, how to rebuild it (link to `runbooks/rebuild.md`), what you measured (rebuild time, DORA before and after, SLO), and links to the postmortems and write-ups. Do not include secrets, internal host names or anything from your employer's systems.

### Where to go next

- Run what you built for a few more months and keep the ops journal; the trends are more valuable than a single measurement.
- Choose one deep topic: Kubernetes (CKA), cloud platform engineering, observability at scale, or Linux performance and kernel work.
- Contribute: file an issue or fix documentation in one of the open-source projects you used.
- Teach: give a short talk or write a post about the rebuild. Explaining it shows where your understanding is thin.
- Revisit the capstone every six months: a rebuild that keeps working is a habit, not an event.

## Deliverable

The `devops-platform-lab` rebuilt from zero with a measured rebuild time, a before/after DORA comparison against `docs/baseline.md`, and a final review document (the postmortem-style review, the SLO review and the next-steps plan), plus the portfolio README.

## What you should be able to explain at the end of the week

- The full sequence from bare hardware to a working, observed application, and where each piece of state lives (Git, backups, key store).
- How long the rebuild took, what broke, and what you changed so that the next one is faster.
- How your DORA metrics and toil changed since week 1, and which changes are real.
- What you would do differently, and what you plan to learn next.

Now go back to the [final self-check in the README](../../README.md#final-self-check-what-i-can-do-after-26-weeks) and tick what you can honestly do. For anything you cannot tick, the notes and exercises of the matching week are where to return to.

---

[Overview](../../README.md) | [My notes](week-26-notes.md) | [Exercises](week-26-exercises.md) | [← Week 25](../week-25/week-25-chaos-backups-and-capacity.md)
