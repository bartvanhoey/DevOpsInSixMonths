[← Week 16](../week-16/week-16-pipeline-to-cluster.md) | [Overview](../../README.md) | [My notes](week-17-notes.md) | [Exercises](week-17-exercises.md) | [Week 18 →](../week-18/week-18-grafana-and-the-golden-signals.md)

# Week 17 - Metrics with Prometheus

*Phase 4: Observability (Weeks 17-21)*

- [ ] **Done**

**Goal:** Move the Pi to an SSD, then collect metrics from the nodes, the cluster and your app with Prometheus, and learn to query them.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-17-exercises.md](week-17-exercises.md); your results and write-ups go in [week-17-notes.md](week-17-notes.md).

**Reading:**

- *[Observability Engineering](https://www.oreilly.com/library/view/observability-engineering/9781492076438/)* (Majors, Fong-Jones, Miranda): the early chapters on what observability is and how it differs from monitoring.
- The Prometheus documentation: [Overview](https://prometheus.io/docs/introduction/overview/), [Data model](https://prometheus.io/docs/concepts/data_model/), [Metric types](https://prometheus.io/docs/concepts/metric_types/), [Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) and [Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/), [Storage](https://prometheus.io/docs/prometheus/latest/storage/) (retention and sizing), and the Best practices pages on [naming](https://prometheus.io/docs/practices/naming/) and [instrumentation](https://prometheus.io/docs/practices/instrumentation/).
- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): the chapter on [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/).
- The [kube-prometheus-stack chart README](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) and the [Prometheus Operator](https://prometheus-operator.dev/) documentation on ServiceMonitor and PodMonitor.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Migrate k3s data to the USB SSD, measure with fio | 2 h | 1 |
| 2 | Observability, the data model, PromQL basics | 1.5 h | 3 (part 1) |
| 3 | Install kube-prometheus-stack through Argo CD | 1.5-2 h | 2 |
| 4 | node_exporter, kube-state-metrics, ServiceMonitor for the app | 1 h | 3 (part 2) + 4 |
| 5 (weekend) | Recording rules, storage sizing, the deliverable | 1.5-2 h | 5 + deliverable |

## Session 1: The SSD migration (Exercise 1)

Prometheus, and later Loki and Tempo, write all day. An SD card handles that badly (slow fsync, wear). Do this first, before anything else is installed.

- **Why it matters for k3s too:** the default k3s datastore is SQLite (through kine) and every write needs an fsync. Slow storage shows up as slow API calls.
- **Two ways to do it:**
  - **Option A, SD card boots, SSD holds the data:** partition and format the SSD, mount it at `/var/lib/rancher`, copy the existing data over. Low risk, easy rollback. The SD card still holds the OS.
  - **Option B, boot from the SSD:** the Pi 5 can boot from USB, but the boot order lives in the bootloader EEPROM. Check the Raspberry Pi documentation for the current way to change `BOOT_ORDER` and update the firmware. Then flash Ubuntu to the SSD and restore your config (this is where your Ansible and cloud-init work from weeks 11-13 pays off).
- **Steps for option A** (adapt the device name; triple-check it with `lsblk` before formatting):
  - Back up first: stop k3s, copy `/var/lib/rancher/k3s/server/db` somewhere safe, and note the cluster is down while you work.
  - `lsblk -f`, then partition (`parted` or `fdisk`) and `mkfs.ext4 -L pi-data`.
  - Find the UUID with `blkid` and add an `/etc/fstab` line: `UUID=<uuid> /var/lib/rancher ext4 defaults,noatime,nofail 0 2`.
  - Mount the SSD on a temporary path, `rsync -aHAX` the old data to it, mount it on `/var/lib/rancher` with `mount -a`, start k3s.
  - Keep the old directory renamed (for example `/var/lib/rancher.old`) until the cluster has run cleanly for a week. That is your rollback.
- **Verify:** `findmnt /var/lib/rancher` shows the SSD device, `kubectl get nodes` is Ready, Argo CD apps are Healthy.
- **Measure:** run the same `fio` job before and after (random 4k writes with `--direct=1` is the interesting one, plus `--fsync=1` for fsync-heavy behaviour). Compare IOPS and latency.
- **Pitfalls:**
  - A wrong UUID or a missing `nofail` can stop the boot. Run `sudo mount -a` and `findmnt --verify` before you reboot.
  - Some USB-SATA bridges misbehave under load; if `dmesg` shows resets, check the adapter (UAS quirks) and the power supply.
  - Reboot once on purpose and confirm the mount comes back.

**Write down:** the fio numbers before and after, and the exact rollback steps.

## Session 2: Observability and the Prometheus model (Exercise 3, part 1)

- **Monitoring vs observability:** monitoring watches known failure modes (dashboards and alerts you defined upfront). Observability is being able to ask new questions about a system from its outputs, without shipping new code.
- **Three pillars:** metrics (cheap numbers over time, good for alerting and trends), logs (events with detail), traces (one request across services). Start with metrics: they are the cheapest to store, the best for alerting, and the other two are explained in weeks 19 and 20.
- **Pull model:** Prometheus scrapes `/metrics` endpoints on an interval. A target that does not answer is visible at once through the `up` metric (0 or 1).
- **Data model:** a time series is a metric name plus labels, for example `http_requests_total{method="GET", code="200"}`. Types: counter (only goes up, resets on restart), gauge (up and down), histogram (counts in buckets), summary (client-side quantiles, rarely what you want).
- **Labels and cardinality:** every distinct label combination is a new series. A label like `user_id` or a full URL with ids explodes memory. Bound label values. Check the series count with `prometheus_tsdb_head_series`.
- **PromQL basics:**
  - `rate(x_total[5m])`: per-second average increase of a counter. Use `irate` only for fast-moving graphs, never for alerts.
  - `increase(x_total[1h])`: total increase over a window.
  - `sum by (label) (...)`, `avg without (instance) (...)`: aggregate.
  - `histogram_quantile(0.95, sum by (le) (rate(x_bucket[5m])))`: a percentile from a histogram. You must keep the `le` label.
  - `offset 1d`: compare with the same time yesterday.
  - Rate first, then sum. Never `rate(sum(...))`.
- **Counters need rate:** a raw counter graph is useless; it only climbs.

**Write down:** why is `rate()` needed on a counter, and what happens to a series count if you add a `user_id` label?

## Session 3: Install kube-prometheus-stack (Exercise 2)

- **What the chart gives you:** Prometheus Operator, Prometheus, Alertmanager, Grafana, node_exporter, kube-state-metrics, and a set of default rules and dashboards. Use it as the base for weeks 17-21.
- **Via Argo CD (week 14):** add an Argo CD `Application` with the chart as a Helm source and your values in Git. Look up the chart repository address in the chart's own documentation. The chart's CRDs are large, so the Application usually needs the sync option `ServerSideApply=true`, otherwise a plain apply can fail on annotation size.
- **Pi footprint warning:** the Pi has 8 GB shared by k3s, Argo CD and, later, Loki and Tempo. Set explicit resource requests and limits for Prometheus, set a retention (for example `retention: 7d` and a `retentionSize` safety limit), and disable what you do not need. Measure everything with `kubectl top pods -A` and `kubectl top node` and write the numbers down.
- **Useful values (confirm the exact keys in the chart's `values.yaml`):**
  - `prometheus.prometheusSpec.retention` and `retentionSize`.
  - `prometheus.prometheusSpec.resources`.
  - `prometheus.prometheusSpec.storageSpec.volumeClaimTemplate` with `storageClassName: local-path` (k3s default) and a size. The PVC lands on the SSD because of Session 1.
  - `prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues: false` so Prometheus picks up ServiceMonitors from any release.
  - On k3s, `kubeEtcd`, `kubeControllerManager`, `kubeScheduler` and `kubeProxy` components are not reachable as in a kubeadm cluster; set `enabled: false` for them or you get permanently red targets and noisy alerts.
- **arm64:** the chart's main images are multi-arch. If a pod is in `ImagePullBackOff` or `exec format error`, check the image has an arm64 variant (`docker manifest inspect`, or the image's tag list).
- **Access:** `kubectl port-forward` to the Prometheus service (find its name with `kubectl get svc -n monitoring`) and open Status, Targets.

**Write down:** `kubectl top` numbers for the monitoring namespace, and the values you chose for retention and limits.

## Session 4: Exporters and ServiceMonitors (Exercise 3, part 2, and 4)

- **node_exporter** (a DaemonSet): host metrics such as `node_cpu_seconds_total`, `node_memory_MemAvailable_bytes`, `node_filesystem_avail_bytes`. You met it in the Prometheus/Grafana week of LinuxInSixMonths; now it is cluster-managed.
- **kube-state-metrics:** the state of Kubernetes objects, for example `kube_pod_container_status_restarts_total`. It tells you what the cluster thinks, not what the containers do.
- **ServiceMonitor and PodMonitor:** custom resources that tell the operator what to scrape. A ServiceMonitor selects a Service by label and a named port; a PodMonitor selects pods directly.
- **Pitfalls:** the Service port must be named and the ServiceMonitor must refer to that name; the ServiceMonitor's labels must match Prometheus's selector (see `serviceMonitorSelectorNilUsesHelmValues` above); the ServiceMonitor's namespace must be allowed by the namespace selector.
- **The app:** to have something to scrape now, expose `/metrics` from the Blazor app with a Prometheus client library such as `prometheus-net.AspNetCore` (`UseHttpMetrics` and `MapMetrics`). Week 19 replaces this with OpenTelemetry, so keep it small. Look up the exact metric and label names in Prometheus after the first scrape; do not assume them.
- **Troubleshooting order:** Status, Targets (is it up, what error), then the ServiceMonitor selectors, then the Service endpoints (`kubectl get endpoints`), then the pod's `/metrics` itself.

**Write down:** the three scrape jobs you have now and the `up` value of each.

## Session 5 (weekend): Recording rules, sizing, deliverable (Exercise 5)

- **Recording rules** precompute expensive or frequently used queries (`record: job:http_requests:rate5m`). Name them `level:metric:operations`. They speed up dashboards and are the base for SLOs in week 22.
- **Rules as Kubernetes objects:** a `PrometheusRule` resource, in Git, applied by Argo CD.
- **Sizing:** disk is roughly retention in seconds times samples per second times bytes per sample (the Prometheus storage documentation gives a rough figure of 1-2 bytes per sample after compression). Read your real ingest rate from `rate(prometheus_tsdb_head_samples_appended_total[5m])` and the series count from `prometheus_tsdb_head_series`; confirm the exact names in your Prometheus.
- **Document 5 PromQL queries** you find useful (target health, node CPU, memory, disk, pod restarts, app request rate), each with a sentence on what question it answers.

## Deliverable

Prometheus running on the SSD, scraping the nodes, the cluster and the app, managed through Argo CD, with the SSD migration (fio before/after, rollback) and 5 documented PromQL queries in `observability/prometheus.md`.

## What you should be able to explain at the end of the week

- The difference between monitoring and observability, and why you start with metrics.
- What a time series, a label and cardinality are, and why high cardinality hurts.
- Why you use `rate()` on counters and how `histogram_quantile` works.
- How Prometheus finds the app (Service, ServiceMonitor, named port) and where to look when a target is down.
- Why the data moved to the SSD and how you would roll back.

---

[← Week 16](../week-16/week-16-pipeline-to-cluster.md) | [Overview](../../README.md) | [My notes](week-17-notes.md) | [Exercises](week-17-exercises.md) | [Week 18 →](../week-18/week-18-grafana-and-the-golden-signals.md)
