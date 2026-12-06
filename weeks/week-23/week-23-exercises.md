[← Week 23 - Incident response and postmortems](week-23-incident-response-and-postmortems.md) | [My notes](week-23-notes.md)

# Week 23 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for incident work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-23-incident-response-and-postmortems.md).

At the end of this file is a facilitator appendix with the game day scenario scripts. **Do not read the appendix before Exercise 5.** Stop reading at the line that says so.

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Severity levels, on-call and roles | 1 |
| 2 | Runbooks for your alerts | 2 |
| 3 | Status updates and a timeline | 2 |
| 4 | The postmortem template | 3 |
| 5 | Game day | 4 + 5 |
| 6 | Postmortem and action items | 5 |

## Exercise 1: Severity levels, on-call and roles

**Task:**

1. Write `docs/incident-process.md` with a SEV1-SEV3 table (meaning, example from your lab, response), the incident roles, and a lab on-call description: who is primary, who is secondary (even if that is a colleague you can call), and how you are notified.
2. Add a handoff note template (open issues, recent changes, noisy alerts).
3. Link each severity to the alerts from weeks 21 and 22 that would trigger it.

**Done when:**

- The document exists in the repo and each alert from week 21/22 maps to a severity.
- A reader can tell who does what in a SEV1 without asking you.

**Hints:**

- Base severities on user impact, not on the component that failed.
- Check that the notification path works: send a test alert from Alertmanager to your channel.

**Stretch:** add the criteria for when an incident is declared over (for example SLI back within target for 30 minutes).

## Exercise 2: Runbooks for your alerts

**Task:**

1. Create `runbooks/` with one Markdown file per alert (at least the page-level alerts from weeks 21 and 22), plus `runbooks/README.md` as an index.
2. Use one structure in every runbook: what the alert means, how to confirm it, first checks (copy-paste commands), mitigations in order of safety with how to verify each, escalation, owner and last-tested date.
3. Make sure each alert's `runbook_url` points at the matching file.

```bash
# Example first checks for a runbook about the app erroring
kubectl -n <app-namespace> get pods
kubectl -n <app-namespace> rollout history deploy/<app>
kubectl -n <app-namespace> logs deploy/<app> --since=15m | tail -n 50
kubectl get events -A --sort-by=.lastTimestamp | tail -n 20
```

**Done when:**

- Every page-level alert has a runbook and a working link to it.
- You executed every command in at least one runbook and fixed the ones that did not work.

**Hints:**

- Include a "what changed recently?" step: Argo CD history and recent Git commits.
- Keep a copy of `runbooks/` somewhere that survives the cluster being down, such as your WSL2 checkout.

**Stretch:** have someone unfamiliar with the lab follow one runbook and note where they got stuck.

## Exercise 3: Status updates and a timeline

**Task:**

1. Create `docs/incident-log-template.md` with a timeline table (time in UTC, type: observation or action, who, text) and a status update snippet (what we know, user impact, actions, next update time).
2. Take a past real or imagined incident (for example the last time the app was down at work) and fill in the template as practice, including three status updates.

**Done when:**

- The template exists and one practice timeline has at least eight entries, with observations and actions kept separate.
- The practice status updates each state the next update time.

**Hints:**

- `date -u +%H:%M` in a terminal is the fastest timestamp during an incident.

**Stretch:** write a small shell function `ts` that appends a timestamped line to `incident.log`, and shellcheck it.

## Exercise 4: The postmortem template

**Task:**

1. Create `docs/postmortem-template.md` with these sections: summary, impact (users, duration, failed requests, budget burned), timeline, root causes and contributing factors, what went well, what went badly, where we got lucky, action items (owner, priority, due date, issue link), detection and mitigation times.
2. Add a short "blameless" reminder at the top and a rule: no names of people as causes, only roles and actions.
3. Fill the template with one past incident (real or imagined) to check that every section is answerable.

**Done when:**

- The template is in the repo and your practice postmortem has no section left empty.
- The contributing factors list has at least three items, not a single "root cause".

**Hints:**

