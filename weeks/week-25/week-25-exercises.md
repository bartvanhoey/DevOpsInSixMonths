[← Week 25 - Chaos, backups and capacity](week-25-chaos-backups-and-capacity.md) | [My notes](week-25-notes.md)

# Week 25 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for resilience work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-25-chaos-backups-and-capacity.md).

Use one write-up format for every chaos experiment: steady state, hypothesis, method and undo, observation with times, result (true or false), fix, retest. Put the write-ups in `docs/chaos/`.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Chaos experiment 1: kill pods and drain the node | 1 |
| 2 | Chaos experiment 2: disk, CPU, memory and network | 2 |
| 3 | Chaos experiment 3: power pull, DNS or certificate | 2 |
| 4 | Backups and a timed restore drill | 3 |
| 5 | Load test and a capacity note | 4 |
| 6 | Automate the top toil item | 5 |

## Exercise 1: Chaos experiment 1, kill pods and drain the node

**Task:**

1. Write down the steady state (the SLI from week 22, all pods ready) and a hypothesis before you start, for example "killing one app pod causes no failed requests and a new pod is ready in under 60 seconds".
2. Run a request loop in a second terminal, then delete one app pod. Record time to ready and any failed requests.
3. Repeat for the PostgreSQL pod and note the effect on the app.
4. Drain the node, wait, uncordon it, and record how long the platform takes to be fully healthy again.

```bash
kubectl -n <ns> get pods -w
while true; do curl -s -o /dev/null -w '%{http_code} %{time_total}\n' https://<app-host>/; sleep 0.5; done
kubectl -n <ns> delete pod <pod>
kubectl drain <node> --ignore-daemonsets --delete-emptydir-data
kubectl uncordon <node>
```

**Done when:**

- A write-up exists with measured times, a true or false verdict and at least one fix (for example more replicas, a `PodDisruptionBudget`, better probes).
- After the experiment, all pods are ready and the SLI is back to normal.

**Hints:**

- On a single node, a drain is an outage by design. State that in the hypothesis.
- Check `kubectl get events -A --sort-by=.lastTimestamp` for what happened in what order.

**Stretch:** implement the fix and rerun the experiment to see the hypothesis come true.

## Exercise 2: Chaos experiment 2, disk, CPU, memory and network

**Task:** Run at least two of these, with a hypothesis and an undo for each, and write up each one.

1. **Disk fill:** create a ballast file with `fallocate` that leaves a safe amount free, watch your disk alerts and the app, then remove it.
2. **CPU and memory:** run `stress-ng` for a fixed time and watch node saturation, the app's latency SLI and OOM events.
3. **Network:** add delay and loss with `tc netem` on the correct interface, watch latency and error ratio, then remove it.

```bash
sudo fallocate -l 5G /var/tmp/chaos-ballast && df -h /var/tmp
stress-ng --cpu 2 --timeout 120s --metrics-brief
ip -br link
sudo sh -c 'tc qdisc add dev <iface> root netem delay 100ms loss 1%; sleep 120; tc qdisc del dev <iface> root'
```

**Done when:**

- Two write-ups exist, each with graphs or numbers (a Grafana screenshot or query result) from the experiment window.
- No leftover ballast file, `netem` rule (`tc qdisc show dev <iface>`) or `stress-ng` process remains.
- You noted whether an alert fired, and how long it took.

**Hints:**

- Do the `netem` test from the Pi's console or with the self-removing form above, so that you cannot lock yourself out.
- Keep memory pressure well below the node's total memory, and start small.
- If no alert fired for a disk filling up, that is the finding: add one and retest.

**Stretch:** inject latency only for traffic to the database port with a `tc` filter, and compare the effect with a global delay.

## Exercise 3: Chaos experiment 3, power pull, DNS or certificate

**Task:** Choose one and write it up.

1. **Power pull:** take a backup, then cut the Pi's power and restore it. Record the boot time, how long until the app serves requests, the filesystem recovery messages and the PostgreSQL recovery log. Document what you did if anything needed manual help.
2. **DNS failure:** scale CoreDNS to zero for a short time, observe, and scale back.
3. **Expired certificate:** replace the ingress TLS secret with an expired certificate (see the faketime idea in week 23) and restore it.

