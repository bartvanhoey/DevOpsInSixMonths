[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](../week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](../week-01-notes.md)

# Week 1 - Google SRE book, chapter 5: Eliminating Toil

My reading notes on [this chapter](https://sre.google/sre-book/eliminating-toil/) of *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google).

> "If a human operator needs to touch your system during normal operations, you have a bug. The definition of normal changes as your systems grow." Carla Geisser, Google SRE

SRE wants to spend its time on long-term engineering projects, not on operational work. Because "operational work" is easy to misread, Google uses a specific word for the bad kind: **toil**.

## Toil Defined

Toil is **not** just "work I don't like":

- **Overhead** is not toil: admin work not tied to running a production service, such as team meetings, setting goals (OKRs), snippets and HR paperwork.
- **Grungy work** is not toil when it has lasting value. Cleaning up a service's whole alerting configuration is grungy, but it isn't toil.

Toil is work tied to running a production service that tends to be:

| Trait | What it means |
| --- | --- |
| **Manual** | Hands-on human time, even when that time is spent running a script. |
| **Repetitive** | Done over and over. The first or second time is not toil; solving a new problem is not toil. |
| **Automatable** | A machine could do it just as well, or the need could be designed away. If human judgment is essential, it's probably not toil. |
| **Tactical** | Interrupt-driven and reactive, not strategy-driven. Handling pager alerts is toil. |
| **No enduring value** | The service is in the same state after the task as before it. |
| **O(n) with service growth** | The work grows linearly with service size, traffic or user count. A well-designed service can grow by an order of magnitude with no extra work beyond one-time effort to add resources. |

A task doesn't need all six traits. The more of them it has, the more likely it is toil.

## Why Less Toil Is Better

- Google's goal: keep toil **below 50%** of each SRE's time. The other 50%+ goes to engineering work that reduces future toil or adds service features (reliability, performance, utilization).
- Left unchecked, toil expands until it fills 100% of everyone's time.
- Reducing toil and scaling services is the "Engineering" in Site Reliability Engineering. It lets SRE scale **sublinearly** with service size.
- It's also a promise to new hires: SRE is not a typical Ops team.

## Calculating Toil

- **On-call sets a floor.** An SRE typically has one week primary and one week secondary on-call per cycle. In a 6-person rotation that's 2/6 = **33%** minimum toil; in an 8-person rotation, 2/8 = **25%**.
- **Top sources of toil**, in order: interrupts (non-urgent messages and emails), on-call (urgent) response, then releases and pushes.
- Google's quarterly surveys show an average of about **33% toil**, but with outliers from 0% to 80%. Excessive toil for an individual is a signal for managers to spread the load more evenly and find them good engineering projects.

## What Qualifies as Engineering?

Engineering work is novel, needs human judgment, produces a **permanent improvement**, and follows a strategy. It lets a team handle a bigger service, or more services, with the same staff.

SRE activities fall roughly into four categories:

1. **Software engineering**: writing or changing code, plus design and docs. Automation scripts, tools, frameworks, scalability and reliability features, more robust infrastructure code.
2. **Systems engineering**: configuring production systems with a lasting result from one-time effort. Monitoring setup, load balancing, server config, OS tuning, and consulting on architecture and productionization for dev teams.
3. **Toil**: repetitive, manual work directly tied to running a service.
4. **Overhead**: admin work not tied to running a service. Hiring, HR paperwork, meetings, bug queue hygiene, peer reviews, training.

At least 50% engineering, **averaged over a few quarters or a year**. Toil is spiky, so some quarters dip below. If the long-run average is well below 50%, the team needs to step back and find out what's wrong.

## Is Toil Always Bad?

No. Small amounts are fine and can even feel good: predictable, calming, low-risk, quick wins. Some toil is unavoidable in any engineering role. Toil becomes **toxic in large quantities**.

Too much toil hurts the individual:

- **Career stagnation**: too little project time slows your career. You can't make a career out of grunge.
- **Low morale**: everyone has a limit; too much leads to burnout, boredom and discontent.

And it hurts the SRE organization:

- **Creates confusion** about SRE being an engineering organization.
- **Slows progress**: feature velocity drops when SRE is busy firefighting.
- **Sets precedent**: if SRE accepts toil, Devs and other teams will push more of it (including work Devs should own) onto SRE.
- **Promotes attrition**: the best engineers leave for more rewarding work.
- **Causes breach of faith**: people who joined for project work feel cheated.

## Key Insights

- Toil is manual, repetitive, automatable, tactical, has no enduring value, and grows linearly with the service. Overhead and grungy-but-lasting work are not toil.
- Cap toil at 50% of an SRE's time; spend the rest on engineering that makes the service scale without adding people.
- Some toil is unavoidable and even fine in small doses, but in large amounts it hurts careers, morale and the whole team.
- Eliminate a bit of toil each week with good engineering: "Let's invent more, and toil less."
