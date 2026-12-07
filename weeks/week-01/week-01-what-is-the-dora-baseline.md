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
