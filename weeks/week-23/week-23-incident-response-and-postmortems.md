[Overview](../../README.md) | [My notes](week-23-notes.md) | [Exercises](week-23-exercises.md) | [← Week 22](../week-22/week-22-slis-slos-and-error-budgets.md) | [Week 24 →](../week-24/week-24-release-safety.md)

# Week 23 - Incident response and postmortems

*Phase 5: SRE practice (Weeks 22-26)*

- [ ] **Done**

**Goal:** Handle an incident calmly with clear roles and communication, fix first and understand later, and turn what happened into lasting improvements through a blameless postmortem.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-23-exercises.md](week-23-exercises.md); your results and write-ups go in [week-23-notes.md](week-23-notes.md).

**Reading:**

- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): the chapters [Managing Incidents](https://sre.google/sre-book/managing-incidents/), [Emergency Response](https://sre.google/sre-book/emergency-response/) and [Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/).
- *[The Site Reliability Workbook](https://sre.google/workbook/table-of-contents/)* (Google, free online): the chapters on [Incident Response](https://sre.google/workbook/incident-response/) and [Postmortem Culture](https://sre.google/workbook/postmortem-culture/).
- The Google SRE book's chapter on [Being On-Call](https://sre.google/sre-book/being-on-call/), for the sustainable-load argument.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Severity, on-call and incident roles | 1 h | 1 |
| 2 | Lifecycle, communication and runbooks | 1.5 h | 2 + 3 |
| 3 | Blameless postmortems | 1.5 h | 4 (template) |
| 4 | Game day preparation | 1 h | 5 (prepare) |
| 5 (weekend) | Game day, postmortem and action items | 2-3 h | 5 + 6 + deliverable |

## Session 1: Severity, on-call and roles (Exercise 1)

- **Severity levels** decide who is woken up and how fast. Keep them few and based on user impact, not on how scary the cause is. A workable set for a small team:

| Level | Meaning | Example | Response |
| --- | --- | --- | --- |
| SEV1 | Main service down or data at risk | App unreachable, database corrupt | Page now, any hour; incident commander named |
| SEV2 | Major degradation for many users | Error budget burning at page-level rate | Page in working hours (or on-call), start incident |
| SEV3 | Minor impact or a workaround exists | One feature slow, one node down but capacity OK | Ticket, handle next working day |

- **On-call basics:**
  - **Rotation:** one primary, ideally a secondary; a week at a time is common. A single person on call permanently is a risk, not a rotation.
  - **Handoff:** a short written note at the end of each shift: open issues, flaky alerts, recent changes.
  - **Paging etiquette:** acknowledge fast, say in the channel that you are on it, escalate early when stuck. Asking for help is expected.
  - **Sustainable load:** a page that needs no human action is a bug in the alert. Track pages per shift; the SRE book's guidance is that too many incidents per shift leaves no time to fix causes.
  - **Lab version:** you are a team of one. Write the rotation and the escalation anyway, and play the roles one at a time during a drill (or ask a colleague to join).
- **Roles in an incident** (small incidents: one person wears several hats, but name the hats):
  - **Incident commander (IC):** coordinates, decides, delegates. Does not type the fix.
  - **Ops lead / responders:** investigate and apply mitigations.
  - **Communications:** posts status updates on a fixed rhythm.
  - **Scribe:** keeps the timeline with timestamps while it happens.

**Write down:** your SEV table for the lab and who plays which role.

## Session 2: Lifecycle, communication, runbooks (Exercises 2 and 3)

- **Lifecycle:** detect, triage, mitigate, communicate, resolve, learn.
  - **Detect:** an alert from week 21/22, or a user report. Note the time of the first sign, not only of the first page.
  - **Triage:** how bad, who is affected, what changed recently? Set the severity. "What changed?" (deployments in Argo CD, config, certificates, disk) explains most incidents.
  - **Mitigate before you find the root cause.** Roll back, restart, fail over, scale, disable the feature flag. Restoring users' service comes first; understanding comes after, with the evidence you kept.
  - **Communicate** on a rhythm (for example every 30 minutes for SEV1) even when the message is "no change".
  - **Resolve:** confirm with the SLI, not with a feeling. Watch the dashboard for a while.
  - **Learn:** a postmortem for every SEV1/SEV2 and for any incident that burns a large share of budget (your policy from week 22).
- **Status update format:** what we know, what users see, what we are doing, when the next update comes. Example:

```text
14:20 UTC - SEV2 - Blazor app returns errors for about 30% of requests since 14:05.
Cause not confirmed; a deployment at 14:02 is the main suspect.
Action: rolling back to the previous version. Next update at 14:50 or earlier.
```

- **Timeline discipline:** write times in UTC (or one fixed zone) and record observations and actions separately ("14:07 alert fired" is an observation, "14:12 rolled back" is an action).
- **Runbooks.** A good runbook is linked from the alert, short and written for a tired person at 3 a.m.:
  - Starts with what the alert means and how to confirm it is real.
  - Lists the first checks as copy-paste commands.
  - Gives mitigation options in order of safety, each with how to verify it worked.
  - Says when and whom to escalate to.
  - Has an owner and a "last tested" date.
- **A bad runbook** says "investigate the logs", needs knowledge only its author has, is out of date, or lives in a place you cannot reach during the outage (do not host the runbook only on the cluster that is down). Keep them in Git, in `runbooks/`, and make them readable from your phone or from the Pi's local checkout.
- **Pitfalls:** debugging for an hour while nobody knows you are on it; changing several things at once so you cannot tell what helped; no timeline, so the postmortem is a guess.

**Write down:** the runbook for your most likely alert (use the week 21 alerts), following the structure above.

## Session 3: Blameless postmortems (Exercise 4)

- **Blameless** means: people acted sensibly with the information they had at the time. The question is "why did the system make this the easy mistake?", not "who did it?". Blame teaches people to hide things; blamelessness teaches the organisation.
- **Template:**
  - **Summary:** two or three sentences, readable by a manager.
  - **Impact:** who was affected, for how long, how many failed requests, how much error budget was burned.
  - **Timeline:** timestamps of detection, key actions, mitigation, resolution.
  - **Root causes and contributing factors:** usually several, technical and organisational.
  - **What went well, what went badly, where we got lucky.** "Lucky" items are future incidents.
  - **Action items:** each with an owner, a priority and a due date, tracked as issues. Prefer actions that remove a class of problem (automation, guardrails) over "be more careful".
  - **Lessons learned and detection/mitigation metrics:** time to detect, time to mitigate, time to resolve. These feed your DORA "time to restore".
- **The 5 whys and its limits:** asking why repeatedly is a fine start, but it suggests one linear chain and one root cause. Real incidents have several interacting contributing factors (a risky deploy, a missing alert, an unclear runbook, a full disk). List them side by side. Stop when the answer would be an action you can take, and avoid stopping at "human error".
- **Review and share:** have someone not involved read it; then share it with the people who use the service. Track the action items to completion: a postmortem without follow-up is theatre.

**Write down:** the postmortem template as a file in the repo (`docs/postmortem-template.md`).

## Session 4: Game day preparation (Exercise 5, preparation)

- **Game day:** a planned exercise in which a failure is introduced on purpose and the team responds as to a real incident. You train the response, test the runbooks and find the gaps in monitoring while the stakes are low.
- **Why the learner should not know the scenario:** if you wrote the failure, you already know the answer and cannot practice triage. Have a colleague run it, or use the scenario scripts in the facilitator appendix of the exercises file. Do not read the appendix before the drill; only prepare the rest.
- **Ground rules:**
  - Lab only, never at work or on production.
  - A fixed time box (for example 60 minutes) and a "stop" word that ends the drill.
  - Every scenario has an undo that the facilitator knows. Have a backup of your PostgreSQL data before you start (week 14 backups).
  - Everything you do goes into a timeline, as in a real incident.
- **Prepare:** pick a start time, print or open your SEV table and runbooks, check that Grafana, Alertmanager and your notification channel work, and write down your starting steady state (the SLI, all pods running).

**Write down:** the checklist you will use to prepare the lab for a drill.

## Session 5 (weekend): Game day, postmortem, action items (Exercises 5 and 6)

- **Run the drill.** The facilitator triggers one scenario without telling you which. You play incident commander, responder and scribe. Follow the lifecycle: detect from alerts, triage, mitigate before root cause, post status updates in a notes file or a chat channel as if for real, resolve and verify with the SLI.
- **Debrief the same day** while memories are fresh: was the alert useful? Did the runbook help? What took longest? What would you check first next time?
- **Write the postmortem** from the template, with a real timeline. Aim for at least five action items, each an issue in your tracker (Azure DevOps Boards or the repo's issue list) with an owner and a due date.
- **Fix at least one item** now, preferably the one that would have shortened detection or mitigation, and add its result to the runbook.
- **Update the ops journal** and the incident count in your notes.

## Deliverable

A runbook set in `runbooks/` (at least the alerts of weeks 21 and 22 plus the scenarios you met), a postmortem of a game day incident written from the template, and its action items tracked as issues.

## What you should be able to explain at the end of the week

- Why you mitigate before you find the root cause, and what the roles in an incident are.
- What a good runbook looks like and what makes a status update useful.
- What "blameless" means in practice, and why "5 whys" alone is not enough.
- How the game day went, what you changed because of it, and how long detection and mitigation took.

---

[Overview](../../README.md) | [My notes](week-23-notes.md) | [Exercises](week-23-exercises.md) | [← Week 22](../week-22/week-22-slis-slos-and-error-budgets.md) | [Week 24 →](../week-24/week-24-release-safety.md)