```bash
journalctl -b -1 -k | tail -n 30                       # previous boot, kernel messages
journalctl -b -k | grep -i -E "ext4|recover|fsck"      # filesystem recovery on this boot
systemctl --failed
kubectl -n kube-system scale deploy coredns --replicas=0   # DNS option
kubectl -n kube-system scale deploy coredns --replicas=1   # the undo
```

**Done when:**

- The write-up has a hypothesis, timings, the result, a fix and a retest or a plan to retest.
- For the power pull: the app is healthy again without manual repair, or the manual steps are written into a runbook.

**Hints:**

- Do the power pull only after a verified backup, never during a restore drill or an upgrade.
- If the Pi comes up with k3s failing, read `journalctl -u k3s` first.

**Stretch:** do all three and compare which one your alerts caught fastest.

## Exercise 4: Backups and a timed restore drill

**Task:**

1. Write `docs/backup-and-restore.md`: for each component (Git repo, PostgreSQL, secrets and keys, cluster datastore, persistent volumes) its RPO, RTO, method, location and the 3-2-1 mapping.
2. Set up an encrypted off-Pi backup of the database dumps and files with `restic` (or a similar tool), scheduled by a timer or CronJob, and an alert for a missing recent backup.
3. For the k3s datastore, find out which type you have and read the k3s documentation for its backup method; note why `k3s etcd-snapshot` does or does not apply to you.
4. Do a restore drill with a stopwatch: restore the database from the off-Pi copy into a scratch database or namespace, verify it (row counts, the app against it) and record the total time.

```bash
restic snapshots
restic check
time restic restore latest --target /tmp/restore-test
kubectl -n <ns> get deploy,statefulset
ls /var/lib/rancher/k3s/server/db/    # SQLite datastore location by default; check the k3s docs
```

**Done when:**

- The document lists RPO and RTO per component, and the drill has a measured time and the steps that were not obvious.
- `restic check` succeeds and a restored file or database was verified, not just listed.
- A backup-age alert exists.

**Hints:**

- Keep the restic password in your password manager and a copy off the Pi.
- Do the restore on a scratch target; never overwrite the live database in a drill.
- Time each step separately; the slowest step is where to improve the RTO.

**Stretch:** restore the whole app into a scratch namespace from the backup and Git only, as a rehearsal for week 26.

## Exercise 5: Load test and a capacity note

**Task:**

1. Write a k6 (or `hey`) test and run it from WSL2 against the app, with rising load, while you watch Grafana.
2. Find the load level where p95 latency crosses your SLO threshold, and which resource saturates first (CPU, memory, disk IO, network, or a connection limit).
3. Review the sysctl and limit values relevant to a server (`somaxconn`, file descriptors, swappiness, TCP backlog) and record the current values. Change one only if the test showed a limit; persist it in `/etc/sysctl.d/` and retest.
4. Add a `predict_linear` alert or panel for disk space.
5. Write `docs/capacity-pi.md`: current usage, headroom, the first limit, trends, and what you would do when you hit it.

```bash
k6 run script.js
sysctl net.core.somaxconn net.ipv4.tcp_max_syn_backlog fs.file-max vm.swappiness
ulimit -n
```

**Done when:**

- The capacity note has numbers from the test, a named bottleneck and a headroom statement.
- The `predict_linear` expression is in the repo and evaluates in Prometheus.
- Any sysctl change has a before and after result.

**Hints:**

- Run the load generator off the Pi so that it does not distort the result.
- Watch for CPU throttling from container limits as well as node-level CPU.
- Stop the test if the node becomes unresponsive; that is the data point.

**Stretch:** repeat the test with a canary or a changed replica count and compare.

## Exercise 6: Automate the top toil item

**Task:**

1. Open `docs/toil-log.md` from week 1 and re-rank it with what you have learned since.
2. Automate the top item (script, timer, CronJob, Ansible role or pipeline step), in Git, with logging and a failure alert.
3. Measure the minutes per week before and after, and write down the break-even in weeks.
4. Tick the **Done** box in the week file, add an entry to the ops journal and push the repo.

**Done when:**

- The automation runs without you and has run at least once on its own schedule or trigger.
- The notes show the minutes saved and the break-even.
- A failing run produces an alert or a visible failure.

**Hints:**

- `shellcheck` any script; use `set -euo pipefail`.
- Keep it boring: a small reliable automation beats an ambitious one.

**Stretch:** pick the second toil item and write the plan for it, with an estimate.
