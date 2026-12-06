[← Week 26 - Capstone and review](week-26-capstone-and-review.md) | [My notes](week-26-notes.md)

# Week 26 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for a rebuild, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-26-capstone-and-review.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Plan the rebuild and write the command sequence | 1 |
| 2 | Rebuild part 1: wipe, VPS, Pi and k3s | 2 |
| 3 | Rebuild part 2: Argo CD, secrets, observability and the app | 3 |
| 4 | Re-measure DORA and review the SLO | 4 |
| 5 | Postmortem-style review and cheat sheet | 5 |
| 6 | Next steps and the portfolio README | 5 |

## Exercise 1: Plan the rebuild and write the command sequence

**Task:**

1. Create `runbooks/rebuild.md` with the ordered sequence: prerequisites, VPS with Terraform and cloud-init, Pi flash and Ansible, k3s, Argo CD bootstrap, app of apps, secrets, observability, data restore, verification.
2. For every step list the exact command, where it runs (WSL2, Pi or VPS), what it needs (keys, tokens) and how to check that it worked.
3. List all state that lives outside Git and where its backup is: the SOPS/age key, the restic password, API tokens, the Terraform state location, the database backups.
4. Write the definition of done as checks you can run.
5. Make a final backup, copy it off the Pi and confirm you can read it from WSL2.

```bash
restic snapshots
restic check
git status && git log --oneline -n 5   # the repo is clean and pushed before you wipe anything
```

**Done when:**

- Someone else could follow `runbooks/rebuild.md` without asking you anything, and every step has a verify command.
- Every item of state outside Git has a documented backup that you have read once from another machine.
- The definition of done is a list of commands with expected results.

**Hints:**

- Check that the Terraform state backend does not live on the VPS you are going to destroy.
- Put the stopwatch rules in the file: when you start, when you stop and how you record surprises.

**Stretch:** add an estimated duration for each phase, to compare with the measured one.

## Exercise 2: Rebuild part 1, wipe, VPS, Pi and k3s

**Task:**

1. Start the stopwatch and a timeline file (time, step, result, surprise).
2. Destroy and recreate the VPS with Terraform and cloud-init.
3. Re-flash the Pi's SSD, boot it with cloud-init, and run the Ansible playbooks.
4. Install k3s with your documented command and check the node.
5. Whenever a step fails, record the cause and fix it in the repository or the runbook, then continue.

```bash
terraform -chdir=terraform destroy
terraform -chdir=terraform apply
ansible-playbook -i ansible/inventory.ini ansible/site.yml
kubectl get nodes -o wide
```

**Done when:**

- `kubectl get nodes` shows the node Ready from WSL2, with the expected k3s version.
- The timeline file has start and end times for each step and a list of surprises.
- Every fix made during the run is a commit or a runbook change, not only a terminal command.

**Hints:**

- Paths and playbook names above are examples; use the ones in your repo.
- Check the SSH host key warning after a re-flash: remove the old key with `ssh-keygen -R <host>`, after confirming the change is expected.
- Do not skip hardening because you are in a hurry.

**Stretch:** run the Ansible play twice and confirm the second run reports no changes.

## Exercise 3: Rebuild part 2, Argo CD, secrets, observability and the app

**Task:**

1. Install Argo CD with your documented command and apply the root application. Watch the applications appear and sync.
2. Provide the secrets decryption key as documented, and check that encrypted secrets become usable.
3. Wait for observability to sync, then check that the SLO recording rules, alerts and dashboards exist without any manual import.
4. Restore PostgreSQL from the off-Pi backup and start the app.
5. Run the checks from your definition of done. Stop the stopwatch and compute the total rebuild time and the time per phase.

```bash
kubectl -n argocd get applications
kubectl get pods -A
kubectl -n <monitoring-namespace> get prometheusrules   # if you use the operator
curl -sI https://<app-host>/ | head -n 1
```

**Done when:**

- All Argo CD applications are Synced and Healthy, and the app answers over HTTPS with data restored.
- A test alert reaches your notification channel.
- Total rebuild time and time per phase are in your notes, with a comparison to the RTO from week 25.

