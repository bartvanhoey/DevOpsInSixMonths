[← Week 19](../week-19/week-19-opentelemetry-for-dotnet.md) | [Overview](../../README.md) | [My notes](week-20-notes.md) | [Exercises](week-20-exercises.md) | [Week 21 →](../week-21/week-21-alerting-that-matters.md)

# Week 20 - Logs with Loki

*Phase 4: Observability (Weeks 17-21)*

- [ ] **Done**

**Goal:** Make application and node logs searchable in Grafana, and jump from a log line to its trace.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-20-exercises.md](week-20-exercises.md); your results and write-ups go in [week-20-notes.md](week-20-notes.md).

**Reading:**

- The Grafana Loki documentation: [Overview](https://grafana.com/docs/loki/latest/), [Labels](https://grafana.com/docs/loki/latest/get-started/labels/) (and the page on [label cardinality](https://grafana.com/docs/loki/latest/get-started/labels/cardinality/)), [LogQL](https://grafana.com/docs/loki/latest/query/), and the Helm installation guide for the monolithic (single binary) mode.
- The [Grafana Alloy documentation](https://grafana.com/docs/alloy/latest/): the Loki components for Kubernetes and journald.
- Serilog documentation: [ASP.NET Core integration](https://github.com/serilog/serilog-aspnetcore) and the [compact JSON formatter](https://github.com/serilog/serilog-formatting-compact). Alternatively Microsoft Learn: [logging in .NET](https://learn.microsoft.com/en-us/dotnet/core/extensions/logging) and the OpenTelemetry logging provider.
- *[Observability Engineering](https://www.oreilly.com/library/view/observability-engineering/9781492076438/)* (Majors, Fong-Jones, Miranda): the chapters on structured events.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Structured logging in the .NET app | 1.5 h | 1 |
| 2 | Loki model and LogQL | 1.5 h | 2 |
| 3 | Install Loki and the agent | 2 h | 3 |
| 4 | Node logs (journald), retention and storage | 1 h | 4 |
| 5 (weekend) | Log-to-trace jump, decision guide, the deliverable | 1.5-2 h | 5 + deliverable |

## Session 1: Structured logging (Exercise 1)

- **Why structured:** a log line as JSON with named fields (level, message template, trace id, request path) can be filtered and aggregated; free text can only be grepped.
- **In .NET, two good routes:**
  - **Serilog** with the compact JSON formatter writing to the console (stdout). Look up the current package names (Serilog for ASP.NET Core, the console sink, the compact formatter) and configure it in `Program.cs`.
  - **Microsoft.Extensions.Logging** with its built-in JSON console formatter, or the OpenTelemetry logging provider (week 19) sending OTLP logs through the Collector.
- **Pick one for the lab** and keep the other in mind. The simplest path in Kubernetes is JSON to stdout, collected by an agent from the node, with no log shipping code in the app.
- **Message templates:** log `"Order {OrderId} failed"` with parameters, not string interpolation, so the fields stay queryable.
- **Include the trace id** in every line (Serilog can enrich from the current `Activity`; with Microsoft.Extensions.Logging use the activity tracking options from week 19). This is what makes the log-to-trace jump possible.
- **Levels:** Information for normal events, Warning for recoverable surprises, Error for failures that need attention. Do not log at Debug in production by default.
- **Pitfalls:** logging personal data, tokens or full request bodies; multi-line stack traces that split into separate log lines (JSON avoids this).

**Write down:** one sample JSON log line from your app with its trace id.

## Session 2: The Loki model and LogQL (Exercise 2)

- **Idea:** Loki indexes only labels, not the log text. Cheap to run, and it fits the Pi, but queries scan chunks, so good labels and time ranges matter.
- **Labels must be low-cardinality.** `namespace`, `app`, `container`, `level` (a handful of values) are fine. A `trace_id`, user id, URL or IP as a label creates a stream per value and cripples Loki. Put that in the log line and filter at query time.
- **Stream selector:** `{namespace="blazor", app="blazor-app"}`. At least one label matcher is required.
- **Line filters:** `|= "text"`, `!= "text"`, `|~ "regex"`. They are fast; use them before parsers.
- **Parsers:** `| json`, `| logfmt`, `| pattern`, `| regexp` extract fields, which you can then filter on: `| json | level="Error"`. Field names depend on your formatter; look at one log line to see them.
- **Metric queries** turn logs into numbers: `rate({...} |= "error" [5m])`, `count_over_time({...} [1m])`, and `sum by (level) (count_over_time({...} | json [5m]))`.
- **Pitfalls:** long time ranges over many streams are slow and heavy; `|~` regex on a big range burns CPU.

**Write down:** three LogQL queries and the question each answers.

## Session 3: Install Loki and the agent (Exercise 3)

- **Loki:** deploy with the official Helm chart in the single binary (monolithic) mode with filesystem storage on the SSD, managed by Argo CD. Look up the current chart name and values, since the chart has changed a lot between versions. Disable what you do not need (caches, gateway replicas) for a one-node cluster.
- **Pi footprint warning:** Loki can use several hundred MB. Set requests and limits, set retention (below), and watch `kubectl top`. With Prometheus, Grafana, Tempo and Loki together, measure the whole namespace and compare with the node's 8 GB.
- **The agent:** Promtail was the classic agent, but Grafana has moved to Grafana Alloy as its recommended collector. Check the current Grafana documentation for which agent is recommended today and for the status of Promtail before you pick. The pattern is the same either way: run a DaemonSet that discovers pods, reads their logs on the node, attaches a few labels and pushes to Loki.
- **Alloy building blocks (names to look up in its docs):** `discovery.kubernetes`, `loki.source.kubernetes`, `loki.process`, `loki.write`. Keep labels to namespace, app/pod-owner, container.
- **Grafana data source:** provision the Loki data source from Git (like Tempo in week 19).
- **Test:** send a few requests to the app and see the lines in Explore within seconds.

**Write down:** the labels each stream has (`logcli` or Grafana's label browser) and the memory use of Loki and the agent.

## Session 4: Node logs, retention and storage (Exercise 4)

- **journald:** nodes log through systemd (week 2 of LinuxInSixMonths). The agent can read the journal and ship it with a label like `job="journald"` plus the unit name. This lets you see `k3s`, `sshd` and kernel messages next to the app, which is how you correlate "pod restarted" with "kernel OOM kill".
- **Pitfalls with journald:** the agent needs access to `/var/log/journal` (or `/run/log/journal`) on the host; if the journal is only in memory, logs vanish at reboot. Check `journalctl --disk-usage` and the journald storage setting.
- **Retention:** in Loki the compactor applies the retention period (for example 72 h to 7 d on a lab) and needs retention explicitly enabled; check the configuration reference for the current settings. Without retention, logs fill the SSD.
- **Sizing:** log volume per day times retention. Measure real volume for a day (`du` on Loki's data directory) before you pick a number. Rate-limit noisy sources.
- **Do not log your logs:** make sure the agent does not read its own output in a loop and does not collect the noisiest debug streams.

**Write down:** bytes of logs per day and the retention you chose.

## Session 5 (weekend): Correlation and the decision guide (Exercise 5)

- **Log to trace:** in Grafana's Loki data source configure a derived field: a regular expression that extracts the trace id from the line (or from a JSON field) and a link to the Tempo data source using that value. The log line then shows a button that opens the trace. Provision it in the data source YAML in Git.
- **Trace to logs:** the Tempo data source can link back to Loki, filtered by trace id or pod. Configure it if time allows.
- **Logs vs metrics vs traces:**
  - Metric: "how many, how fast, how often" and for alerting. Cheapest.
  - Trace: "where did this one request spend its time" across components.
  - Log: "what exactly happened and why", with detail. Most expensive per useful byte.
  - Start from a metric or alert, narrow with a trace, read the log for the detail.
- **Log-based alerts (overview):** Loki's ruler can evaluate LogQL metric queries and send alerts, for example error lines per minute above a limit. Prefer metrics for alerting; use log alerts for things only logs show (a specific error message). Week 21 covers alerting.
- **Write the guide:** `observability/logging.md` with the logging format, label rules, retention and the decision guide.

## Deliverable

App logs and node journald logs searchable in Grafana, with a log-to-trace jump demonstrated (screenshot), Loki on the SSD with retention set, and `observability/logging.md` in the lab repo.

## What you should be able to explain at the end of the week

- Why structured logs, and why the trace id belongs in every line.
- How Loki differs from a full-text index and why labels must be low-cardinality.
- Stream selectors, line filters, parsers and a metric query in LogQL.
- How the logs get from a pod and from journald into Loki.
- When to reach for a metric, a trace or a log.

---

[← Week 19](../week-19/week-19-opentelemetry-for-dotnet.md) | [Overview](../../README.md) | [My notes](week-20-notes.md) | [Exercises](week-20-exercises.md) | [Week 21 →](../week-21/week-21-alerting-that-matters.md)
