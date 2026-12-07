[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](week-01-notes.md) | [Exercises](week-01-exercises.md#exercise-3-dora-baseline-from-azure-devops)

# Week 1 - What is the DORA baseline

DORA (DevOps Research and Assessment, the research team now at Google) found four metrics that together show how well a team delivers software: **deployment frequency, lead time for changes, change failure rate and time to restore**. The first two measure speed, the last two stability.

A DORA baseline is a first measurement of those four for one real service, before I change anything: where I stand today, and which of the four I can't measure yet.

| | Metric | Question |
| --- | --- | --- |
| Speed | Deployment frequency | How often do we ship to production? |
| Speed | Lead time for changes | How long does a commit take to reach production? |
| Stability | Change failure rate | What share of deployments break something? |
| Stability | Time to restore | When it breaks, how fast are we back? |

This week's job is a baseline: measure where one real service stands today, before the plan changes anything. In week 26 you measure again the same way, and the difference shows what the six months changed. So the important part is a method you can repeat. Good numbers don't matter.

DORA's main finding is that speed and stability go together. Teams that deploy often in small batches also fail less and recover faster. The four metrics let you check that claim against your own work.

## Where the data comes from

Your Azure DevOps Server already records most of this. Every pipeline run has a result (succeeded / failed), a start and finish time, and the commit it built (`sourceVersion`). You pull it through the REST API:

1. **Find your `api-version`.** Azure DevOps Server (on-premises) supports older API versions than the cloud service, depending on its release (2020, 2022, …). Look up your server's version in its documentation. If you copy `7.1` from a cloud example, an older server rejects the call.
2. **Create a PAT** (personal access token) with read-only scopes: Build (Read) and Code (Read). Keep it in an environment variable (`read -s ADO_PAT` keeps it out of your shell history), never in a file in Git. Your `.gitignore` already ignores `.env`, but the safest place is not on disk at all.
3. **Pull the last 100 completed runs** of the production pipeline with `curl` and save them to `builds.json` with `jq`. Then compute the numbers from that file.

## How each metric maps to that data

| Metric | From the runs | The catch |
| --- | --- | --- |
| Deployment frequency | Count successful production runs, grouped by week (`jq` + `strftime("%G-W%V")`) | If the pipeline also builds non-production branches, filter on branch or stage. |
| Lead time | `finishTime` minus the commit time of the first commit in the run; take the median | The run only gives you the latest commit. For the first one you need the run's changes (`/builds/{id}/changes`) or the commits API, which is why the PAT needs Code (Read). |
| Change failure rate | Failed or rolled-back runs / all production runs | A failed build isn't the same as a deployment that broke production. Most failed runs never reached production. Say which definition you used. |
| Time to restore | Time from a failed run to the next successful one | Only an approximation. Real time to restore starts when users are hit, and that's usually recorded in an incident log, not the pipeline. |

Use the median, not the average. One run that waited over a long weekend would pull an average way up.

## The most important part: honesty about gaps

You probably can measure deployment frequency well, lead time reasonably, and the other two only roughly or not at all. That's an expected result, not a failure. For each metric you can't measure properly, the exercise wants one sentence on:

- **what data is missing.** For example: "production incidents aren't recorded anywhere, so I can't tell which deployments caused a failure."
- **how you'll start collecting it.** For example: "from now on I tag a run `caused-incident` and log the incident's start and end time in the ops journal."

Later weeks fill those gaps on purpose: alerting (week 21), incident response and postmortems (week 23), release safety (week 24).

## The deliverable

`docs/dora-baseline.md` in `devops-platform-lab`, with a table like this:

| Metric | Value | Period | Sample | How I measured it |
| --- | --- | --- | --- | --- |
| Deployment frequency | … / week | 2026-09-01 – 2026-12-06 | 100 runs | Successful runs of pipeline X on main |
| … | | | | |

Below the table, add the "missing data" sentences.

**Stretch:** a script that generates the table, so in week 26 you run one command instead of redoing it by hand.

## One warning

These numbers are for spotting bottlenecks in the process, never for ranking people. Once a metric becomes a target, people start optimizing the number instead of the delivery.

The step-by-step commands are in [week-01-dora-baseline-exercise.md](week-01-dora-baseline-exercise.md).
