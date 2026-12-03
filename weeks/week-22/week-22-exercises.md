[← Week 22 - SLIs, SLOs and error budgets](week-22-slis-slos-and-error-budgets.md) | [My notes](week-22-notes.md)

# Week 22 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for SRE work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-22-slis-slos-and-error-budgets.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Choose SLIs for the main app | 1 |
| 2 | The nines arithmetic | 1 |
| 3 | Recording rules for the SLI | 2 |
| 4 | Burn-rate alerts | 3 |
| 5 | Budget dashboard and policy | 4 |
| 6 | SLO document and review | 5 |

## Exercise 1: Choose SLIs for the main app

**Task:**

1. Open Prometheus (or Grafana Explore) and list the request metrics your Blazor app exposes. Note the metric names, the label names and the histogram buckets.
2. Define an availability SLI and a latency SLI in one sentence each, as "good events / valid events". State what is excluded from valid events (for example health checks).
3. Write a first version of both as PromQL expressions and run them over the last hour.

```bash
# Replace the URL with your Prometheus address (port-forward or ingress)
curl -s 'http://localhost:9090/api/v1/label/__name__/values' | jq -r '.data[]' | grep -i http
```

**Done when:**

- Your notes contain the metric and label names you found, two SLI definitions and two working queries with their current values.
- You can say whether the SLI is measured in the app or at the ingress, and why.

**Hints:**

- `kubectl -n <ns> port-forward svc/<prometheus-service> 9090:9090` gives you a local address.
- The latency threshold must match a histogram bucket boundary (`le` label).
- If your app has no traffic, generate some with a small loop of `curl` calls.

**Stretch:** compute the same availability SLI from the ingress controller's metrics and compare the two numbers.

## Exercise 2: The nines arithmetic

**Task:**

1. For targets 99%, 99.9%, 99.95% and 99.99% calculate the budget in minutes for a 30-day and a 28-day window.
2. For your app's real request volume per 30 days, calculate how many bad requests each target allows.
3. Check your answers with `bc` or a short script.

```bash
# budget in minutes: (1 - slo) * days * 24 * 60
for slo in 0.99 0.999 0.9995 0.9999; do
  echo "$slo: $(echo "(1 - $slo) * 30 * 24 * 60" | bc -l) min / 30 d"
done
```

**Done when:**

- A table in your notes shows the budget in minutes (30 d and 28 d) and in bad requests for all four targets.
- 99.9% over 30 days reads 43.2 minutes.

**Hints:**

- Request volume: `sum(increase(<request count metric>[30d]))`, or a shorter window scaled up if your retention is short.

**Stretch:** explain in two sentences why a 99.99% SLO is a poor choice for an app with 5 requests per minute.

## Exercise 3: Recording rules for the SLI

**Task:**

1. Write a rule file with recording rules for the availability SLI (error ratio) over 5m, 30m, 1h, 6h and the SLO window.
2. Add a recording rule for the latency SLI (share of requests slower than your threshold) over at least 5m and 1h.
3. Validate the file with `promtool`, load it into your Prometheus through your normal GitOps path (rule file or `PrometheusRule`), and check that the new series exist.

```bash
promtool check rules observability/rules/slo-blazor-app.yaml
```

**Done when:**

- `promtool check rules` reports the file as valid.
- Queries for each recorded series return values in Prometheus.
- The rules are committed to the lab repo and applied by Argo CD or your usual path, not by hand.

**Hints:**

- `promtool` ships with the Prometheus release archive; you can also run it from the Prometheus container image (check which image you use).
- Build longer windows with `rate()` directly on the counter, not as an average of the short recorded ratios.
- Check the rule evaluation health under Status, Rules in the Prometheus UI.

**Stretch:** install Sloth or Pyrra in a scratch namespace (or just read its docs), write the same SLO in its format, and diff the generated rules against yours.

## Exercise 4: Burn-rate alerts

**Task:**

1. Derive the burn-rate factors for your window yourself: spending 2% of the budget in 1 h, 5% in 6 h and 10% in 3 days. Show the formula in your notes.
2. Write three multi-window alerts: 1 h and 5 m (page), 6 h and 30 m (page), 3 d and 6 h (ticket). Each has `severity`, a summary and a `runbook_url` annotation pointing at a runbook file in the repo.
3. Test one alert: temporarily make the app return errors (for example a deliberately failing endpoint or a temporary bad config in a branch), or lower the threshold for the test, and watch it go pending, then firing, then resolve.

**Done when:**

- The three alerts exist in Git and `promtool check rules` passes.
- You saw one alert fire and resolve in Prometheus or Alertmanager, and you noted the time it took to fire.
- You can explain why the short window makes the alert resolve quickly.

**Hints:**

- With a 99.9% SLO the 1 h alert threshold is `14.4 * 0.001 = 0.0144` error ratio.
- Use `for:` sparingly with burn-rate alerts; the short window already filters noise.
- Revert any test change after the exercise, and note it in the ops journal.

**Stretch:** add a minimum-traffic condition so that one failed request at 3 a.m. cannot page you.

## Exercise 5: Budget dashboard and policy

**Task:**

1. Build a Grafana dashboard with: SLI versus target, budget remaining (percent), burn rate over 1 h and 6 h, and bad events in the window.
2. Export the dashboard as JSON into the repo and make sure it is provisioned the same way as your other dashboards (week 18).
3. Write `docs/error-budget-policy.md`: at least three budget levels and what changes at each, who can grant an exception, and the postmortem trigger.

**Done when:**

- The dashboard loads from Git after you delete and reprovision it (or after a Grafana pod restart).
- The budget-remaining panel matches a manual calculation from Exercise 2 for the same window.
- The policy is short enough to read in two minutes.

**Hints:**

- Budget remaining: `1 - (sli:http_errors:ratio_rate30d / 0.001)` for a 99.9% SLO. Clamp or annotate values below zero.
- Keep the SLO target as a dashboard variable or a constant in one place, so changing it is a one-line change.

**Stretch:** add a panel with a linear projection of when the budget would reach zero at the current pace, using `predict_linear` over the burn rate.

## Exercise 6: SLO document and review

**Task:**

1. Write `docs/slo-blazor-app.md` with: service description and users, SLIs and their definitions, targets, window, exclusions, data sources, alerts with runbook links, the budget policy (link) and an owner and review date.
2. Add a section "What this does not cover" (for example the interactive SignalR part of Blazor).
3. Have someone else read it and write down their questions. Fix the document, not just the answers.
4. Tick the **Done** box in the week file, add an entry to the ops journal and push the repo.

**Done when:**

- The document is complete and a reader who was not involved can state the SLO and what happens when the budget runs out.
- At least two review questions led to a change in the text.

**Hints:**

- Pick a target you currently meet. You can tighten it after a month of data.
- Link the document from `docs/baseline.md`.

**Stretch:** write the one-page "SLO negotiation" summary you would take to the app's users: the proposed target, what it costs in budget minutes, and what you will stop doing if the budget is spent.