- Impact can be computed from your week 22 recording rules: for the incident window, the bad requests divided by the budget.
- Replace "human error" with the system condition that made the error easy.

**Stretch:** add a checklist for the reviewer of a postmortem (are action items specific, owned and dated?).

## Exercise 5: Game day

**Task:**

1. Preparation (Session 4): back up PostgreSQL, confirm that dashboards and alerts work, note the steady state (SLI value, all pods running, disk usage) and agree a time box of 60 minutes and a stop word with the facilitator.
2. The facilitator picks one scenario from the appendix (or a colleague improvises one) and runs it without telling you which. If you have no facilitator, ask Claude or a colleague to pick one for you and keep the script hidden from you.
3. During the drill, act as in a real incident: declare a severity, keep a timeline, post status updates, mitigate first, then find the cause. Use your runbooks.
4. End the drill when the SLI is back to normal. The facilitator then restores anything left over.

**Done when:**

- You have a complete timeline with timestamps and at least two status updates.
- You noted the time of detection, mitigation and resolution.
- Steady state is verified again: all pods running, the SLI back to normal, no leftover test files or changes.

**Hints:**

- Resist reading the scenario script: the point is practicing diagnosis.
- Say out loud (or write) what you think and what you will check next; it helps the scribe role.
- If you get stuck for 15 minutes, escalate, as you would in a real incident (the facilitator can give a hint and note it in the timeline).

**Stretch:** run a second scenario one week later and compare the detection and mitigation times.

## Exercise 6: Postmortem and action items

**Task:**

