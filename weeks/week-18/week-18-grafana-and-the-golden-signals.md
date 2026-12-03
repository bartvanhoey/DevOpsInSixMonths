[← Week 17](../week-17/week-17-metrics-with-prometheus.md) | [Overview](../../README.md) | [My notes](week-18-notes.md) | [Exercises](week-18-exercises.md) | [Week 19 →](../week-19/week-19-opentelemetry-for-dotnet.md)

# Week 18 - Grafana and the golden signals

*Phase 4: Observability (Weeks 17-21)*

- [ ] **Done**

**Goal:** Build dashboards that answer a question, keep them in Git so they load automatically, and know which signals to show for a service and for a machine.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-18-exercises.md](week-18-exercises.md); your results and write-ups go in [week-18-notes.md](week-18-notes.md).

**Reading:**

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): the chapter on [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) (the four golden signals).
- The Grafana documentation: [Dashboards](https://grafana.com/docs/grafana/latest/dashboards/) (panels, variables, annotations), [Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/), and the [best practices page](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/) on dashboard design.
- The Prometheus documentation on [histograms and summaries](https://prometheus.io/docs/practices/histograms/) (when to use which, and why you cannot average percentiles).
- Brendan Gregg's [USE method page](https://www.brendangregg.com/usemethod.html) (the same method as in week 3).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Golden signals, RED and USE, percentiles | 1 h | 1 |
| 2 | Grafana basics: data source, panels, variables | 1.5 h | 2 |
| 3 | Service dashboard (RED) | 1.5-2 h | 3 |
| 4 | Node dashboard (USE), the stock dashboards | 1 h | 4 |
| 5 (weekend) | Dashboards as code, deploy annotations, the guide note | 1.5-2 h | 5 + deliverable |

## Session 1: Golden signals, RED and USE (Exercise 1)

- **Four golden signals** (SRE book) for any user-facing system:
  - **Latency:** how long requests take, measured separately for successes and errors (a fast error is not a good latency).
  - **Traffic:** how much demand, for example requests per second.
  - **Errors:** the rate of failing requests, including wrong content with a 200.
  - **Saturation:** how full the system is, and how close to a limit.
- **RED** (Rate, Errors, Duration) is the practical subset for services: one row per service.
- **USE** (Utilization, Saturation, Errors) is for resources such as CPU, memory, disk and network. You practised it by hand in week 3; now you graph it.
- **Why percentiles:** an average hides the slow tail. Use p50, p95 and p99. A histogram metric lets Prometheus compute percentiles across instances; averaging per-instance percentiles is mathematically wrong. Bucket boundaries decide the accuracy, so pick buckets around your target latency.
- **Which signal when:** RED tells you users are hurting. USE tells you why a machine is. Start from the service, then drill down to resources.

**Write down:** for the Blazor app, which metric gives each of rate, errors and duration, and what the saturation signal would be.

## Session 2: Grafana basics (Exercise 2)

- **Where Grafana runs:** kube-prometheus-stack already deploys Grafana and a Prometheus data source. Reach it with `kubectl port-forward`. Take the admin password from the Secret the chart creates (find the name with `kubectl get secret -n monitoring`) and do not leave the default in Git.
- **Pi footprint warning:** Grafana is light, but heavy dashboards with long ranges and many panels hit Prometheus hard. Keep the default time range short (for example 6 h), and use a minimum refresh interval of 30 s or more.
- **Panels:** time series, stat, gauge, table, bar gauge, heatmap (for histogram buckets). Pick by the question: a trend is a time series, a current value is a stat.
- **Variables:** dashboard variables such as `namespace`, `pod` or `instance`, defined with a query like `label_values(...)`, make one dashboard serve every service. Use `$__rate_interval` as the range in `rate()` panels so that the window adapts to the scrape interval and zoom level.
- **Explore:** Grafana's Explore view is for ad-hoc queries; dashboards are for questions you ask repeatedly.
- **Pitfalls:**
  - A dashboard built by clicking in the UI is lost when the pod is recreated if it is not stored anywhere (Session 5).
  - Mixed units and unlabelled axes. Set the unit on every panel (seconds, bytes, percent 0-1).

**Write down:** three panel types you will use and the question each answers.

## Session 3: The service dashboard, RED (Exercise 3)

- **Design rule:** one dashboard answers one question. "Is the Blazor app healthy for its users right now?" is a good one. A wall of 40 graphs is not.
- **Layout:** top row of stat panels (request rate, error ratio, p95 latency), then time series for each, then detail rows (by route, by status code) below. Same time axis everywhere, thresholds drawn as lines.
- **Queries (adapt the metric and label names to what you found in week 17; look them up in Prometheus, do not guess):**
  - Rate: `sum(rate(<request counter>[$__rate_interval]))`.
  - Error ratio: the rate of 5xx requests divided by the rate of all requests.
  - Duration: `histogram_quantile(0.95, sum by (le) (rate(<duration histogram>_bucket[$__rate_interval])))`.
- **Division by zero:** when there is no traffic, an error ratio is empty (NaN). Show "No data" deliberately, or add `or vector(0)` where it makes sense, and know which you chose.
- **Exemplars (overview):** a histogram bucket can carry a sample trace id (an exemplar), so a latency spike links to one trace. Prometheus needs the exemplar storage feature turned on and the app must emit exemplars. You will meet traces in week 19; for now just know the idea.
- **After week 19:** the metric names change when the app moves to OpenTelemetry (for example `http.server.request.duration` becomes a Prometheus name that depends on the exporter's naming and unit translation; look it up in Prometheus). Plan to adapt the queries, which is why the queries should be written down.

**Write down:** the three queries of your RED row and the question the dashboard answers.

## Session 4: The node dashboard, USE (Exercise 4)

- **Start from stock:** the stack ships node and Kubernetes dashboards (for nodes, namespaces, pods and workloads). Browse them first and learn what they show before building your own.
- **Your own USE dashboard for the Pi:**
  - CPU utilization from `node_cpu_seconds_total` (idle mode inverted), saturation from the load average (`node_load1`) against the core count.
  - Memory utilization and saturation from `node_memory_MemAvailable_bytes` (and swap activity).
  - Disk: free space from `node_filesystem_avail_bytes`, busy time and I/O from the node_exporter disk metrics (look up the exact names in your Prometheus).
  - Network errors and drops (check the node_exporter network metrics).
  - Pi extras: temperature and throttling. Check which hwmon or thermal metrics your node_exporter exposes.
- **Pitfall:** utilization percentages without a limit line say little. Draw the capacity.

**Write down:** the Pi's normal CPU, memory and disk numbers in a quiet hour, as a baseline.

## Session 5 (weekend): Dashboards as code (Exercise 5)

- **Why:** reviewable, reproducible, restorable. A dashboard that exists only in a database is a pet.
- **The sidecar pattern:** the Grafana in kube-prometheus-stack runs a sidecar that watches ConfigMaps with a certain label (by default `grafana_dashboard` with value `"1"`; confirm in the chart values) and loads the JSON inside them. Put the ConfigMaps in Git and Argo CD applies them.
- **Workflow:** build in the UI, export the JSON (Share, Export; check "export for sharing externally" if you use variables for the data source), commit the JSON, delete the UI copy, confirm it reloads from Git. Strip volatile fields such as `id`, and keep a stable `uid`.
- **Provisioning on disk** is the non-Kubernetes variant (YAML provider files pointing at a folder of JSON). Same idea.
- **Grafonnet (overview):** generate dashboard JSON from code (Jsonnet). Worth it when you have dozens of similar dashboards; for one or two, plain JSON in Git is fine.
- **Annotations for deploys:** an annotation draws a vertical marker on graphs, so "latency rose right after the deploy" is visible. Grafana has an HTTP API for annotations; the pipeline can call it after a deploy, with a service account token stored as a secret variable, never in Git.
- **The note:** write `docs/how-to-read-dashboards.md`, one page: what each dashboard is for, what normal looks like, what to check when a panel goes red.
- **SLO preview:** a panel showing "error ratio over 30 days against the target" is the seed for week 22.

## Deliverable

A service dashboard (RED) and a node dashboard (USE) stored as JSON in Git, loaded automatically through ConfigMaps and Argo CD, plus a one-page "how to read this dashboard" note.

## What you should be able to explain at the end of the week

- The four golden signals, RED and USE, and when you use which.
- Why averages mislead and why histograms are needed for percentiles.
- What makes a dashboard good, and why one dashboard answers one question.
- How a dashboard in Git ends up in Grafana, and what happens when you delete it from the UI.

---

[← Week 17](../week-17/week-17-metrics-with-prometheus.md) | [Overview](../../README.md) | [My notes](week-18-notes.md) | [Exercises](week-18-exercises.md) | [Week 19 →](../week-19/week-19-opentelemetry-for-dotnet.md)
