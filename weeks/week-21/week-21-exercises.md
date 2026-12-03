[← Week 21 - Alerting that matters](week-21-alerting-that-matters.md) | [My notes](week-21-notes.md)

# Week 21 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-21-alerting-that-matters.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Classify signals: page, ticket, dashboard | 1 |
| 2 | Five alerts as PrometheusRule | 2 |
| 3 | Alertmanager routing and a receiver | 3 |
| 4 | Test the rules and the routing | 4 |
| 5 | Runbooks, a fire drill and the Phase 4 check | 5 |

## Exercise 1: Classify signals: page, ticket, dashboard

**Task:**

1. List ten things that can go wrong with your app and the Pi (for example error rate high, latency high, disk filling, CPU at 90%, pod restarting, certificate expiring, backup failed, node down, memory low, deployment stuck).
2. Classify each as page, ticket or dashboard only, with one sentence on the user impact and the first action.
3. Choose five for implementation this week and justify why they are the right five.

**Done when:**

- `runbooks/README.md` contains the table with the classification.
- For every "page", the first action is concrete; if you cannot name one, it is not a page.

**Hints:**

- Ask for each: would I want to be woken up for this, and what would I do?
- CPU at 90% on its own is usually not a page.

**Stretch:** pick an alert you would have wanted last year and check whether your current rules would have caught it.

## Exercise 2: Five alerts as PrometheusRule

**Task:** Write a `PrometheusRule` in `observability/alerts/` for five alerts from the minimum set. Use your own metric names, looked up in Prometheus. Shape:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: lab-alerts
  namespace: monitoring
  labels:
    release: kube-prometheus-stack
spec:
  groups:
    - name: lab.rules
      rules:
        - alert: BlazorAppDown
          expr: up{job="blazor-app"} == 0
          for: 2m
          labels:
            severity: page
          annotations:
            summary: Blazor app target is down
            runbook_url: runbooks/blazor-app-down.md
        - alert: NodeDiskWillFill
          expr: predict_linear(node_filesystem_avail_bytes{mountpoint="/var/lib/rancher"}[6h], 24 * 3600) < 0
          for: 30m
          labels:
            severity: ticket
          annotations:
            summary: Disk predicted to fill within 24 hours
            runbook_url: runbooks/node-disk-filling.md
```

Pick five: app down or erroring, high latency, disk filling, certificate expiring, backup failed, deployment stuck. Apply with Argo CD and check Status, Rules and Alerts in Prometheus.

**Done when:**

- All five rules are listed under Status, Rules with state `inactive` or `firing`, and no evaluation errors.
- Each has `severity`, `summary` and `runbook_url`.
- You can explain the choice of every `for:` value.

**Hints:**

- The `release` label (or whichever the chart's `ruleSelector` uses) is needed for the operator to load the rule; check your Prometheus resource.
- Test expressions in the Prometheus UI first, then wrap them in a rule.
- Backup failed has no standard metric: decide how your backup reports success and alert on its age or on a failed Job.

**Stretch:** add `absent(up{job="blazor-app"})` so that vanishing metrics also page.

## Exercise 3: Alertmanager routing and a receiver

**Task:**

1. Configure Alertmanager (through the chart's values in Git) with a default receiver, a child route for `severity="page"`, `group_by: [alertname, namespace]`, and an inhibit rule (for example a node-down alert inhibiting the others on that node).
2. Add one real receiver: email or a webhook to a chat bot. The credentials or webhook URL go in a Kubernetes Secret, not in Git (check how the chart references an existing Secret).
3. Route the `Watchdog` alert to a separate receiver or heartbeat service that notices when it stops.
4. Check what the configuration says:

   ```bash
   kubectl get pods -n monitoring | grep alertmanager
   kubectl port-forward -n monitoring svc/<alertmanager-service> 9093:9093
   amtool config routes show --alertmanager.url=<local-alertmanager-address>
   ```

**Done when:**

- `amtool config routes show` prints your tree.
- Alertmanager has the Watchdog alert in its UI and it reaches its receiver.
- No secret is in Git (`git grep` for the token and the webhook value returns nothing).

**Hints:**

- Use the Alertmanager UI's Status page to see the loaded configuration; a syntax error keeps the old one running.
- `amtool check-config` on a local copy of the config catches mistakes before you apply.
- The `alertmanager.url` flag name may differ per version; see `amtool --help`.

**Stretch:** add a second receiver for `severity="ticket"` that sends a daily summary instead of an instant message.

## Exercise 4: Test the rules and the routing

**Task:**

1. Extract the rules into a plain file and validate and unit-test them.

   ```bash
   yq '.spec' observability/alerts/lab-alerts.yaml > /tmp/lab-rules.yml
   promtool check rules /tmp/lab-rules.yml
   promtool test rules observability/alerts/tests.yml
   ```

2. Write `tests.yml` with a test for two alerts: one that fires after its `for:` and one that must not fire (a short spike).

   ```yaml
   rule_files:
     - /tmp/lab-rules.yml
   evaluation_interval: 1m
   tests:
     - interval: 1m
       input_series:
         - series: 'up{job="blazor-app", instance="a"}'
           values: '1 1 0 0 0 0 0'
       alert_rule_test:
         - eval_time: 6m
           alertname: BlazorAppDown
           exp_alerts:
             - exp_labels:
                 severity: page
                 job: blazor-app
                 instance: a
   ```

3. Test the routing with `amtool config routes test` for a page label set and a ticket label set, and inject a test alert with `amtool alert add`.
4. Add the `promtool` steps to the Azure DevOps pipeline of the lab repo.

**Done when:**

- `promtool test rules` passes, and fails when you change `for:` or the threshold.
- The routing test sends a page label set to the page receiver.
- The pipeline fails on a deliberately broken rule.

**Hints:**

- `exp_labels` must include all labels the alert has after evaluation (series labels plus rule labels).
- `rule_files` paths are relative to the test file's location.
- Run promtool in the pipeline with a downloaded release binary or a container image that has it (check an arm64 variant only if the agent is on the Pi).

**Stretch:** write a test for the `predict_linear` disk alert with a falling series.

## Exercise 5: Runbooks, a fire drill and the Phase 4 check

**Task:**

1. For each of the five alerts write `runbooks/<alert-name>.md`: meaning, user impact, how to confirm, first three steps, escalation, how to close.
2. Run a fire drill on one alert: cause the failure on purpose.

   ```bash
   kubectl scale deploy/blazor-app -n blazor --replicas=0
   date
   ```

3. Note the time of failure, the time the alert became pending and firing, and the time of the notification. Restore the app and note the resolved notification.
4. Complete the Phase 4 self-check from the week file in your notes, and tick **Done** in the week file.

**Done when:**

- Five runbook pages exist and each alert's `runbook_url` points to its page.
- The notification arrived and you have the timeline (failure, firing, received, resolved).
- Following your own runbook brought the app back without extra knowledge.

**Hints:**

- Expect a delay of at least the `for:` duration plus `group_wait`. Decide if that delay is acceptable.
- If no notification arrives, follow the path: the alert is firing in Prometheus, then in Alertmanager, then matched to a receiver, then delivered.
- Rewrite any runbook step that you had to improvise.

**Stretch:** add a multi-window burn-rate alert for the app (long window 1 h and short window 5 min) as a draft; week 22 finishes it.
