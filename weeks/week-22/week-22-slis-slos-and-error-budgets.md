[Overview](../../README.md) | [My notes](week-22-notes.md) | [Exercises](week-22-exercises.md) | [← Week 21](../week-21/week-21-alerting-that-matters.md) | [Week 23 →](../week-23/week-23-incident-response-and-postmortems.md)

# Week 22 - SLIs, SLOs and error budgets

*Phase 5: SRE practice (Weeks 22-26)*

- [ ] **Done**

**Goal:** Define "reliable enough" for one service in numbers, measure it from the metrics you already collect, and alert on how fast the error budget burns.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-22-exercises.md](week-22-exercises.md); your results and write-ups go in [week-22-notes.md](week-22-notes.md).

**Reading:**

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): the chapters on [Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) and on [Embracing Risk](https://sre.google/sre-book/embracing-risk/) (you read the latter in week 1; read it again with your lab in mind).
- *[The Site Reliability Workbook](https://sre.google/workbook/table-of-contents/)* (Google, free online): the chapters [Implementing SLOs](https://sre.google/workbook/implementing-slos/) and [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/). The second one contains the multi-window, multi-burn-rate approach used this week.
- The Prometheus documentation: [recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) and [alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | SLIs, SLOs, SLAs and the nines arithmetic | 1.5 h | 1 + 2 |
| 2 | Measure the SLI: recording rules in PromQL | 1.5 h | 3 |
| 3 | Burn rate and multi-window alerts | 1.5 h | 4 |
| 4 | Dashboard and the error budget policy | 1 h | 5 |
| 5 (weekend) | SLO document, review and negotiation | 1.5-2 h | 6 + deliverable |

## Session 1: SLIs, SLOs, SLAs and the nines (Exercises 1 and 2)

- **SLI (service level indicator):** a measurement of how well the service behaves, expressed as a ratio of good events to valid events. Always between 0 and 1 (or 0% and 100%).
- **SLO (service level objective):** a target for an SLI over a window, for example "99.9% of requests are good over a rolling 30 days".
- **SLA (service level agreement):** an SLO with consequences (money, contract) towards a customer. Internal SLOs should be stricter than any external SLA, so you notice before you owe anything.
- **Choose SLIs from the user's point of view.** The two most useful for a web app:
  - **Availability:** good = requests that did not fail on the server side (for example not a 5xx); valid = all requests, excluding things that are not the service's fault (for example 4xx caused by clients, or health-check traffic).
  - **Latency:** good = requests served faster than a threshold (for example 500 ms); valid = all requests. Use a threshold and a percentage ("95% under 500 ms"), not an average.
- **Where the data comes from:** the request metrics of the app (ASP.NET Core metrics through OpenTelemetry, week 19) or the ingress controller's metrics. Measuring at the ingress is closer to the user; measuring in the app has richer labels. Pick one and write down why. Metric and label names depend on your exporter and version: look at your own `/metrics` or Prometheus before writing queries.
- **Blazor note:** a Blazor Server app keeps a SignalR connection open, so "request" metrics hide the interactive part. For this week measure the HTTP requests, and note in your SLO document that interactive latency is not covered.
- **The nines arithmetic.** Budget = (1 - SLO) x window. A 30-day window has 30 x 24 x 60 = 43,200 minutes.

| SLO | Error budget | Over 30 days |
| --- | --- | --- |
| 99% | 1% | 432 min = 7.2 h |
| 99.5% | 0.5% | 216 min = 3.6 h |
| 99.9% | 0.1% | 43.2 min |
| 99.95% | 0.05% | 21.6 min |
| 99.99% | 0.01% | 4.32 min |

- **Request-based vs time-based:** with a request-based SLI the budget is a number of bad requests (at 1,000,000 requests per 30 days and 99.9%, you may fail 1,000). Downtime minutes are only a rough translation. A lab app with 5 requests per minute is a statistical problem: a single failure moves the ratio a lot. Note that in your document.
- **Window:** a rolling window (28 or 30 days) is what you alert on; a calendar window is easier to report. 28 days always contains four whole weeks, which avoids weekly-pattern effects.
- **100% is the wrong target.** It is unreachable, it costs more than it earns, and your users' own network is less reliable anyway. Pick the lowest target users would not notice.
- **Pitfalls:** SLIs from the server's view only (the load balancer is down, so no requests arrive, so the ratio looks perfect); averages that hide the tail; counting health-check traffic as valid events.

**Write down:** your chosen SLIs with the exact good and valid event definitions, and the budget in minutes and in requests per window for your target.

## Session 2: Recording rules for the SLI (Exercise 3)

- **Why recording rules:** a ratio over 30 days computed on demand is slow and heavy, especially on a Pi. Record the ratio over short windows once per evaluation, and build longer windows from them.
- **Pattern** (replace metric and label names with what your app really exposes):

```yaml
groups:
  - name: sli-blazor-app
    rules:
      - record: sli:http_errors:ratio_rate5m
        expr: |
          sum(rate(http_server_request_duration_seconds_count{job="blazor-app",http_response_status_code=~"5.."}[5m]))
          /
          sum(rate(http_server_request_duration_seconds_count{job="blazor-app"}[5m]))
```

- **Naming:** the Prometheus convention is `level:metric:operations`. Keep names consistent across windows (`...ratio_rate5m`, `...ratio_rate30m`, `...ratio_rate1h`, `...ratio_rate6h`, `...ratio_rate30d`).
- **Empty results:** when there is no traffic, the division returns nothing, not zero. Decide what "no data" means for your SLO and write it down (a separate alert on missing traffic is usual).
- **Latency SLI from a histogram:** good events are the requests in the bucket whose upper bound `le` equals your threshold. The threshold must be one of the configured bucket boundaries, otherwise you cannot compute it exactly. Check the bucket boundaries your OpenTelemetry setup uses.
- **Retention:** a 30-day range query needs at least 30 days of retention in Prometheus. If your retention is shorter, either raise it (mind the SSD size) or use a shorter window while you learn.
- **Pitfalls:** `rate()` on counters that reset is fine, but `rate()` with a range shorter than about four scrape intervals gives noisy or empty results; mixing `job` labels so the numerator and denominator cover different series.
- **Overview of generators:** **Sloth** and **Pyrra** take a small SLO definition (target, window, SLI queries) and generate the recording and alerting rules for you, and Pyrra adds a UI. They are worth a look once you understand the rules. This week you write the rules by hand, so that you can read what the tools generate. Check each project's documentation for the current format.

**Write down:** the exact numerator and denominator queries, and what your result is for the last 24 hours.

## Session 3: Burn rate and multi-window alerts (Exercise 4)

- **Burn rate** is how fast you consume the budget relative to the allowed pace. Burn rate 1 means: at this pace the budget is exactly used up at the end of the window. Formula: burn rate = error ratio / (1 - SLO). With a 99.9% SLO, an error ratio of 1% is a burn rate of 10.
- **Why not alert on "SLI below SLO"?** By the time the 30-day ratio dips below target, the budget is already gone. Alerting on burn rate warns you while there is something left to protect.
- **Derive the thresholds** (30-day window = 720 hours). The fraction of budget consumed in a time T at burn rate B is B x T / 720. So B = fraction x 720 / T.

| Budget to spend | In | Burn rate | Reaction |
| --- | --- | --- | --- |
| 2% | 1 h | 0.02 x 720 / 1 = 14.4 | Page |
| 5% | 6 h | 0.05 x 720 / 6 = 6 | Page |
| 10% | 3 days (72 h) | 0.10 x 720 / 72 = 1 | Ticket |

- **Multi-window:** an alert on only a long window keeps firing long after the problem is fixed (the long window still contains the bad period). Add a short window (about 1/12 of the long one) that must also exceed the threshold: the alert fires only if the burn is both significant and still happening. The usual pairs are 1 h with 5 m, 6 h with 30 m, and 3 d with 6 h.
- **Example for a 99.9% SLO:**

```yaml
- alert: ErrorBudgetBurnFast
  expr: |
    sli:http_errors:ratio_rate1h > (14.4 * 0.001)
    and
    sli:http_errors:ratio_rate5m > (14.4 * 0.001)
  labels:
    severity: page
  annotations:
    summary: "Burning the 30-day error budget at 14.4x"
    runbook_url: "<link to your runbook in the repo>"
```

- **Check your own numbers:** at 14.4x, the whole 30-day budget lasts 720 / 14.4 = 50 hours. At 6x it lasts 120 hours (5 days). At 1x it lasts 30 days.
- **Low-traffic caveat:** with very few requests, one failed request in 5 minutes can exceed the threshold. Add a minimum traffic condition to the alert, or accept the noise and tune it. Write down which you chose.
- **Where the rules live:** in Git, in the same place as your week 21 alerts (plain rule files or a `PrometheusRule` resource, depending on how you installed Prometheus). Link each alert to a runbook, as in week 21.

**Write down:** the table of thresholds you derived for your own SLO and window, and which alerts page and which create a ticket.

## Session 4: Dashboard and error budget policy (Exercise 5)

- **Budget remaining** (fraction) for a 30-day window: `1 - (error ratio over 30 days / (1 - SLO))`. With a 99.9% SLO and 0.04% errors over 30 days you have spent 40% and have 60% left. Show it as a gauge or stat panel, plus a graph of the burn rate over time.
- **Grafana panels to build:** the SLI over the window versus the target line, the budget remaining, the current 1 h and 6 h burn rates, and the number of bad events in the window. Put the dashboard as JSON in Git (provisioned, as in week 18).
- **Error budget policy:** a short written agreement of what happens at certain budget levels. Without it the budget is only a number. Example for a small team:
  - Budget above 50%: normal feature work and normal release pace.
  - Budget below 25%: only changes that improve reliability, plus urgent fixes; reviews get stricter.
  - Budget exhausted: feature releases stop until the SLI is back within target; the team works on the causes of the burn.
  - One incident that burns more than 20% of a window's budget gets a postmortem (week 23).
- **The budget is a decision tool.** A healthy budget is permission to take risk (deploy more often, run experiments such as those in week 25). An overspent budget is a reason to slow down. Both are fine; being always at 100% means you are probably too careful or the SLO is too loose.
- **Pitfalls:** a policy nobody agreed to is ignored; a policy that stops the business for any small dip gets overridden. Include who may grant an exception.

**Write down:** your budget policy in five lines, and the current budget remaining.

## Session 5 (weekend): SLO document and review (Exercise 6)

- **Write the SLO document** for the main app in `docs/slo-blazor-app.md`: service description, users, SLIs (with definitions), SLO targets, window, what is excluded, where the data comes from, the alerts and their runbooks, the error budget policy, owners and a review date.
- **Negotiating SLOs:** ask the users or product owner what hurts: slow pages, errors on save, an outage at the start of the work day? Show them the cost of each extra nine in budget minutes. Start with a target you currently meet, observe for a few weeks, then tighten or loosen it. An SLO is revisited, not set once.
- **Internal vs external:** this SLO is internal. If you ever had an SLA, it would be looser than this SLO.
- **Review:** the first monthly review asks: did we meet it? Was the budget used well? Did the SLI measure what users feel? Are the alerts useful?
- Ask a colleague who is not part of the lab to read the document and say what is unclear.

## Deliverable

An SLO document for the main app (SLIs, targets, window, budget policy), the recording rules and burn-rate alerts in Git with runbook links, and a Grafana dashboard (in Git) that shows the budget remaining.

## What you should be able to explain at the end of the week

- The difference between SLI, SLO and SLA, and what "good events / valid events" means.
- How to calculate the error budget for a given target and window, for example 99.9% over 30 days is 43.2 minutes.
- Why alerting on burn rate beats alerting on a threshold, and where 14.4 and 6 come from.
- What the error budget policy says happens when the budget is spent, and who decides exceptions.

---

[Overview](../../README.md) | [My notes](week-22-notes.md) | [Exercises](week-22-exercises.md) | [← Week 21](../week-21/week-21-alerting-that-matters.md) | [Week 23 →](../week-23/week-23-incident-response-and-postmortems.md)
