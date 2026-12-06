[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](week-01-notes.md)

# Week 01 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-01-devops-and-sre-mindset-lab-and-dora-baseline.md).

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Pi 5 with Ubuntu Server, hardened | 2 |
| 2 | Tools in WSL2 and the lab repo | 2 |
| 3 | DORA baseline from Azure DevOps | 3 |
| 4 | Service inventory and toil log | 4 |
| 5 | Baseline report and ops journal | 1 + 5 |

## Exercise 1: Pi 5 with Ubuntu Server, hardened

**Task:**

1. Flash Ubuntu Server (64-bit, LTS) for Raspberry Pi to the SD card with Raspberry Pi Imager. In the imager settings set the hostname (for example `ubuntu-pi5`), a user, your SSH public key, and disable password login.
2. Boot it, give it a fixed IP (DHCP reservation on your router), and log in from WSL2 with `ssh`.
3. Harden it with your LinuxInSixMonths week 9 checklist: unattended upgrades, `ufw` (allow only SSH for now), no root login, no password login.
4. Record the facts below in your notes.

```bash
lsb_release -a            # Ubuntu version
uname -r                  # kernel
uname -m                  # expect aarch64
free -h                   # expect about 8 GB
findmnt /                 # root device: expect /dev/mmcblk0p2 (SD card)
stat -fc %T /sys/fs/cgroup   # expect cgroup2fs (cgroups v2)
cloud-init status         # expect "status: done"
```

**Done when:**

- `ssh ubuntu-pi5` works with your key and `ssh -o PubkeyAuthentication=no ubuntu-pi5` is refused.
- `sudo ufw status` shows it active with only SSH allowed.
- The seven commands above are in your notes with their output.

**Hints:**

- Add `ubuntu-pi5` to `~/.ssh/config` with `HostName`, `User` and `IdentityFile`.
- If cgroups are not v2, check the Ubuntu release you flashed; current Ubuntu releases use v2 by default.
- `sudo unattended-upgrade --dry-run -d` tests the upgrade config without installing anything.

**Stretch:** read `/var/log/cloud-init.log` and find where the imager's settings (hostname, SSH key) were applied.

## Exercise 2: Tools in WSL2 and the lab repo

**Task:**

1. Install these in WSL2, one by one: `kubectl`, `helm`, `terraform` (or `tofu`), `ansible`, `jq`, `yq`, `shellcheck`, `az`. Use each project's official install instructions for current versions.
2. Create the repo `devops-platform-lab` with this layout and a short README that says what each folder is for:

   ```text
   devops-platform-lab/
   ├── terraform/
   ├── ansible/
   ├── k8s/
   ├── apps/
   ├── observability/
   ├── runbooks/
   └── docs/
   ```

3. Add `docs/tool-versions.md` with the output of each tool's version command.

**Done when:**

- Every tool prints a version.
- `git log` in `devops-platform-lab` shows at least one commit, and `git status` is clean.

**Hints:**

- `kubectl version --client`, `helm version`, `terraform version`, `ansible --version`, `jq --version`, `yq --version`, `shellcheck --version`, `az version`.
- Git does not track empty folders; put a `.gitkeep` or a short `README.md` in each.

**Stretch:** write a small `scripts/check-tools.sh` (with `set -euo pipefail`) that exits non-zero when a tool is missing, and run `shellcheck` on it.

## Exercise 3: DORA baseline from Azure DevOps

**Task:** For one real service, work out what you can measure today.

1. Find your server's supported REST `api-version` in its documentation.
2. Create a personal access token with read access to builds and code. Store it in a password manager or an environment variable, never in a file in Git.
3. Pull the last 100 completed runs of the production pipeline and compute, as far as the data allows:
   - **Deployment frequency:** successful production runs per week.
   - **Lead time:** median time from the first commit in a run to the run finishing.
   - **Change failure rate:** failed or rolled-back production runs / all production runs.
   - **Time to restore:** time from a failed run to the next successful one (an approximation; say so).

A starting point, to adapt to your server's URL, project, definition id and api-version:

```bash
export ADO_URL="https://<your-server>/<collection>/<project>"
export ADO_PAT="..."     # keep out of shell history, for example via read -s ADO_PAT
curl -s -u ":$ADO_PAT" \
  "$ADO_URL/_apis/build/builds?definitions=<id>&statusFilter=completed&\$top=100&api-version=<version>" \
  | jq '.value | map({id, result, finishTime, sourceVersion})' > builds.json
```

**Done when:**

- `docs/dora-baseline.md` in the lab repo has a table with the four metrics, the period measured, the sample size and a "how I measured it" line for each.
- For every metric you could not measure, there is a sentence on what data is missing and how you will start collecting it.

**Hints:**

- `jq` can group by week: convert `finishTime` with `fromdateiso8601` and use `strftime("%G-W%V")`.
- If you only have builds and no release records, treat a successful run of the deploy stage as a deployment, and say so.
- A small sample is fine. Say how small it is.

**Stretch:** wrap the queries in a script that writes the table as Markdown, so you can rerun it in week 26.

## Exercise 4: Service inventory and toil log

**Task:**

1. Pick one real internal app and write `docs/service-inventory.md`: users, dependencies (database, other services, certificates, DNS), how it is built and deployed, who is called when it breaks, how you find out it is down today, and where its logs are.
2. Keep a toil log for the whole week in `docs/toil-log.md`: date, task, minutes, how often per week, and whether it could be automated.
3. At the end of the week rank the toil by total minutes per week.

**Done when:**

- The inventory answers all questions above, and any "I don't know" is listed as an open question.
- The toil log has at least 5 entries and a ranked top 3.

**Hints:**

- Typical toil: renewing certificates, restarting a stuck service, manual deployments, rotating logs, answering "is it down?" questions, creating users or access.
- Tick every entry against the toil traits: manual, repetitive, automatable, no lasting value, grows with the service.

**Stretch:** estimate the yearly hours of your top toil item and what a one-day automation would save.

## Exercise 5: Baseline report and ops journal

**Task:**

1. Write the one-minute answers to these questions in `docs/baseline.md`: what is the difference between DevOps and SRE, and what is toil.
2. In the same file, link or include the lab inventory (Exercise 1 and 2), the DORA table (3), the service inventory summary and top-3 toil (4).
3. Create `docs/ops-journal.md` with its first dated entry: what you did this week, what surprised you, what broke.
4. Tick the **Done** box in the week file and push the repo.

**Done when:**

- `docs/baseline.md` is complete and readable by someone who was not there.
- The ops journal has an entry for this week.

**Hints:**

- Keep it short. The baseline is meant to be compared with the same measurements in week 26.

**Stretch:** add a "hypotheses" section: which of the four DORA metrics do you expect to improve most by week 26, and why?
