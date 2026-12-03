[← Week 20 - Logs with Loki](week-20-logs-with-loki.md) | [My notes](week-20-notes.md)

# Week 20 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-20-logs-with-loki.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Structured JSON logs with trace ids | 1 |
| 2 | LogQL on sample logs | 2 |
| 3 | Loki and the agent on k3s | 3 |
| 4 | Journald logs, retention and sizing | 4 |
| 5 | Log-to-trace jump and the decision guide | 5 |

## Exercise 1: Structured JSON logs with trace ids

**Task:**

1. Configure the app to write one JSON object per line to stdout (Serilog with the compact JSON formatter, or the built-in JSON console formatter). Look up the current package names and settings.
2. Make sure each line inside a request carries the trace id (Serilog enrichment from the current `Activity`, or `ActivityTrackingOptions`).
3. Log with message templates and one deliberate error with an exception.
4. Run the app and check a line:

   ```bash
   kubectl logs deploy/blazor-app -n blazor --tail=5 | jq .
   ```

**Done when:**

- `jq .` parses every line (no plain text lines among them).
- A request produces a line whose trace id equals the span's trace id from Tempo or the console exporter.
- The exception appears inside one JSON line, not as many lines.

**Hints:**

- If the trace id is empty, the log call happened outside an Activity (for example at startup).
- Startup logs written before the logger is configured may be plain text; that is fine but note it.

**Stretch:** redact one sensitive field (for example an email) at the logging layer and prove it with a test.

## Exercise 2: LogQL on sample logs

**Task:** Before the install is ready, or once it is, write and explain these queries in `observability/logging.md`, adapted to your labels and field names. Look at one real log line to see the field names your formatter uses.

```logql
{namespace="blazor", app="blazor-app"}
```

```logql
{namespace="blazor", app="blazor-app"} |= "error" | json | level="Error"
```

```logql
sum by (level) (count_over_time({namespace="blazor", app="blazor-app"} | json [5m]))
```

```logql
rate({namespace="blazor", app="blazor-app"} |= "error" [5m])
```

Write one extra query to find all lines for a given trace id.

**Done when:**

- Each query runs in Grafana Explore and returns data (cause an error to make the error queries return something).
- You can explain why `|= "error"` goes before `| json`.
- You can name what would go wrong if `trace_id` were a label.

**Hints:**

- Paste each query into Explore with the Loki data source selected.
- If `| json` produces `__error__` labels, some lines are not JSON; filter them out with `| __error__=""`.

**Stretch:** build a Grafana panel that graphs errors per minute from a LogQL metric query.

## Exercise 3: Loki and the agent on k3s

**Task:**

1. Deploy Loki in single-binary mode with filesystem storage on the SSD through Argo CD, with resource limits and retention set. Look up the current chart name and values.
2. Check which agent Grafana recommends today (Grafana Alloy or its predecessor) and deploy it as a DaemonSet that ships pod logs to Loki, labels limited to namespace, app and container.
3. Add Loki as a provisioned Grafana data source.
4. Send requests to the app and find the lines in Explore.

   ```bash
   kubectl top pods -n monitoring
   kubectl get pvc -n monitoring
   kubectl logs -n monitoring daemonset/<agent> | tail
   ```

**Done when:**

- Pod logs from at least the app namespace are searchable in Explore.
- Your notes list the label set of the app's stream and the memory use of Loki and the agent.
- The whole namespace's memory is known and fits comfortably in the Pi's 8 GB next to k3s and Argo CD.

**Hints:**

- No logs: check the agent's logs for push errors, the Loki service name, and RBAC for pod discovery.
- Loki ingestion errors about "too many outstanding requests" or rate limits point to defaults too small for a burst; read the message first.
- Check the images are available for arm64.

**Stretch:** drop health-check request lines at the agent so they do not fill the storage.

## Exercise 4: Journald logs, retention and sizing

**Task:**

1. Add journald collection to the agent (the journal needs to be mounted from the host). Label with `job="journald"` and keep the unit name as a label.
2. Query the k3s and sshd units in Explore.
3. Check the node side:

   ```bash
   journalctl --disk-usage
   journalctl -u k3s --since "10 min ago" | tail
   ```

4. Make sure retention is enabled in Loki (compactor), then measure how much data one day of logs takes and compute the disk for your retention.

   ```bash
   sudo du -sh /var/lib/rancher/k3s/storage/*loki* 2>/dev/null
   ```

**Done when:**

- `{job="journald"} |= "sshd"` shows login events, and a k3s unit query shows k3s messages.
- Retention is configured and your notes say how you verified it is active (compactor logs or configuration).
- The notes contain bytes per day and the chosen retention.

**Hints:**

- If journald logs are empty, check that the host journal directory is mounted into the agent, and that journald stores logs persistently (`Storage=persistent` in its config).
- The path of the local-path volume differs; use `kubectl get pvc` and `kubectl get pv -o yaml` to find the real directory.

**Stretch:** write a LogQL query that counts failed SSH logins per hour and put it on a panel.

## Exercise 5: Log-to-trace jump and the decision guide

**Task:**

1. In the Loki data source provisioning (in Git), add a derived field that extracts the trace id and links to the Tempo data source. Field names depend on your formatter: check a real line. Shape of the provisioning:

   ```yaml
   apiVersion: 1
   datasources:
     - name: Loki
       type: loki
       uid: loki
       url: <scheme>://loki.monitoring.svc:3100   # http inside the cluster
       jsonData:
         derivedFields:
           - name: TraceId
             matcherRegex: '"TraceId":"(\w+)"'
             url: '$${__value.raw}'
             datasourceUid: tempo
   ```

2. Open an error log line in Explore, click the trace link and land in Tempo on the matching trace. Screenshot it.
3. Write the decision guide in `observability/logging.md`: when you use a metric, a trace or a log, with an example incident from your own app.
4. Tick **Done** in the week file and push.

**Done when:**

- Clicking a log line's trace link opens the right trace.
- The decision guide has one worked example: the alert metric, the trace and the log line for the same failure.

**Hints:**

- The regex must match your real JSON text. Test it against a line first.
- In provisioning YAML the `$` of the Grafana variable may need to be escaped as shown; if the link shows the wrong value, check the data source's derived field in the UI.
- The Tempo data source `uid` must match `datasourceUid`.

**Stretch:** configure Tempo's trace-to-logs link so you can jump from a span to the logs of that trace.
