[← Week 9 - Storage and stateful workloads](week-09-storage-and-stateful-workloads.md) | [My notes](week-09-notes.md)

# Week 09 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-09-storage-and-stateful-workloads.md). The Pi still runs from an SD card until [week 17](../week-17/week-17-metrics-with-prometheus.md): keep data small and do not run heavy write tests.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | A PVC with local-path and what it does on disk | 1 |
| 2 | PostgreSQL as a StatefulSet | 2 |
| 3 | The Blazor app uses the in-cluster database | 3 |
| 4 | Scheduled backups with a CronJob | 4 |
| 5 | Restore drill and runbook | 5 |

## Exercise 1: A PVC with local-path and what it does on disk

**Task:**

1. List the StorageClasses and find the default one.
2. Create a PVC of 100Mi and a Pod that mounts it and writes a file. Note that the PVC stays Pending until the Pod exists.
3. Find the data directory on the Pi's filesystem and read the PV's node affinity.
4. Delete the Pod, recreate it, and confirm the file survived. Then delete the PVC and see what happens to the directory.

```bash
kubectl get storageclass
kubectl create namespace storage-test
kubectl -n storage-test apply -f pvc-test.yaml
kubectl -n storage-test get pvc           # Pending until a Pod uses it
kubectl -n storage-test apply -f pod-test.yaml
kubectl -n storage-test exec pod-test -- sh -c 'echo hello > /data/hello.txt; ls -l /data'
kubectl get pv
kubectl describe pv <pv-name> | grep -iA6 "Node Affinity"
sudo ls /var/lib/rancher/k3s/storage/
kubectl -n storage-test delete pod pod-test
kubectl -n storage-test apply -f pod-test.yaml
kubectl -n storage-test exec pod-test -- cat /data/hello.txt
kubectl -n storage-test delete pod pod-test
kubectl -n storage-test delete pvc test-pvc
sudo ls /var/lib/rancher/k3s/storage/
```

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: test-pvc
spec:
  accessModes: ["ReadWriteOnce"]
  resources:
    requests:
      storage: 100Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: pod-test
spec:
  containers:
    - name: app
      image: busybox:stable
      command: ["sleep", "3600"]
      volumeMounts:
        - { name: data, mountPath: /data }
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: test-pvc
```

**Done when:**

- Your notes show the default StorageClass, its `reclaimPolicy` and `volumeBindingMode`, and the directory path on the Pi.
- The file survived the Pod restart, and the directory is gone after the PVC deletion (with the default `Delete` policy).
- You can say in one sentence why a `local-path` volume cannot follow a Pod to another node.

**Hints:**

- Put the two YAML documents in separate files (`pvc-test.yaml`, `pod-test.yaml`) or one file, as you prefer.
- `kubectl get storageclass local-path -o yaml` shows the reclaim policy and binding mode.
- The `busybox` image is multi-arch; for any other image, check for arm64 first.

**Stretch:** write the requested size as 100Mi and fill the volume with 200 MB from inside the Pod. Note whether the size was enforced, and what that tells you about `local-path` quotas.

## Exercise 2: PostgreSQL as a StatefulSet

**Task:**

1. Check the platforms of the official `postgres` image for a pinned major version (use the current supported major) and confirm `linux/arm64` is listed.
2. Write manifests in `k8s/postgres/`: a Secret template (placeholder passwords only), a headless Service, a ClusterIP Service, and a StatefulSet with one replica, a `volumeClaimTemplates` entry (for example 2Gi), `PGDATA` in a subdirectory, resource requests and limits, and a `pg_isready` readiness probe.
3. Apply it, connect with `psql` from inside the Pod, and create a test table with a few rows.
4. Delete the Pod and confirm the rows are still there when `postgres-0` comes back.

```bash
docker buildx imagetools inspect postgres:<major> | grep -i "platform"

kubectl create namespace db   # or reuse the blazor namespace
kubectl -n db create secret generic postgres-secret \
  --from-literal=POSTGRES_PASSWORD='change-me-lab-only'
kubectl -n db apply -f k8s/postgres/
kubectl -n db get sts,pods,pvc,svc

kubectl -n db exec -it postgres-0 -- psql -U postgres -c "CREATE TABLE t(id int, note text);"
kubectl -n db exec -it postgres-0 -- psql -U postgres -c "INSERT INTO t VALUES (1,'a'),(2,'b'),(3,'c');"
kubectl -n db delete pod postgres-0
kubectl -n db get pods -w
kubectl -n db exec -it postgres-0 -- psql -U postgres -c "SELECT count(*) FROM t;"
```

```yaml
readinessProbe:
  exec:
    command: ["sh", "-c", "pg_isready -U postgres"]
  periodSeconds: 5
