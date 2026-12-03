[← Week 18 - Grafana and the golden signals](week-18-grafana-and-the-golden-signals.md) | [My notes](week-18-notes.md)

# Week 18 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-18-grafana-and-the-golden-signals.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Signals on paper: golden signals, RED, USE | 1 |
| 2 | Open Grafana and explore | 2 |
| 3 | Service dashboard (RED) | 3 |
| 4 | Node dashboard (USE) | 4 |
| 5 | Dashboards as code, annotation and the guide note | 5 |

## Exercise 1: Signals on paper

**Task:**

1. Make a table in `docs/signals.md` with the four golden signals as rows and two columns: the signal for the Blazor app, and the signal for the Pi node. Name the real metric for each, or write "missing" if you have none.
2. Add the USE table for CPU, memory, disk and network (utilization, saturation, errors) with a metric or command for each cell.
3. For the app, decide a latency target in words (for example "95% of page requests under 500 ms") to use for threshold lines later.

**Done when:**

- Every cell has a metric name that exists in your Prometheus or an explicit "missing" with a plan.
- You can verify at least three of the names with a query in the Prometheus UI.

**Hints:**

- Use the Prometheus UI metric explorer or `curl` the app's `/metrics` to find the names.
- Saturation is the hardest signal for a web app: think thread pool queue, request queue, connections, CPU throttling.

**Stretch:** note which "missing" signals week 19 (OpenTelemetry runtime and ASP.NET Core metrics) will fill.

## Exercise 2: Open Grafana and explore

**Task:**

1. Reach Grafana with port-forward and log in. Change the admin password and keep it in your password manager.

   ```bash
   kubectl get svc,secret -n monitoring | grep -i grafana
   kubectl port-forward -n monitoring svc/<grafana-service> 3000:80
   ```

2. Under Connections, Data sources, confirm the Prometheus data source works (Save and test).
3. Open three stock dashboards (a node one, a Kubernetes compute resources one, an Argo CD or workload one if present) and write down, for each, the question it answers and one panel you would keep.
4. In Explore, run one `rate()` query and switch between table, graph and instant views.

**Done when:**

- You are logged in with a non-default password, and the data source test is green.
- Your notes list three stock dashboards with what each answers.

**Hints:**

- The service name and port depend on the release name; use `kubectl get svc -n monitoring`.
- If Grafana is Pending or crash-looping, check `kubectl describe pod` and `kubectl top pods -n monitoring` for memory pressure on the Pi.

**Stretch:** create a dashboard variable `instance` from `label_values(up, instance)` and use it in one panel.

## Exercise 3: Service dashboard (RED)

**Task:** Build a dashboard "Blazor app - RED" with:

1. A top row of three stat panels: request rate, error ratio (5xx / all), p95 latency, each with the correct unit.
2. Time series below: request rate by status code, error ratio, and p50/p95/p99 latency from the duration histogram.
3. A `namespace` variable and a `$__rate_interval` range in every `rate()`.
4. Threshold lines for your latency target.

   ```promql
   histogram_quantile(0.95, sum by (le) (rate(<duration histogram>_bucket[$__rate_interval])))
   ```

   Generate load for a few minutes and one burst of errors (a deliberately failing route) so the panels show something.

   ```bash
   for i in $(seq 1 500); do curl -s -o /dev/null "$APP_URL/"; done
   ```

**Done when:**

- The panels show live data and the error burst is visible in the error ratio.
- The dashboard answers one stated question, written in its description.
- p95 and p99 are computed from buckets, not averaged.

**Hints:**

- Replace `<duration histogram>` with the real name from your Prometheus; the client library you use decides it.
- An empty error panel with no errors is normal. Test it by causing errors.
- Set Min step or the panel interval to at least your scrape interval.

**Stretch:** add a table panel with the slowest routes by p95.

## Exercise 4: Node dashboard (USE)

**Task:** Build "Pi node - USE" with a row each for CPU, memory, disk and network, and for every row utilization, saturation and errors where a metric exists.

```promql
1 - avg without (cpu, mode) (rate(node_cpu_seconds_total{mode="idle"}[$__rate_interval]))
```

```promql
node_memory_MemAvailable_bytes
```

```promql
node_filesystem_avail_bytes{mountpoint="/var/lib/rancher"}
```

Run a short stress (for example `stress-ng --cpu 4 --timeout 60s` on the node, or `yes > /dev/null` per core) and watch the CPU and load panels respond.

**Done when:**

- Every row has a panel for each USE letter, or a note why not.
- The CPU panel visibly reacts to your stress test, and the load panel shows saturation against the core count.
- The disk panel shows the SSD data mount, not only `/`.

**Hints:**

- Use a stat panel with thresholds for current memory available and disk free percent.
- Look at node_exporter metrics with a prefix search in the UI (`node_disk`, `node_network`, `node_hwmon`) to find names for disk I/O, network errors and temperature.
- Pi caveat: do not run heavy stress for long on a passively cooled Pi; watch the temperature.

**Stretch:** add a panel for the Pi's temperature and one for throttling if the node exposes it.

## Exercise 5: Dashboards as code, annotation and the guide note

**Task:**

1. Export both dashboards as JSON, remove the volatile `id`, keep a stable `uid`, and put each in a ConfigMap in `observability/dashboards/`.

   ```yaml
   apiVersion: v1
   kind: ConfigMap
   metadata:
     name: dashboard-blazor-red
     namespace: monitoring
     labels:
       grafana_dashboard: "1"
   data:
     blazor-red.json: |
       { "title": "Blazor app - RED", "uid": "blazor-red", "panels": [] }
   ```

2. Commit, let Argo CD apply them, delete both dashboards in the Grafana UI, and restart Grafana to confirm they come back from Git.
3. Add a deploy annotation by hand through the HTTP API with a service account token (kept out of Git), and then add the call as a last step in the Azure DevOps deploy pipeline.

   ```bash
   curl -s -X POST "$GRAFANA_URL/api/annotations" \
     -H "Authorization: Bearer $GRAFANA_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"text":"deploy blazor-app","tags":["deploy","blazor-app"]}'
   ```

4. Write `docs/how-to-read-dashboards.md`: one page, what each dashboard is for, what normal looks like, and what to check when it is not.

**Done when:**

- Deleting a dashboard in the UI and restarting Grafana restores it from Git.
- A deploy marker is visible on the RED dashboard.
- The guide fits on one page and a colleague could use it.

**Hints:**

- The real JSON is large; use a file with `kubectl create configmap --from-file --dry-run=client -o yaml` to generate the manifest, then add the label.
- If the dashboard does not load, check the sidecar's logs (`kubectl logs` on the Grafana pod, sidecar container) and the label value.
- Annotation tags can be used in a dashboard annotation query to show only deploys.

**Stretch:** generate one dashboard from code with Grafonnet or another dashboard-as-code library and compare the effort with plain JSON.
