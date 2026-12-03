[← Week 17 - Metrics with Prometheus](week-17-metrics-with-prometheus.md) | [My notes](week-17-notes.md)

# Week 17 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-17-metrics-with-prometheus.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Migrate k3s data to the USB SSD | 1 |
| 2 | kube-prometheus-stack through Argo CD | 3 |
| 3 | PromQL on nodes and cluster | 2 + 4 |
| 4 | Scrape the Blazor app | 4 |
| 5 | Recording rule, sizing and the deliverable | 5 |

## Exercise 1: Migrate k3s data to the USB SSD

**Task:**

1. Record the baseline on the SD card and save the output in your notes. `--direct=1` bypasses the page cache so you measure the disk, not RAM.

   ```bash
   findmnt /
   sudo fio --name=randwrite --filename=/var/lib/fio-test --size=1G \
     --bs=4k --rw=randwrite --iodepth=16 --direct=1 --runtime=30 --time_based
   sudo rm /var/lib/fio-test
   ```

2. Attach the SSD. Identify it with `lsblk -f` (it will not be `mmcblk0`). Partition it, create an ext4 filesystem with a label, and read its UUID with `blkid`.
3. Stop k3s, back up its SQLite database, and copy the data. Adapt the device name to yours.

   ```bash
   sudo systemctl stop k3s
   sudo cp -a /var/lib/rancher/k3s/server/db ~/k3s-db-backup
   sudo mkdir /mnt/ssd && sudo mount /dev/sda1 /mnt/ssd
   sudo rsync -aHAX /var/lib/rancher/ /mnt/ssd/
   sudo umount /mnt/ssd
   sudo mv /var/lib/rancher /var/lib/rancher.old && sudo mkdir /var/lib/rancher
   ```

4. Add the UUID line to `/etc/fstab` (`ext4`, `defaults,noatime,nofail`), run `sudo mount -a` and `findmnt --verify`, start k3s, then repeat the fio test against the SSD. Reboot once to prove it survives.
5. Pi 5 only, optional: boot from the SSD instead. Check the Raspberry Pi documentation for the bootloader update and boot order first, and keep the SD card as a fallback.

**Done when:**

- `findmnt /var/lib/rancher` shows the SSD device, also after a reboot.
- `kubectl get nodes` is Ready and your Argo CD applications are Healthy.
- Your notes contain fio output before and after and a written rollback procedure.

**Hints:**

- `sudo dmesg | tail` shows USB errors, resets and the UAS driver.
- If k3s does not start, check `journalctl -u k3s -e` and that the mount is in place before the service starts.
- Keep `/var/lib/rancher.old` for a week, then delete it.

**Stretch:** write the whole migration as an Ansible playbook (week 11-13 style) with a check that the device is the one you expect, so that you never format the wrong disk.

## Exercise 2: kube-prometheus-stack through Argo CD

**Task:**

1. Create `observability/kube-prometheus-stack/values.yaml` in your lab repo with at least: Prometheus retention (for example 7d) and a retention size, resource requests and limits for Prometheus, a PVC on `local-path`, `serviceMonitorSelectorNilUsesHelmValues: false`, and the k3s-incompatible components disabled.
2. Add an Argo CD `Application` (namespace `monitoring`, `CreateNamespace=true`, `ServerSideApply=true`) that installs the chart with those values. Look up the chart repository and a current chart version in the chart's documentation and pin the version.
3. Sync it, then watch what happens:

   ```bash
   kubectl get pods -n monitoring -o wide
   kubectl top pods -n monitoring
   kubectl top node
   kubectl get pvc -n monitoring
   ```

4. Open Prometheus with `kubectl port-forward` (find the service name with `kubectl get svc -n monitoring`) and look at Status, Targets.

**Done when:**

- All pods are Running, the PVC is Bound and lives on the SSD (check `findmnt` on the node and the `local-path` directory).
- Argo CD shows the application Synced and Healthy.
- Your notes have the `kubectl top` numbers; total memory of the monitoring namespace is known.

**Hints:**