env:
  - name: PGDATA
    value: /var/lib/postgresql/data/pgdata
  - name: POSTGRES_PASSWORD
    valueFrom:
      secretKeyRef: { name: postgres-secret, key: POSTGRES_PASSWORD }
```

**Done when:**

- `kubectl get sts` shows `1/1` and the PVC is Bound.
- The row count is 3 after the Pod was deleted and recreated.
- `nslookup postgres-0.postgres` (the headless Service name) from a debug Pod resolves to the Pod IP.

**Hints:**

- Check the data directory convention of your Postgres major version in the image documentation; layout differs between versions and the official docs for the image are authoritative.
- If the Pod crashes with a permissions error on the data directory, add `securityContext.fsGroup` (the image's postgres group id is documented) or check ownership.
- Do not commit the real Secret; commit `secret.example.yaml`.
- A well-known Helm chart (for example from a large vendor) is a fine second path; render it with `helm template` and compare, but write your own manifest first.

**Stretch:** set a deliberately low memory limit (for example `64Mi`), watch Postgres get OOMKilled under a larger query, and tune the limit up. Relate it to week 8.

## Exercise 3: The Blazor app uses the in-cluster database

**Task:**

1. Create a database and a login role for the app (do not use the `postgres` superuser).
2. Put the connection string in a Secret and expose it as `ConnectionStrings__Default` in the Blazor Deployment.
3. Make the app use it: store something real (for example a visit counter or a notes table). If you use EF Core, apply migrations once, in a controlled way (a Job or a one-off command), and note how.
4. Add a database check to `/health/ready` (not to `/health/live`) and verify that stopping the database makes the Pod unready but not restarted.
5. Persist the Data Protection key ring (database or PVC) so restarts do not invalidate sessions, and note whether 2 replicas now work.

```bash
kubectl -n db exec -it postgres-0 -- psql -U postgres <<'SQL'
CREATE ROLE blazor LOGIN PASSWORD 'change-me-too';
CREATE DATABASE blazordb OWNER blazor;
SQL

kubectl -n blazor create secret generic blazor-db \
  --from-literal=ConnectionStrings__Default='Host=postgres.db.svc.cluster.local;Port=5432;Database=blazordb;Username=blazor;Password=change-me-too'

kubectl -n blazor set env deployment/blazor-app --from=secret/blazor-db
kubectl -n blazor rollout status deployment/blazor-app

# stop the DB to see readiness react (the StatefulSet recreates it, so scale to 0 and back)
kubectl -n db scale sts postgres --replicas=0
kubectl -n blazor get pods
kubectl -n db scale sts postgres --replicas=1
```

**Done when:**

- A value written through the app is visible with `psql` in the database, and survives `kubectl rollout restart` of the app and a deletion of `postgres-0`.
- With the database down, the app Pod is `0/1 READY` but `RESTARTS` did not increase.
- The connection string template and the migration approach are in your notes.

**Hints:**

- A Service in another namespace is reached as `<service>.<namespace>`, so use `postgres.db` (or the full `.svc.cluster.local` name) from the `blazor` namespace.
- Use the current Npgsql and EF Core provider documentation for the exact package names and the `EnableRetryOnFailure` option.
- Data Protection persistence options (for example to a file path on a PVC or to the database) are described in the ASP.NET Core Data Protection documentation.
- Special characters in passwords need quoting in a connection string; use a simple lab password first.

**Stretch:** run the migration as a Kubernetes Job that must finish before you update the Deployment, and write down the order of operations for a release.

## Exercise 4: Scheduled backups with a CronJob

**Task:**

1. Create a PVC (for example 1Gi) for backups.
2. Write a CronJob that runs `pg_dump -Fc` against the app database, using the Postgres client from an arm64-capable `postgres` image of the same major version, with the password from the Secret, writing `blazordb-<timestamp>.dump` to the backup PVC, and deleting dumps older than a few days.
3. Use `concurrencyPolicy: Forbid` and history limits. Start with a frequent schedule for the test (every 5 minutes), then set a realistic one (for example nightly).
4. Trigger it on demand and check the file.
5. Get a copy **off the Pi**: copy a dump to WSL2 (or the VPS) and record the exact command. If you use object storage, document the tool and where its credentials live.

```bash
kubectl -n db apply -f k8s/postgres/backup-pvc.yaml -f k8s/postgres/backup-cronjob.yaml
kubectl -n db create job --from=cronjob/postgres-backup manual-1
kubectl -n db logs job/manual-1
kubectl -n db get cronjob,job,pod
```

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: postgres-backup
spec:
  schedule: "*/5 * * * *"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 1
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: dump
              image: postgres:<same-major-as-server>
              command: ["sh", "-c"]
              args:
                - >
                  pg_dump -h postgres -U blazor -Fc blazordb
                  -f /backup/blazordb-$(date +%Y%m%d-%H%M%S).dump &&
                  find /backup -name '*.dump' -mtime +7 -delete
              env:
                - name: PGPASSWORD
                  valueFrom:
                    secretKeyRef: { name: blazor-db-password, key: password }
              volumeMounts:
                - { name: backup, mountPath: /backup }
          volumes:
            - name: backup
              persistentVolumeClaim:
                claimName: backup-pvc
```

