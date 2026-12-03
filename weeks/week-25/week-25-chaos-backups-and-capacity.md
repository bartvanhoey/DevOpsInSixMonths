[Overview](../../README.md) | [My notes](week-25-notes.md) | [Exercises](week-25-exercises.md) | [← Week 24](../week-24/week-24-release-safety.md) | [Week 26 →](../week-26/week-26-capstone-and-review.md)

# Week 25 - Chaos, backups and capacity

*Phase 5: SRE practice (Weeks 22-26)*

- [ ] **Done**

**Goal:** Prove, with experiments, that the platform survives failure, that a backup can really be restored in a known time, and how much headroom the Pi has.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-25-exercises.md](week-25-exercises.md); your results and write-ups go in [week-25-notes.md](week-25-notes.md).

**Reading:**

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): the chapters on [Eliminating Toil](https://sre.google/sre-book/eliminating-toil/) (again, for the toil part), [Handling Overload](https://sre.google/sre-book/handling-overload/) and [Data Integrity](https://sre.google/sre-book/data-integrity/).
- The [Principles of Chaos Engineering](https://principlesofchaos.org/) (a short manifesto).
- The restic documentation: the [Backing up](https://restic.readthedocs.io/en/stable/040_backup.html), [Restoring](https://restic.readthedocs.io/en/stable/050_restore.html) and checking repository integrity sections (start from the [restic documentation](https://restic.readthedocs.io/en/stable/)).
- The k3s documentation: the [Backup and Restore](https://docs.k3s.io/datastore/backup-restore) page for your datastore type, and the [datastore](https://docs.k3s.io/datastore) page for datastore configuration.
- *[Systems Performance](https://www.brendangregg.com/systems-performance-2nd-edition-book.html)* (Brendan Gregg), for the USE method and capacity thinking, as a refresher from your Linux work.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Chaos principles and a first experiment | 1.5 h | 1 |
| 2 | More experiments: resources, network, power | 1.5 h | 2 + 3 |
| 3 | Backups, RPO/RTO and a restore drill | 1.5 h | 4 |
| 4 | Load testing, capacity and sysctl | 1.5 h | 5 |
| 5 (weekend) | Toil automation and write-ups | 1.5-2 h | 6 + deliverable |

## Session 1: Chaos principles and a first experiment (Exercise 1)

- **Chaos engineering** is running controlled experiments to find weaknesses before they find you. It is not "break things randomly". The method:
  1. **Define steady state** with a metric users feel (your SLI from week 22, pods ready, latency).
  2. **State a hypothesis:** "if we kill one app pod, the SLI stays above target and a new pod is ready within 60 seconds".
  3. **Keep the blast radius small** and have an abort condition and an undo ready.
  4. **Run it, observe, compare** with the hypothesis, and **fix** what you find. Repeat after the fix.
- **Run in the lab first.** Only move an experiment to a more important environment when you know its effect. Do not run chaos against the work systems.
- **Use the error budget** (week 22) as the permission to experiment: if the budget is nearly spent, do not inject failures into the live path.
- **First experiments, low risk:**
  - **Kill pods:** `kubectl delete pod <pod> -n <ns>`; watch the ReplicaSet or StatefulSet recreate it, check the SLI and the time to ready. With one replica, you will see an outage: that is the finding (replicas, PodDisruptionBudget, probes).
  - **Drain a node:** `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data`, then `kubectl uncordon <node>`. On your single-node Pi cluster a drain stops all workloads that are not DaemonSets; treat it as a deliberate full-outage test of how fast the platform returns. With a second node (for example the VPS as an agent, if you joined it) you can test real rescheduling.
- **Overview of tools:** Chaos Mesh and LitmusChaos are Kubernetes-native chaos platforms (custom resources for pod kill, network delay, stress, and so on). They are useful at team scale; on an 8 GB Pi they add footprint, so this week you use plain `kubectl`, `stress-ng` and `tc`. Read their documentation to see which experiments they offer.

**Write down:** your steady-state definition and the hypothesis of experiment 1, before you run it.

## Session 2: More experiments (Exercises 2 and 3)

- **Disk fill (carefully):** create a ballast file in a safe path with `fallocate`, leave real headroom, and have the removal command ready. Watch your disk alert and what the kubelet does.

```bash
df -h /var/tmp
sudo fallocate -l 5G /var/tmp/chaos-ballast   # choose a size that leaves several GiB free
df -h /var/tmp
sudo rm /var/tmp/chaos-ballast                # the undo, run it when done
```

- **CPU and memory pressure with `stress-ng`:**

```bash
stress-ng --cpu 2 --timeout 120s --metrics-brief
stress-ng --vm 1 --vm-bytes 1G --timeout 120s --metrics-brief
```

Watch node CPU saturation, the app's latency SLI and whether the kernel's OOM killer acts (`dmesg -T | grep -i oom`). Keep memory below what leaves the node alive: the Pi has 8 GB, and the lab already uses a good part of it.

- **Network latency and loss with `tc netem` (Linux traffic control):** adds delay or loss on an interface.

```bash
ip -br link                                  # find the interface name first
sudo tc qdisc add dev <iface> root netem delay 100ms loss 1%
sudo tc qdisc show dev <iface>
sudo tc qdisc del dev <iface> root           # the undo
```

Interface caution: if you are connected by SSH over the same interface, you slow your own session, and a wrong interface can cut you off. Add a safety net such as `sudo sh -c 'tc qdisc add dev <iface> root netem delay 100ms; sleep 120; tc qdisc del dev <iface> root'` so that it removes itself, and keep a console or a second route available. Check the `tc-netem` manual page for the exact options.

- **Expire a certificate:** reuse the idea from week 23: replace the ingress TLS secret with an expired certificate and see how quickly your alert and runbook handle it, then restore it.
- **DNS failure:** `kubectl -n kube-system scale deploy coredns --replicas=0`, watch what breaks (service name lookups from pods), then scale back to 1. See which alert fires first, if any.
- **Power-pull the Pi:** the hardest test of "does it come back by itself". Take a backup first. Pull the power, power on again, and record:
  - Does the Pi boot from the USB SSD without help? Time to boot and time until the app serves requests.
  - **Filesystem recovery:** ext4 replays its journal at mount; check `journalctl -b -1 -k` for the previous boot's tail and `journalctl -b -k | grep -i -E "ext4|recover|fsck"` for the replay messages. Check `systemctl --failed`.
  - **Data:** PostgreSQL recovers by replaying its write-ahead log; check its log for "database system was not properly shut down" followed by successful recovery. The k3s datastore must start without errors.
  - If the SSD or the filesystem will not recover, you have an unplanned rebuild exercise; the restore drill below is why you made backups.
  - A UPS or a clean `shutdown` avoids all this; note the risk of unclean shutdowns for flash-based storage in your capacity note.
- **Write up each experiment** in the same format: hypothesis, method, observation (with times), result (hypothesis true or false), fix, retest.

**Write down:** one write-up per experiment, even if the hypothesis held.

## Session 3: Backups, RPO/RTO and restore drills (Exercise 4)

- **RPO (recovery point objective):** how much data you may lose, as time. **RTO (recovery time objective):** how long recovery may take. Both are decisions with a cost: a one-hour RPO needs hourly backups. Write them down per component.
- **3-2-1 rule:** three copies of the data, on two different kinds of storage, one off-site. The Pi's SSD plus a second copy on the VPS or an object storage bucket covers the off-site part, with the encryption key stored outside the Pi.
- **What to back up in this lab:**
  - **The GitOps repo:** your cluster configuration, manifests and Argo CD Applications are in Git. Git is the backup of the desired state; make sure the Git server itself is backed up or mirrored (the Azure DevOps Server has its own backup procedure; check its documentation).
  - **Data:** PostgreSQL (logical dumps with `pg_dump` and, if you set it up, WAL archiving), uploaded files and persistent volumes.
  - **Secrets and keys:** the SOPS or age key (week 15), kept offline in your password manager. Without it, encrypted secrets in Git are unreadable.
  - **Cluster state:** `k3s etcd-snapshot` applies only when k3s uses embedded etcd. The default single-server k3s uses SQLite, which is a file under `/var/lib/rancher/k3s/server/db/`; its documented backup is a file-level copy, best with k3s stopped or via the method in the k3s documentation. Check the k3s Backup and Restore page for your version. Because everything is in Git, restoring the cluster state mostly means reinstalling k3s and letting Argo CD sync; the datastore backup then is a convenience (it keeps join tokens and server state), not the only copy of your apps.
- **restic** is a common tool for encrypted, deduplicated file backups:

```bash
export RESTIC_REPOSITORY=<repository-location>
export RESTIC_PASSWORD_FILE=~/.config/restic/password   # keep the password file out of Git
restic init
restic backup /srv/backups
restic snapshots
restic check
restic forget --keep-daily 7 --keep-weekly 4 --prune
restic restore latest --target /tmp/restore-test
```

Check the restic documentation for the repository location syntax for your backend (local path, SFTP, S3-compatible).

- **A backup is not a backup until you have restored it.** Run a restore drill with a stopwatch: restore the database dump into a scratch database (or a scratch namespace), verify row counts and that the app works against it, and record the time. That time is your measured RTO.
- **Schedule and monitor backups:** a Kubernetes `CronJob` or a systemd timer, plus an alert when the last successful backup is older than your RPO.
- **Pitfalls:** backups on the same disk as the data; no copy of the restic password; restoring only the data but not testing the app; backups that silently fail.

**Write down:** RPO and RTO per component, and the measured restore time.

## Session 4: Load testing and capacity (Exercise 5)

- **Load testing tools:** `hey` is a quick HTTP load generator; **k6** lets you script scenarios in JavaScript with thresholds that fail the run.

```bash
hey -z 30s -c 20 https://<app-host>/
```

```javascript
import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 20 },
    { duration: '2m', target: 20 },
    { duration: '30s', target: 0 },
  ],
  thresholds: { http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<500'] },
};

export default function () {
  http.get('https://<app-host>/');
  sleep(1);
}
```

Run from WSL2 (`k6 run script.js`), not from the Pi, so that the generator does not compete for the same CPU. Check the k6 documentation for installation. Only load-test your own lab.

- **Saturation signals** (USE method): CPU run queue and throttling (`container_cpu_cfs_throttled_seconds_total`), memory pressure and swap, disk utilisation and IO wait, network drops, and pod restarts. The first resource to saturate is your bottleneck.
- **Headroom:** a common rule is to keep around 30% free so that a failed node or a traffic spike does not push you over. On a single Pi there is no failover, so headroom is the only protection.
- **Trends with `predict_linear`:** extrapolate a gauge linearly, for example when the disk will fill:

```text
predict_linear(node_filesystem_avail_bytes{mountpoint="/"}[6h], 24 * 3600) < 0
```

This says: at the current 6-hour trend, the free space is below zero within 24 hours. Use it for disk and for memory trends; do not use it for spiky metrics.

- **Kernel and sysctl tuning basics** for a server (link back to your Linux work). Measure first, change one thing at a time, and persist in a file under `/etc/sysctl.d/`:
  - `net.core.somaxconn`: maximum length of the accept queue of a listening socket. Raise it if a busy service drops connections under bursts (the application's own backlog setting also matters).
  - `net.ipv4.tcp_max_syn_backlog`: queue for half-open connections.
  - File descriptors: `fs.file-max` is the system-wide limit; per-process limits come from `ulimit -n` or `LimitNOFILE=` in a systemd unit. A "too many open files" error is a per-process limit problem, usually.
  - `vm.swappiness`: how eagerly the kernel swaps. Lower values prefer keeping anonymous memory in RAM; Kubernetes treats swap specially, so check the kubelet and k3s documentation before enabling swap.
  - Apply and check: `sysctl net.core.somaxconn`, `sudo sysctl -w net.core.somaxconn=1024`, then persist with a file in `/etc/sysctl.d/` and `sudo sysctl --system`.
- **Do not tune blindly:** defaults are usually fine for a lab. Tune when a test shows a specific limit being hit, and record the before and after.

**Write down:** the load level where p95 latency crossed your SLO threshold, and the resource that saturated first.

## Session 5 (weekend): Toil automation and write-ups (Exercise 6)

- **Toil reduction:** open your week 1 toil log (`docs/toil-log.md`). Pick the top item and automate it: a script, a systemd timer, a pipeline, a Kubernetes CronJob or an Ansible role. Measure the minutes per week before and after.
- **Automation rules:** the automation must be in Git, idempotent where possible, logged, and alert on failure. An automation that fails silently becomes new toil.
- **Finish the write-ups:** three chaos experiments, the restore drill with RTO, and the capacity note for the Pi (CPU, memory, disk and network headroom, the first limit hit, trends, and what you would do when you reach it).
- **Update the ops journal** and the runbooks with what the experiments taught you.

## Deliverable

Three chaos experiment write-ups (hypothesis, result, fix), a tested restore with a measured RTO, and a capacity note for the Pi.

## What you should be able to explain at the end of the week

- What makes a chaos experiment safe: steady state, hypothesis, small blast radius, an undo.
- RPO and RTO, the 3-2-1 rule, and why a restore drill is the only real backup test.
- Which k3s backup method applies to your datastore and why Git changes what you must back up.
- How to find the first saturation point of the Pi and use `predict_linear` for trends.
- Which of the sysctl and limits settings matter for a busy server, and how to persist them.

---

[Overview](../../README.md) | [My notes](week-25-notes.md) | [Exercises](week-25-exercises.md) | [← Week 24](../week-24/week-24-release-safety.md) | [Week 26 →](../week-26/week-26-capstone-and-review.md)
