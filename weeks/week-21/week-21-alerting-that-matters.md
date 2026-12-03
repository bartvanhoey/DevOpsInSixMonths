[← Week 20](../week-20/week-20-logs-with-loki.md) | [Overview](../../README.md) | [My notes](week-21-notes.md) | [Exercises](week-21-exercises.md) | [Week 22 →](../week-22/week-22-slis-slos-and-error-budgets.md)

# Week 21 - Alerting that matters

*Phase 4: Observability (Weeks 17-21)*

- [ ] **Done**

**Goal:** Build a small set of alerts that fire on symptoms users feel, route them sensibly, and test that they work, each with a runbook.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-21-exercises.md](week-21-exercises.md); your results and write-ups go in [week-21-notes.md](week-21-notes.md).

**Reading:**

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): the chapters on [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) and on [Practical Alerting](https://sre.google/sre-book/practical-alerting/).
- *[The Site Reliability Workbook](https://sre.google/workbook/table-of-contents/)* (Google, free online): the chapter on [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) (a preview for week 22).
- The Prometheus documentation: [Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/), [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/), and the [unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) page.
- Rob Ewaschuk's essay "My Philosophy on Alerting" ([Google Doc](https://docs.google.com/document/d/199PqyG3UsyXlwieHaqbGiWVa8eMWi8zzAn0YfcApr8Q/edit)).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Alerting philosophy: symptoms, pages, tickets | 1 h | 1 |
| 2 | PrometheusRule, `for:`, the minimum alert set | 2 h | 2 |
| 3 | Alertmanager: routing, grouping, inhibition, receivers | 1.5-2 h | 3 |
| 4 | Testing alerts: promtool and amtool | 1 h | 4 |
| 5 (weekend) | Runbooks, a real fire drill, Phase 4 self-check | 1.5-2 h | 5 + deliverable |

## Session 1: Alerting philosophy (Exercise 1)

- **Alert on symptoms, not causes.** Page when users are affected (error rate, latency, the app is unreachable). High CPU is a cause, and often harmless. Causes belong on dashboards (week 18).
- **Three outputs for a signal:**
  - **Page** (wake someone): urgent, user-visible, needs a human now, and there is something to do.
  - **Ticket:** needs action, but not tonight (disk will fill in 3 days, certificate in 14 days).
  - **Dashboard only:** interesting, not actionable.
- **Every alert needs:** a clear name, the impact, a link to a runbook and one first action. If the answer to "what do I do now?" is "nothing", delete the alert.
- **Alert fatigue:** too many alerts and people stop reading them. Review every alert that fired: was it actionable? If not, fix the alert, not the habit.
- **Flapping:** an alert that goes on and off hurts trust. Use `for:` to require the condition to hold, and rate windows that smooth spikes.
- **Your situation:** one person, one Pi. A page at 03:00 for a lab is rarely right; decide which alerts notify immediately and which are daily summaries.

**Write down:** your classification of ten candidate signals into page, ticket or dashboard, with one reason each.

## Session 2: PrometheusRule and the minimum set (Exercise 2)

- **PrometheusRule** is the operator's resource for rule groups (alerts and the recording rules from week 17). Keep it in Git, applied by Argo CD. Check the label the operator selects on (see the chart's `ruleSelector` behaviour).
- **Anatomy:** `alert` name, `expr`, `for:` (how long the expression must stay true), `labels` (like `severity`), `annotations` (summary, description, `runbook_url`).
- **A minimum alert set for the lab** (adapt metric names to your own, and look them up in Prometheus):
  - **App down or erroring:** `up{job="blazor-app"} == 0` or the 5xx ratio above a threshold for several minutes, plus `absent(up{job="blazor-app"})` for "no data at all".
  - **High latency:** p95 from the duration histogram above your target for 10 minutes.
  - **Node disk filling, predicted:** `predict_linear(node_filesystem_avail_bytes{mountpoint="/var/lib/rancher"}[6h], 24*3600) < 0`. It warns before the disk is full, which a fixed threshold cannot do.
  - **Certificate expiring:** if you use cert-manager, its certificate expiry metrics (check the exact name in your Prometheus) compared with `time()` plus 14 days. Otherwise probe it with the blackbox exporter.
  - **Backup failed:** the backup job's last success older than 26 hours or a failed Job from kube-state-metrics. Your backup tooling decides the metric; for a script, write a success timestamp metric and alert on its age.
  - **Deployment stuck:** `kube_deployment_status_replicas_available` below `kube_deployment_spec_replicas` for 15 minutes.
- **Also useful:** `kube_pod_container_status_restarts_total` increasing (crash loops), as a ticket.
- **Labels:** give each alert a `severity` (`page`, `ticket`) so routing is a label match, not a name list.
- **Pitfalls:** an expression that returns nothing when the metric disappears never fires (that is what `absent()` is for); thresholds without a `for:`; alerts on metrics with high-cardinality labels that create a separate alert per series.

**Write down:** the expression and the `for:` of each alert, and what makes it actionable.

## Session 3: Alertmanager (Exercise 3)

- **Role:** Prometheus evaluates rules and sends firing alerts to Alertmanager. Alertmanager deduplicates, groups, routes, silences and sends notifications. It does not evaluate expressions.
- **Routing tree:** a default route with child routes matched by labels (for example `severity="page"`). Settings: `group_by`, `group_wait`, `group_interval`, `repeat_interval`.
- **Grouping:** ten pods failing at once should be one notification. Choose `group_by` labels such as `alertname` and `namespace`.
- **Inhibition:** if the node is down, suppress the alerts about everything on that node. An inhibit rule pairs a source alert with a target alert and the labels that must be equal.
- **Silences:** temporary mutes, for maintenance. Always with an end time and a comment. Prefer a silence to deleting an alert during a deploy.
- **Receivers:** email, a chat (many have built-in support) or a generic webhook that you point at a chat bot, for example a Telegram-style one. The webhook URL or token is a secret: keep it in a Kubernetes Secret and reference it as the chart documents, never in Git.
- **Watchdog (dead man's switch):** an alert that always fires. If the notification stops arriving at an external receiver, the alerting pipeline itself is broken. kube-prometheus-stack ships a `Watchdog` alert; route it to something that complains when it goes quiet (an external heartbeat service, or at least a daily check).
- **Pi footprint warning:** Alertmanager is small, but an alerting pipeline running only on the Pi dies with the Pi. Know that limitation and use the external heartbeat to cover it.

**Write down:** your routing tree in a few lines of words, and what is inhibited by what.

## Session 4: Testing alerts (Exercise 4)

- **promtool unit tests:** `promtool check rules rules.yml` validates syntax. `promtool test rules test.yml` feeds synthetic time series and asserts which alerts fire at which time. This catches wrong expressions and `for:` mistakes without waiting for a real outage.
- **A test file has:** `rule_files`, an `evaluation_interval`, and `tests` with `input_series` (a series name and a values expression), then `alert_rule_test` entries (`eval_time`, `alertname`, `exp_alerts` with expected labels and annotations).
- **amtool:** `amtool check-config` validates the Alertmanager configuration. `amtool config routes test` shows which receiver a given label set would reach. `amtool alert add` injects a test alert, and `amtool silence` manages silences. Point it at Alertmanager with its address flag (see `amtool --help`).
- **In CI:** run `promtool check rules` and `promtool test rules` in the Azure DevOps pipeline for the lab repo so a broken rule never reaches Argo CD.
- **Pitfall:** PrometheusRule is a Kubernetes wrapper. Extract the `spec.groups` part into a plain rules file for promtool (for example with `yq`).

**Write down:** the command that runs your rule tests and what a failing test prints.

## Session 5 (weekend): Runbooks, fire drill and Phase 4 check (Exercise 5)

- **Runbook page** per alert in `runbooks/` (the folder from week 1): what the alert means, user impact, how to confirm (a query or dashboard link by name), the first three things to try, how to escalate, and when it is safe to close. Put its path in the alert's `runbook_url`.
- **Fire drill:** break something on purpose (scale the app to zero, fill a test file system, block the database) and follow your own runbook. Time how long from the failure to the notification.
- **Intro to burn-rate alerts:** instead of a fixed error threshold, alert on how fast you spend the error budget. A multi-window version pairs a long window and a short one (for example 1 h and 5 min) so that it fires quickly yet stops quickly after recovery. For a 99.9% SLO a burn rate of 14.4 over 1 h means 2% of a 30-day budget gone in an hour. The full treatment comes in week 22.
- **Alert review:** schedule a monthly 30-minute review of every alert that fired.

**Phase 4 self-check:** you should be able to tick all of these.

- [ ] Prometheus data lives on the SSD and I can explain the rollback.
- [ ] I can write a PromQL query for rate, error ratio and a percentile.
- [ ] Dashboards for the app (RED) and the node (USE) load from Git.
- [ ] The app emits traces and metrics through a Collector, and I can open one end-to-end trace.
- [ ] Logs from the app and the node are searchable and link to traces.
- [ ] I have five alerts with runbooks, routing and a tested notification.
- [ ] I know what the whole observability stack costs in RAM and disk on the Pi.
- [ ] I can explain why I alert on symptoms and not causes.

## Deliverable

Five alerts, each with a runbook page in `runbooks/`, all managed through Argo CD. One was fired on purpose and the notification was received. The Phase 4 self-check ticked.

## What you should be able to explain at the end of the week

- Why symptoms and not causes, and the difference between a page, a ticket and a dashboard.
- How Prometheus rules, Alertmanager routing, grouping, inhibition and silences fit together.
- Why `for:` exists, and what flapping is.
- How you test an alert before it matters.
- What a Watchdog alert protects you from.

---

[← Week 20](../week-20/week-20-logs-with-loki.md) | [Overview](../../README.md) | [My notes](week-21-notes.md) | [Exercises](week-21-exercises.md) | [Week 22 →](../week-22/week-22-slis-slos-and-error-budgets.md)