1. Write the postmortem of the game day from your template, based on your timeline. The facilitator now tells you the real cause; record it and compare it to what you believed during the drill.
2. Create at least five action items as issues in your tracker (Azure DevOps Boards or the repo's issue list), each with owner, priority and due date, and link them from the postmortem.
3. Implement at least one action item now and update the affected runbook or alert.
4. Tick the **Done** box in the week file, add an entry to the ops journal and push the repo.

**Done when:**

- The postmortem is in `docs/postmortems/` with all template sections complete.
- Five or more linked issues exist, and at least one is already closed with a commit.
- The runbook for the scenario you met has changed because of what you learned.

**Hints:**

- Good action items: a missing alert, a faster detection path, a runbook step, a guardrail (for example a disk alert at 80%), or an automated rollback.
- Weak action items: "be more careful", "monitor better".

**Stretch:** present the postmortem to a colleague in 10 minutes and note which questions they ask.

---

## Facilitator appendix: do not read before Exercise 5

Stop here if you are the person who will take part in the drill. The rest of this file is for the facilitator (a colleague, or a script run by someone else). If you have no one to help, ask Claude to run the scenario for you without telling you what it does.

### Facilitator guide

1. **Before:** make sure the learner has a fresh PostgreSQL backup, a known-good Git state in the GitOps repo and a working notification channel. Agree the time box and the stop word. Put the scripts below in `runbooks/gameday/` in a place the learner does not browse, or run them from your own machine.
2. **Start:** announce only the start time and that a drill is running. Do not say which scenario.
3. **Run:** execute exactly one scenario script. Note the time of injection; this is the real start of the timeline.
4. **During:** do not help unless the learner is stuck for 15 minutes; then give a hint and note it. Watch whether the alert fired, how long it took, and whether the learner mitigated before diagnosing.
5. **Undo:** each script has an undo section. Run it when the learner has mitigated, or at the end of the time box.
6. **Debrief:** reveal the cause, compare with the learner's timeline, and ask: which alert helped, which was missing, what did the runbook not say?

Common rules for all scenarios: set the variables at the top to match the lab, run them only against the lab cluster, and read each script yourself first. The names below are placeholders. They are not tested against your cluster, so adapt and dry-run the commands (without the destructive step) before the drill.

### Scenario 1: bad config rollout

A wrong database host is committed to the GitOps repo, so Argo CD rolls out a version that cannot reach the database.

```bash
#!/usr/bin/env bash
set -euo pipefail
GITOPS_REPO=~/src/MyGitHubRepos/devops-platform-lab # local clone of the GitOps repo
VALUES_FILE=k8s/blazor-app/values.yaml # the file that holds the DB host setting
# Inject: change the DB host to a name that does not resolve
cd "$GITOPS_REPO"
cp "$VALUES_FILE" /tmp/values.before
sed -i 's/^\(\s*dbHost:\s*\).*/\1postgres-does-not-exist/' "$VALUES_FILE"
git diff --stat
git commit -am "chore: update database host" && git push
date -u +"injected at %H:%M UTC"
```

Undo: `git revert` the commit and push, or restore the value from `/tmp/values.before`. Expected learner path: error-rate alert, `kubectl logs` shows connection failures, "what changed?" points to the last Argo CD sync, mitigation is a Git revert (not a manual edit that Argo CD would undo).

### Scenario 2: full disk

A ballast file fills most of the node's free space and triggers disk pressure.

```bash
#!/usr/bin/env bash
set -euo pipefail
# Run on the Pi as a user with sudo. Leaves about 2 GiB free.
FREE_KB=$(df --output=avail -k /var/tmp | tail -n 1)
BALLAST_KB=$(( FREE_KB - 2*1024*1024 ))
[ "$BALLAST_KB" -gt 0 ] || { echo "not enough free space to leave 2 GiB"; exit 1; }
sudo fallocate -l "${BALLAST_KB}K" /var/tmp/gameday-ballast
df -h /var/tmp
date -u +"injected at %H:%M UTC"
```

Undo: `sudo rm /var/tmp/gameday-ballast`. Note: kubelet's eviction thresholds depend on the node's filesystem layout; if nothing visible happens, lower the free space left. Expected learner path: a disk alert (if one exists; if not, that is the finding), pods evicted or pending, `df -h` and `du` find the ballast, mitigation is freeing space.

### Scenario 3: expired certificate

The TLS secret of the ingress is replaced by a certificate that expired in the past.

```bash
#!/usr/bin/env bash
set -euo pipefail
# Needs the faketime package: sudo apt install faketime
NS=blazor-app
SECRET=blazor-app-tls
HOST=app.lab.example
kubectl -n "$NS" get secret "$SECRET" -o json \
  | jq 'del(.metadata.resourceVersion,.metadata.uid,.metadata.creationTimestamp,.metadata.managedFields)' \
  > /tmp/tls-secret.backup.json
faketime '5 days ago' openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout /tmp/gd.key -out /tmp/gd.crt -subj "/CN=$HOST"
kubectl -n "$NS" create secret tls "$SECRET" --cert=/tmp/gd.crt --key=/tmp/gd.key \
  --dry-run=client -o yaml | kubectl apply -f -
date -u +"injected at %H:%M UTC"
```

Undo: `kubectl apply -f /tmp/tls-secret.backup.json`. Caveat: if a controller (cert-manager, SOPS, Argo CD self-heal) owns the secret, it may restore it by itself; that is itself a finding. Expected learner path: users see certificate errors, `openssl s_client -connect <host>:443 -servername <host> </dev/null | openssl x509 -noout -dates` shows the expiry, and mitigation is restoring or renewing the certificate.

### Scenario 4: crashlooping dependency

The PostgreSQL container is started with an invalid argument, so it crash-loops (data is not touched).

```bash
#!/usr/bin/env bash
set -euo pipefail
NS=db
STS=postgres   # a StatefulSet; adapt if you use a Deployment or an operator
kubectl -n "$NS" get statefulset "$STS" -o yaml > /tmp/postgres-sts.backup.yaml
kubectl -n "$NS" patch statefulset "$STS" --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args","value":["--gameday-invalid-flag"]}]'
date -u +"injected at %H:%M UTC"
```

Undo: remove the added `args` entry again with a JSON patch (`{"op":"remove","path":"/spec/template/spec/containers/0/args"}`), or let Argo CD self-heal and sync the application. Expected learner path: the app reports database errors, `kubectl get pods` shows `CrashLoopBackOff` for PostgreSQL, `kubectl logs --previous` shows the bad flag, and the mitigation is reverting the change. Check afterwards that the database accepts connections and the app recovers.