**Hints:**

- If an application is stuck, read its sync status and events in Argo CD first; ordering problems (CRDs before resources, ingress before certificates) are common.
- Fix ordering in Git (sync waves or the app structure), not by syncing apps by hand in a special order.

**Stretch:** run the bootstrap a second time in a scratch k3s (for example in WSL2 or a VM) using only the runbook, and time it.

## Exercise 4: Re-measure DORA and review the SLO

**Task:**

1. Recompute the four DORA metrics with the same method and data source as `docs/baseline.md`, and create `docs/dora-final.md` with a before/after table: metric, week 1 value, week 26 value, sample size, comment.
2. For each metric, say what changed it (for example automated deployment through Argo CD, canary, alerts) and whether the change is real or an artefact of the lab.
3. Review the SLO: budget spent in the last 30 days (including your experiments), alerts that fired, alerts that were noise, and one decision (keep, tighten or loosen the target) with the reason.
4. Compare the week 1 toil log with today.

```bash
# Reuse the script from week 1 (Exercise 3), for example:
./scripts/dora-baseline.sh > docs/dora-week26.md
```

**Done when:**

- The before/after table has all four metrics, or states precisely which could not be measured and why.
- The SLO review ends with a written decision.
- The toil comparison states minutes per week before and after.

**Hints:**

- If you wrote a script in week 1, rerun it unchanged; changing the method breaks the comparison.
- Small samples are fine, if you say so.

**Stretch:** add a one-paragraph hypothesis check: which metric did you expect to improve most in week 1, and did it?

## Exercise 5: Postmortem-style review and cheat sheet

**Task:**

1. Write `docs/postmortems/rebuild-review.md` from the week 23 template, treating the rebuild as an incident you ran on purpose: summary, impact (time versus RTO), timeline, contributing factors, what went well and badly, where you got lucky, action items with owners and dates.
2. Create issues for the action items and close at least two now.
3. Update the cheat sheet with the commands and queries you now use without looking, on at most one page.
4. Update the runbooks and the lab README with everything you learned.

**Done when:**

- The review has all template sections and every thing that broke is a contributing factor with an action item.
- At least two action items are closed with commits.
- The cheat sheet is one page and covers Linux, kubectl, Argo CD, Terraform, Ansible, PromQL, restic and the chaos tools.

**Hints:**

- Use your timeline file from Exercises 2 and 3 as the base; do not rely on memory.
- Phrase contributing factors as system conditions, not as personal mistakes.

**Stretch:** give the review to a colleague and note what they could not follow without you.

## Exercise 6: Next steps and the portfolio README

**Task:**

1. Write `docs/what-next.md`: certification choice with reasons (CKA/CKAD, AZ-400, LFCS; check the current curriculum of the one you pick), one thing to propose at work with the numbers behind it, one platform-engineering idea (a golden path template) and one idea for careful AI-assisted operations.
2. Rewrite the `devops-platform-lab` README as a portfolio page: what it is, an architecture overview, how to rebuild (link to `runbooks/rebuild.md`), measured results (rebuild time, DORA before and after, SLO), and links to the SLO document, postmortems and chaos write-ups.
3. Check that no secrets, tokens, private host names or employer information are in the repo.
4. Open the [final self-check in the README](../../README.md#final-self-check-what-i-can-do-after-26-weeks) and tick every item you can honestly do. For items you cannot, write a one-line plan.
5. Tick the **Done** box in the week file, add the last entry to the ops journal and push the repo.

**Done when:**

- A stranger can read the portfolio README in five minutes and understand what you built and what you measured.
- A search of the repo for tokens and passwords finds nothing.
- Every item of the final self-check is either ticked or has a plan.

**Hints:**

- `git grep -n -i -E "password|token|secret" -- . ':!*.md'` is a first, rough check; also review the Git history for anything that was ever committed, and rotate anything you find.
- Keep the README short and link to details.

**Stretch:** write a short blog post or talk outline about the rebuild: what you would tell yourself in week 1.