```bash
# off-cluster copy: find the dump through a helper Pod, then copy it out
kubectl -n db run backup-reader --image=busybox:stable --restart=Never \
  --overrides='{"spec":{"containers":[{"name":"r","image":"busybox:stable","command":["sleep","600"],"volumeMounts":[{"name":"b","mountPath":"/backup"}]}],"volumes":[{"name":"b","persistentVolumeClaim":{"claimName":"backup-pvc"}}]}}'
kubectl -n db exec backup-reader -- ls -lh /backup
kubectl -n db cp backup-reader:/backup/<file>.dump ./<file>.dump
kubectl -n db delete pod backup-reader
```

**Done when:**

- A manual Job completes and a non-empty dump exists on the backup PVC.
- The scheduled run happened without you (check `kubectl get jobs`) and old dumps are pruned.
- A dump file is on your WSL2 machine (or the VPS), and `pg_restore --list <file>.dump` prints a table of contents (run it in a Postgres container if you do not have the client locally).
- The schedule is changed from every 5 minutes to the realistic one.

**Hints:**

- A `ReadWriteOnce` backup PVC on `local-path` binds to the node of its first Pod; with one node that is fine.
- `kubectl cp` needs `tar` in the container; busybox has it.
- `pg_dump` fails if the client major version is older than the server; use the same image major as the server.
- The example reads the password from a Secret named `blazor-db-password` with key `password` in the `db` namespace. Create it first (`kubectl -n db create secret generic blazor-db-password --from-literal=password=...`) or adapt the names.

**Stretch:** upload each dump to object storage from a second container in the Job using a tool like `rclone`, with credentials in a Secret, and verify the object's size and checksum.

## Exercise 5: Restore drill and runbook

**Task:**

1. Record the known state: row counts or a checksum query for each table of the app database.
2. Take a fresh backup (manual Job).
3. Destroy the data. Choose one: drop a table, drop the database, or delete the StatefulSet and its PVC (the harshest).
4. Restore from the backup. For the harsh variant: recreate the StatefulSet, create the role and an empty database, then `pg_restore`.
5. Verify that counts match, and that the app works again. Time the whole procedure.
6. Write `runbooks/postgres-restore.md` as a step-by-step procedure with the exact commands, the measured time, the backup age you restored from (your RPO in practice), and the known weaknesses of this setup (SD card, single node, backup on the same disk until copied off).

```bash
kubectl -n db create job --from=cronjob/postgres-backup pre-drill
kubectl -n db exec -it postgres-0 -- psql -U blazor -d blazordb -c "SELECT count(*) FROM <table>;"

kubectl -n db exec -it postgres-0 -- psql -U postgres -c "DROP DATABASE blazordb;"
kubectl -n db exec -it postgres-0 -- psql -U postgres -c "CREATE DATABASE blazordb OWNER blazor;"

# restore: copy the dump into the Pod (or mount the backup PVC), then
kubectl -n db cp ./<file>.dump postgres-0:/tmp/restore.dump
kubectl -n db exec -it postgres-0 -- pg_restore -U blazor -d blazordb --no-owner /tmp/restore.dump
kubectl -n db exec -it postgres-0 -- psql -U blazor -d blazordb -c "SELECT count(*) FROM <table>;"
kubectl -n db exec postgres-0 -- rm /tmp/restore.dump
```

**Done when:**

- The counts after the restore equal the counts before the destruction.
- The Blazor app shows the restored data.
- The runbook exists, contains a measured time and was followed by you from top to bottom without improvising (fix the runbook where you had to improvise).
- You ticked the **Done** box in the week file.

**Hints:**

- `DROP DATABASE` fails while the app is connected; scale the app to 0 or terminate connections first, and say so in the runbook.
- If you restore into an existing database, use `pg_restore --clean --if-exists`; read the `pg_restore` manual for the exact semantics and test on a scratch database first.
- Keep the runbook short enough to follow while stressed.

**Stretch:** restore into a second, temporary Postgres (new StatefulSet or a throwaway Pod with `emptyDir`) to verify a backup without touching production data, and turn that into a weekly verification Job.