- `exec format error` or `ImagePullBackOff` on the Pi usually means an image without arm64.
- Permanently red targets for etcd, scheduler or controller manager on k3s are expected; disable those components in values.
- If memory is tight, drop Alertmanager or Grafana temporarily, or lower retention. Do not lower the limit of Prometheus blindly: an OOM-killed Prometheus loses its in-memory data.

**Stretch:** set a `retentionSize` and verify it against the PVC size so the volume can never fill up.

## Exercise 3: PromQL on nodes and cluster

**Task:** In the Prometheus UI write queries for each question and keep them in `observability/prometheus.md`.

```promql
up == 0
```

```promql
1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)
```

```promql
1 - avg without (cpu, mode) (rate(node_cpu_seconds_total{mode="idle"}[5m]))
```

```promql
node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"}
```

```promql
increase(kube_pod_container_status_restarts_total[1h]) > 0
```

Then write two of your own: one with `sum by (...)` and one with `offset 1d` (for example today's CPU against yesterday's).

**Done when:**

- Each query runs and returns data, and has a sentence about the question it answers.
- You can explain what changes if you replace `rate` with `irate` and why alerts should not use `irate`.

**Hints:**

- If a query returns nothing, test the metric name alone first, then add selectors one at a time. Use the autocomplete in the UI.
- Mount points and device labels differ per node; check the labels with `node_filesystem_avail_bytes` unfiltered.
- Use Status, TSDB Status to see which metrics have the most series.

**Stretch:** find the metric with the highest series count and explain which label causes it.

## Exercise 4: Scrape the Blazor app

**Task:**

1. Expose `/metrics` from the app with a Prometheus client library (for example `prometheus-net.AspNetCore`; add `UseHttpMetrics` and `MapMetrics`). Keep it temporary; week 19 replaces it with OpenTelemetry.
2. Make sure the app's Service has a named port, then add a `ServiceMonitor` in your lab repo (applied by Argo CD) that selects the Service.

   ```yaml
   apiVersion: monitoring.coreos.com/v1
   kind: ServiceMonitor
   metadata:
     name: blazor-app
     namespace: monitoring
   spec:
     namespaceSelector:
       matchNames:
         - blazor
     selector:
       matchLabels:
         app: blazor-app
     endpoints:
       - port: http
         path: /metrics
         interval: 30s
   ```

3. Generate some traffic (`curl` the app in a loop) and find the app's request metrics in Prometheus.

**Done when:**

- The target shows UP under Status, Targets.
- A rate query on the app's request counter or histogram returns a non-zero value while you send traffic.
- You noted the real metric and label names you found.

**Hints:**

- Target missing: check the Service label and port name, `kubectl get endpoints -n blazor`, and the namespace selector.
- Target DOWN: `kubectl port-forward` to the pod and open `/metrics` yourself.
- If the app redirects to HTTPS, the scrape gets a redirect; scrape the plain HTTP port or exclude `/metrics` from the redirect.

**Stretch:** do the same with a `PodMonitor` and explain when you would prefer it.

## Exercise 5: Recording rule, sizing and the deliverable

**Task:**

1. Add a `PrometheusRule` in Git with one recording rule for the app request rate (use your real metric name) and check that it appears under Status, Rules.
2. Read your ingest rate and series count, and compute the disk you need for 7 and 30 days of retention.

   ```promql
   prometheus_tsdb_head_series
   rate(prometheus_tsdb_head_samples_appended_total[5m])
   ```

3. Finish `observability/prometheus.md`: architecture in a few lines, the SSD migration result, the 5 queries, the resource numbers.
4. Tick **Done** in the week file and push.

**Done when:**

- The recording rule returns data under its new name.
- The document contains the sizing calculation with real numbers and a statement of the chosen retention.
- Everything is applied by Argo CD, with no manual `kubectl apply` left.

**Hints:**

- A rule that does not show up is usually missing the label the operator selects on; check the chart's `ruleSelector` behaviour.
- `promtool check rules file.yml` validates rule syntax locally (extract the `groups:` part first).

**Stretch:** delete the ServiceMonitor in Git, watch the target disappear after the sync, then restore it by reverting the commit (no manual kubectl).
