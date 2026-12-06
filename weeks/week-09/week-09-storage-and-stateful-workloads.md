[← Week 8](../week-08/week-08-probes-resources-and-scheduling.md) | [Overview](../../README.md) | [My notes](week-09-notes.md) | [Exercises](week-09-exercises.md) | [Week 10 →](../week-10/week-10-helm-kustomize-and-troubleshooting.md)

# Week 9 - Storage and stateful workloads

*Phase 2: Containers and Kubernetes (Weeks 5-10)*

- [ ] **Done**

**Goal:** Run PostgreSQL in the cluster for the Blazor app, with a scheduled backup and a restore you have actually tested.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-09-exercises.md](week-09-exercises.md); your results and write-ups go in [week-09-notes.md](week-09-notes.md). Session 5 is the weekend session.

**Reading:**

- Kubernetes documentation: [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/), [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/), [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/), Headless Services (under [Services](https://kubernetes.io/docs/concepts/services-networking/service/)), [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/), [Run a Single-Instance Stateful Application](https://kubernetes.io/docs/tasks/run-application/run-single-instance-stateful-application/) and [Run a Replicated Stateful Application](https://kubernetes.io/docs/tasks/run-application/run-replicated-stateful-application/) (Tasks section).
- K3s documentation: the page on [volumes and storage](https://docs.k3s.io/storage) (local-path provisioner).
- PostgreSQL documentation: [Backup and Restore](https://www.postgresql.org/docs/current/backup.html) (`pg_dump`, `pg_restore`, `pg_dumpall`) and the [Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html) chapter (read for context; you will not set it up this week).
- The documentation of the [official PostgreSQL container image](https://hub.docker.com/_/postgres): environment variables, `PGDATA`, initialization scripts.
- *[Kubernetes in Action](https://www.manning.com/books/kubernetes-in-action)* (Marko Lukša): the chapters on volumes, persistent storage and StatefulSets.
- Npgsql documentation: [connection strings](https://www.npgsql.org/doc/connection-string-parameters.html).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | PV, PVC, StorageClass and local-path | 1.5 h | 1 |
| 2 | StatefulSets, headless Services, PostgreSQL | 1.5 h | 2 |
| 3 | The Blazor app talks to PostgreSQL | 1 h | 3 |
| 4 | Backups with a CronJob | 1.5 h | 4 |
| 5 (weekend) | Restore drill, trade-offs and the deliverable | 1.5-2 h | 5 + deliverable |

## Session 1: PV, PVC, StorageClass and local-path (Exercise 1)

- **The three objects:**
  - **PersistentVolume (PV):** a piece of storage in the cluster.
  - **PersistentVolumeClaim (PVC):** a Pod's request for storage (size, access mode, class). A Pod mounts the PVC, never the PV directly.
  - **StorageClass:** how to provision PVs on demand (dynamic provisioning). A PVC names a class, or gets the default one.
- **Access modes:** `ReadWriteOnce` (one node mounts read-write), `ReadOnlyMany`, `ReadWriteMany`, and `ReadWriteOncePod`. Which are possible depends on the storage backend.
- **Volume modes:** `Filesystem` (default, the kubelet mounts a filesystem into the Pod) and `Block` (a raw block device for the Pod). Databases that manage their own device are the rare case for Block; you will use Filesystem.
- **k3s local-path provisioner:** the default StorageClass is `local-path`. It creates a directory on the node's disk (below `/var/lib/rancher/k3s/storage` by default) for each PVC. Consequences:
  - Data lives on one node only. If the node dies, the data is gone with it unless you backed it up elsewhere.
  - The PV has node affinity: a Pod using it can only run on that node.
  - `ReadWriteOnce` only; no replication, no snapshots, no size enforcement (the requested size is not a hard quota).
  - `reclaimPolicy` is `Delete` by default: deleting the PVC deletes the data. `volumeBindingMode: WaitForFirstConsumer` means the PV is created when a Pod is scheduled.
- **Pi 5 on an SD card:** databases do many small synchronous writes, which is slow and wears out SD cards. Keep data volumes small, avoid write-heavy test data, and keep backups off the card. The USB SSD arrives in week 17, where you migrate k3s data to it. Until then treat the database as disposable and the backups as the real copy.
- **Pitfalls:**
  - A PVC stuck in `Pending` with `WaitForFirstConsumer` is normal until a Pod uses it.
  - Deleting a namespace deletes its PVCs and, with `Delete` reclaim, the data.
  - `kubectl get pv,pvc -A` and `kubectl describe pvc` are the first debugging steps.

**Write down:** where on the Pi's filesystem the PVC's data lives, and what happens to it if you delete the PVC.

## Session 2: StatefulSets, headless Services, PostgreSQL (Exercise 2)

- **StatefulSet** gives Pods a stable identity (`postgres-0`), ordered start and stop, and a PVC per replica created from `volumeClaimTemplates`. Deleting a StatefulSet does not delete its PVCs; that protects data and also leaves leftovers to clean up.
- **Headless Service** (`clusterIP: None`): no virtual IP; DNS returns the Pod addresses. Together with `serviceName` in the StatefulSet it gives each Pod a DNS name like `postgres-0.postgres.<namespace>.svc.cluster.local`. For a single database you can also add a normal ClusterIP Service for clients.
- **PostgreSQL in a StatefulSet:**
  - Use the official `postgres` image after you confirm it has an arm64 variant (`docker buildx imagetools inspect postgres:<tag>` lists the platforms). Pin a major version tag, not `latest`.
  - Configuration through environment variables: `POSTGRES_USER`, `POSTGRES_DB` and `POSTGRES_PASSWORD` (from a Secret, as in week 7).
  - Set `PGDATA` to a subdirectory of the mount (for example `/var/lib/postgresql/data/pgdata`). Some volumes have a `lost+found` or other content in the mount root, and `initdb` refuses a non-empty directory. Check the image documentation for the current data directory layout of your major version.
  - Run one replica. Real replication and failover (streaming replication, an operator such as CloudNativePG or a Helm chart from a well-known vendor) is a topic of its own; look at one, do not adopt it this week.
  - A readiness probe with `pg_isready` (exec probe) fits here.
- **Helm chart as an alternative:** a well-known chart saves YAML, but hides defaults you must understand. For learning, write the manifest first, then compare with a chart's rendered output next week (`helm template`).
- **Pitfalls:** file ownership on the volume (the image runs as the `postgres` user; `fsGroup` in `securityContext` may be needed), too small a memory limit (Postgres processes plus `shared_buffers`), and forgetting that deleting the PVC deletes the database.

**Write down:** the image tag you chose, the platforms it supports, and the final manifest.

## Session 3: The Blazor app talks to PostgreSQL (Exercise 3)

- **Connection string** with Npgsql: `Host=postgres;Port=5432;Database=blazordb;Username=blazor;Password=...`. Put the full string in a Secret and expose it as `ConnectionStrings__Default` (week 7). The host is the Service name, resolved by cluster DNS.
- **Schema and migrations:** if you use EF Core, apply migrations in a controlled way: a Kubernetes Job or an init step that runs before the app starts, not at every Pod start of several replicas at once. For the lab a single replica applying migrations on start is acceptable; note the risk.
- **Readiness:** add a database check to `/health/ready` (week 8), still not to liveness. Check the current ASP.NET Core and Npgsql health check packages by name in their docs.
- **Start order:** the app may start before the database is ready. Connection retry (`EnableRetryOnFailure` in EF Core) and a readiness probe handle this; do not rely on start order.
- **Data Protection keys:** now that you have storage, persist the Blazor Data Protection key ring (to the database or a PVC) so restarts and several replicas share keys. This closes the open item from week 7.
- **Pitfalls:** Npgsql connection pooling versus Postgres `max_connections` with many replicas, and passwords with special characters inside a connection string.

**Write down:** the connection string template (without the password) and how the app waits for or retries the database.

## Session 4: Backups with a CronJob (Exercise 4)

- **What to run:** `pg_dump` in custom format (`-Fc`) produces a compressed, restorable dump of one database; `pg_dumpall` dumps all databases and roles. Restore with `pg_restore` (or `psql` for plain-format dumps). The dump client should be the same major version as the server or newer.
- **CronJob:** a schedule in cron syntax, a Job template, and settings that matter: `concurrencyPolicy: Forbid`, `successfulJobsHistoryLimit` and `failedJobsHistoryLimit`, `startingDeadlineSeconds`, and `restartPolicy: OnFailure` or `Never` in the Pod template. Check `kubectl get cronjob,job,pod`.
- **Where to write the dump:**
  - A second PVC. On `local-path` this is on the same node and the same SD card as the database, so it protects against mistakes (dropped table), not against a lost card or node.
  - **Off-cluster copy:** this is the real backup. Options: copy files out with `kubectl cp` or `scp` from the node into WSL2 or the VPS, or upload to object storage with a tool like `rclone` or the cloud provider's CLI from a CronJob (credentials in a Secret). Pick one and document it.
  - Name files with a timestamp and delete old ones (a retention rule).
- **Credentials:** the backup Job gets the password from the same Secret as the database. Use a dedicated read-only role for backups if you want to go further.
- **Pitfalls:** the Job pod must reach the database Service; the backup image needs an arm64 variant of a `postgres` client (the `postgres` image itself contains `pg_dump`); a CronJob that silently fails for weeks, so check job history and later alert on it (week 21).
- **Test it now:** create a Job from the CronJob on demand with `kubectl create job --from=cronjob/<name> <job-name>`.

**Write down:** the schedule, the destination, the retention rule and where the off-cluster copy lives.

## Session 5 (weekend): Restore drill, trade-offs and the deliverable (Exercise 5)

- **A backup you have not restored is a hope.** The drill: record known data (row counts or a checksum query), take a backup, destroy the data (drop the table, or delete the Pod and PVC), restore, verify the numbers. Time it; that time is your RTO for this setup, and the age of the backup is your RPO.
- **Restore options:** restore into a fresh database in the same Postgres, or into a new StatefulSet. Write the exact commands in a runbook (`runbooks/postgres-restore.md`) that someone could follow at 3 a.m.
- **Why databases in clusters are a trade-off:**
  - Pros: one platform, declarative, easy dev and test environments, fast to recreate.
  - Cons: you own backups, upgrades, tuning, failover and storage performance; node-local storage; Pod rescheduling during node events; a database that is stateful sits awkwardly in a world of disposable Pods.
  - Common stance: in-cluster databases are fine for dev, test and small internal tools; for important production data prefer a managed service or a dedicated VM, or an operator with tested backup and failover. Your lab choice is for learning, and you should say so in the runbook.
- **Housekeeping:** check disk use of the PVC and the dumps on the SD card (`df -h`, `du -sh`). Delete large leftovers.
- **Assemble the deliverable:** manifests, the CronJob, the runbook and a short report of the drill.

## Deliverable

In `devops-platform-lab`: `k8s/postgres/` (StatefulSet, Services, Secret template, backup CronJob), the Blazor app using it through a connection string from a Secret, and `runbooks/postgres-restore.md` with a documented and tested restore, including the measured restore time and where the off-cluster copy lives.

## What you should be able to explain at the end of the week

- How PV, PVC and StorageClass relate, and what the k3s local-path provisioner can and cannot do.
- Why a StatefulSet and a headless Service exist, and what `volumeClaimTemplates` do.
- How the app finds and authenticates to the database, and why liveness must not depend on it.
- The difference between a backup on the same disk and a real backup, with RPO and RTO in your own numbers.
- Why running a database in a cluster is a trade-off, and when you would choose otherwise.

---

[← Week 8](../week-08/week-08-probes-resources-and-scheduling.md) | [Overview](../../README.md) | [My notes](week-09-notes.md) | [Exercises](week-09-exercises.md) | [Week 10 →](../week-10/week-10-helm-kustomize-and-troubleshooting.md)
