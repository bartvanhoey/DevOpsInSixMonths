[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](../week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](../week-01-notes.md) | [Exercises](../week-01-exercises.md#exercise-3-dora-baseline-from-azure-devops)

# Week 1 - DORA baseline from Azure DevOps

My write-up of [Exercise 3](../week-01-exercises.md#exercise-3-dora-baseline-from-azure-devops): the four DORA metrics for one real service, computed from my Azure DevOps Server's pipeline runs, and written down in `docs/dora-baseline.md` in the `devops-platform-lab` repo.

**Service:** one internal app at work.

**Pipeline:** its production pipeline. I leave the service name, server URL and definition id out of both repos on purpose: they belong to my employer, not to a public learning repo. I keep them outside Git, so I can measure the same pipeline again in week 26.

## Step 1: create a personal access token

1. In Azure DevOps, click your profile picture → _Security_ → _Personal access tokens_.
2. Click _New Token_, give it a name and a short expiry date, and pick these scopes:
   - **Build:** Read
   - **Code:** Read
3. Click _Create_ and copy the token right away. It's only shown once.

**Why:**

- The exercise asks for read access to builds and code. Build → Read covers the `builds` and `builds/{id}/changes` calls in the steps below; Code → Read lets me look up a commit in the repository when a number looks odd.
- Read-only means a leaked token can't change anything, and a short expiry limits how long a leak matters.
- The token goes in my password manager, and into the shell with `read -s` in step 2. Never in a file in Git.

## Step 2: set the variables and find the `api-version` => 5.1

```bash
read -s -p "PAT: " ADO_PAT && echo
export ADO_PAT
export ADO_URL="https://Server-Name/Collection/ProjectName"
export PIPELINE_DEFINITION_ID="123"   # definition id of the production pipeline

# ask for a version that can't exist: the error names the newest one the server supports
curl -s -u ":$ADO_PAT" "$ADO_URL/_apis/build/builds?\$top=1&api-version=99.0" | grep -oE '"message":"([^"\\]|\\.)*"'

export ADO_API="5.1"
```

**Output:**

"message":"Die angeforderte REST-API-Version von \"99.0\" liegt außerhalb des gültigen Bereichs für diesen Server. Die neueste von diesem Server unterstützte REST-API-Version ist 5.1."

**Why:**

- Each Azure DevOps Server version supports its own range of REST `api-version`s. I find my server version under _Help → About_ in the web UI and look up the matching `api-version` in Microsoft's REST API docs, instead of copying an example written for the cloud service.
- The variables keep the token, URL, definition id and api-version in one place, so the later steps work without editing. I set them once per terminal; they last until I close it.
- `read -s` reads the token without showing it, so it never lands in `~/.bash_history` or in a screenshot. `-u ":$ADO_PAT"` needs the colon: curl reads `user:password`, so the token is the password with an empty user. Without the colon, curl takes the token as the user name and asks `Enter host password`.
- `api-version=99.0` doesn't exist, so the server answers with an error that names the newest version it supports. `grep -oE` pulls just the `"message"` out of the JSON. Then I set `ADO_API` to that version.
- `\$top` has a backslash so the shell doesn't treat `$top` as a variable.

## Step 3: pull the last 100 completed runs

```bash
mkdir -p ~/dora-data && cd ~/dora-data
curl -s -u ":$ADO_PAT" \
  "$ADO_URL/_apis/build/builds?definitions=$PIPELINE_DEFINITION_ID&statusFilter=completed&\$top=100&api-version=$ADO_API" \
  | jq '.value | map({id, result, startTime, finishTime, sourceVersion})' > builds.json
jq 'length' builds.json
jq 'group_by(.result) | map({result: .[0].result, runs: length})' builds.json
jq '[first.finishTime, last.finishTime]' builds.json
```

**Output:**

```bash
your-username@machine-name:~/dora-data$ curl -s -u ":$ADO_PAT"   "https://Devops_Server/Collection/RepoName/_apis/build/builds?definitions=$PIPELINE_DEFINITION_ID&statusFilter=completed&\$top=100&api-version=5.1"   | jq '.value | map({id, result, startTime, finishTime, sourceVersion})' > builds.json
your-username@machine-name:~/dora-data$ jq 'length' builds.json
100
your-username@machine-name:~/dora-data$ jq 'group_by(.result) | map({result: .[0].result, runs: length})' builds.json
[
  {
    "result": "canceled",
    "runs": 1
  },
  {
    "result": "failed",
    "runs": 2
  },
  {
    "result": "succeeded",
    "runs": 97
  }
]
your-username@machine-name:~/dora-data$ jq '[first.finishTime, last.finishTime]' builds.json
[
  "2026-11-25T12:17:33.0681609Z",
  "2026-11-17T08:34:52.4071284Z"
]
```

**Why:**

- `statusFilter=completed` skips runs that are still queued or running, and `$top=100` asks for the latest 100.
- `jq` keeps only the fields I need. `result` is `succeeded`, `failed`, `partiallySucceeded` or `canceled`.
- `~/dora-data` is outside the lab repo, so the raw data never ends up in Git. Only the computed table is committed.
- The last three commands give me the sample size, the mix of results and the period measured (the newest and the oldest run), which all go in the baseline table.
- If the pipeline builds and deploys in one run, a successful run counts as a deployment. I say so in the table, as the exercise's hint allows.

## Step 4: deployment frequency

```bash
jq '
  def ts: sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601;
  [.[] | select(.result == "succeeded") | .finishTime | ts]
  | {deployments: length, weeks: (((max - min) / 604800) * 10 | round / 10)}
  | .per_week = ((.deployments / .weeks) * 10 | round / 10)
' builds.json

jq '
  def ts: sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601;
  [.[] | select(.result == "succeeded") | .finishTime | ts | strftime("%G-W%V")]
  | group_by(.) | map({week: .[0], deployments: length})
' builds.json
```

**Output:**

```bash
{
  "deployments": 97,
  "weeks": 1.2,
  "per_week": 80.8
}
[
  {
    "week": "2026-W47",
    "deployments": 41
  },
  {
    "week": "2026-W48",
    "deployments": 56
  }
]
```

**Why:**

- Deployment frequency is successful production runs per week. The first command divides the number of successful runs by the number of weeks between the oldest and the newest one.
- `def ts` is a small jq function. Azure DevOps writes times with fractional seconds, such as `2026-11-20T10:15:30.1234567Z`, and `fromdateiso8601` only accepts whole seconds, so `sub` cuts the fraction off first. The result is seconds since 1970, and `604800` is the number of seconds in a week.
- The second command shows deployments per ISO week (`%G-W%V`, for example `2026-W47`), so I can see whether deploys are regular or come in bursts. Weeks without a deploy don't show up in that list.
- If all successful runs fall in the same week, `weeks` is 0 and the division fails, and with no successful runs at all `max - min` fails. Then the sample is too small for a weekly rate, and I write down the count and the period instead.

## Step 5: lead time for changes

```bash
cd ~/dora-data
for id in $(jq -r '.[] | select(.result == "succeeded") | .id' builds.json); do
  curl -s -u ":$ADO_PAT" \
    "$ADO_URL/_apis/build/builds/$id/changes?\$top=100&api-version=$ADO_API" \
    | jq --argjson id "$id" '{id: $id, first_commit: (.value | map(.timestamp) | min)}'
done | jq -s '.' > changes.json
jq 'length' changes.json

jq -n --slurpfile b builds.json --slurpfile c changes.json '
  def ts: sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601;
  def median: sort | if length == 0 then null elif length % 2 == 1 then .[length / 2 | floor] else (.[length / 2 - 1] + .[length / 2]) / 2 end;
  [ $c[0][] | select(.first_commit != null) as $ch
    | ($b[0][] | select(.id == $ch.id)) as $run
    | (($run.finishTime | ts) - ($ch.first_commit | ts)) / 3600 ]
  | {runs: length, median_hours: (median | if . then (. * 10 | round / 10) else null end)}
'
```

**Output:**

```bash
{
  "runs": 97,
  "median_hours": 0.5
}
```

**Why:**

- Lead time is the median time from the first commit in a run to the run finishing. `sourceVersion` in `builds.json` is only the last commit, so I need a second call per run: the `changes` endpoint lists the commits that went into that run since the previous one.
- The loop calls it for every successful run, keeps the oldest commit time, and `jq -s` collects the results into one array in `changes.json`.
- `--slurpfile` loads both files into the second `jq`, which matches each run to its first commit by `id` and converts the difference to hours.
- `def median` sorts the values and takes the middle one, or the average of the two middle ones when the count is even. The median, not the average: one commit that sat on a branch for a month would drag the average up and hide what a normal change takes.
- Runs without new commits (a manual rerun) have no changes, so `first_commit` is `null` and they're left out.
- The commit time is when the commit was made, not when it was pushed. It's an approximation, and I say so in the table.

## Step 6: change failure rate

```bash
jq '
  map(select(.result == "succeeded" or .result == "failed"))
  | {runs: length, failed: (map(select(.result == "failed")) | length)}
  | .rate_percent = (.failed * 100 / .runs | round)
' builds.json
```

**Output:**

```bash
{
  "runs": 99,
  "failed": 2,
  "rate_percent": 2
}
```

**Why:**

- Change failure rate is failed or rolled-back production runs divided by all production runs.
- `canceled` runs are left out: someone stopped them, so they're neither a deployment nor a failure. I decide whether `partiallySucceeded` counts as a failure for this pipeline, and say so in the table.
- A failed pipeline isn't the same as a deployment that broke production. A deploy that succeeded and was then rolled back or hotfixed isn't visible in this data at all. That's a gap to write down.

## Step 7: time to restore

```bash
jq '
  def ts: sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601;
  def median: sort | if length == 0 then null elif length % 2 == 1 then .[length / 2 | floor] else (.[length / 2 - 1] + .[length / 2]) / 2 end;
  map(select(.result == "succeeded" or .result == "failed") | .t = (.finishTime | ts))
  | sort_by(.t) as $runs
  | [ range(0; $runs | length) as $i
      | select($runs[$i].result == "failed" and ($i == 0 or $runs[$i - 1].result != "failed"))
      | ($runs[$i + 1:] | map(select(.result == "succeeded")) | first) as $fix
      | select($fix != null)
      | ($fix.t - $runs[$i].t) / 3600 ]
  | {failures: length, median_hours: (median | if . then (. * 10 | round / 10) else null end)}
' builds.json
```

**Output:**

```bash
{
  "failures": 2,
  "median_hours": 0.9
}
```

**Why:**

- Time to restore is the time from a failed run to the next successful one. The exercise calls it an approximation: real time to restore starts when users are affected, and that isn't in the pipeline data.
- The runs are sorted by finish time. For each failure, `$fix` is the first successful run after it, and the difference is converted to hours.
- Only the first failure of a streak counts (`$runs[$i - 1].result != "failed"`): three failed retries in a row are one outage, not three.
- A failure with no successful run after it yet is left out, because it hasn't been restored.

## Step 8: write `docs/dora-baseline.md`

```bash
cd ~/src/MyGitHubRepos/devops-platform-lab
cat > docs/dora-baseline.md <<'EOF'
# DORA baseline

Service: SERVICE. Pipeline: PIPELINE (definition id ID).
Period: FROM to TO. Sample: N completed runs.

| Metric | Value | How I measured it |
|---|---|---|
| Deployment frequency | X per week | Successful runs of the production pipeline per week, over the period above. |
| Lead time for changes | X hours (median) | First commit in each successful run (builds/changes API) to the run finishing. |
| Change failure rate | X % | Failed runs / succeeded + failed runs. Canceled runs left out. |
| Time to restore | X hours (median) | First failed run of a streak to the next successful run. An approximation. |

## Gaps

- WHAT IS MISSING, AND HOW I WILL START COLLECTING IT.
EOF
git add docs/dora-baseline.md
git commit -m "Add DORA baseline"
```

**Why:**

- The exercise's "Done when": a table with the four metrics, the period, the sample size and a "how I measured it" line for each, plus a sentence for every metric I couldn't measure. I replace the capitals with my numbers before committing.
- The gaps matter as much as the numbers. If rollbacks, hotfixes or incidents aren't recorded anywhere, that's a finding: I write down how I'll start recording them, for example in the ops journal from Exercise 5.
- These numbers are for my own progress and for finding bottlenecks, not for comparing people. In week 26 I measure again the same way and compare.

## Re-measure with one script

Steps 3 to 7 are in one script in the lab repo, `scripts/dora-baseline.sh`, with the shared jq definitions (`ts`, `median` and the four metrics) in `scripts/dora.jq`. It fetches all completed runs in a time window instead of the last 100, follows the continuation token for paging, and prints the Markdown table for `docs/dora-baseline.md`. How to run it, all options and troubleshooting are in the manual in the lab repo: `runbooks/measure-dora.md`.

```bash
cd ~/src/MyGitHubRepos/devops-platform-lab
export ADO_URL="https://Server-Name/Collection/ProjectName"
export PIPELINE_DEFINITION_ID="123"
DAYS=90 BRANCH=refs/heads/main scripts/dora-baseline.sh   # asks for the PAT

# recompute from saved data, without calling the server again
scripts/dora-baseline.sh --no-fetch ~/dora-data/2026-12-09
```

**Why:**

- In week 26 I measure again. With one script the method can't drift between the two measurements, and it's one command instead of eight steps.
- `DAYS` sets a fixed window, so the sample no longer depends on how busy the pipeline was. `BRANCH` keeps PR and feature-branch runs out, which matters if the production pipeline also runs for those.
- The raw data goes to `~/dora-data/<date>/`, outside the repo, as in step 3. `--no-fetch` reruns the calculation on that data.
- One small change from the steps above: deployment frequency divides by the exact number of weeks, not the number rounded to one decimal. For the baseline that gives about 83 instead of 80.8 per week.
- The gaps still need a human, so the script prints only the table. The gaps section I write myself.

## Check "Done when"

- [x] `docs/dora-baseline.md` in the lab repo has a table with the four metrics, the period measured, the sample size and a "how I measured it" line for each.
- [x] For every metric I couldn't measure, there's a sentence on what data is missing and how I'll start collecting it.
