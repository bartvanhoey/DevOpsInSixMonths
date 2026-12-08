[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](../week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](../week-01-notes.md)

# Week 1 - Google SRE book, chapter 1: Introduction

My reading notes on [this chapter](https://sre.google/sre-book/introduction/) of *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google).

SRE is a discipline that incorporates aspects of software engineering and applies them to infrastructure and operations problems. The main goals are to create scalable and highly reliable software systems. SRE is what happens when you ask a software engineer to design an operations team.

The SRE team is responsible for availability, latency, performance, efficiency, change management, monitoring, emergency response, and capacity planning.

## SRE Team Composition

At Google, 50-60% of an SRE team are regular Google software engineers. The other 40-50% are candidates who come close to the software engineering hiring bar and also have skills that are useful for SRE but rare among software engineers.
By far, UNIX system internals and networking (Layer 1 to Layer 3) are the most important skills for SREs.

In other words, because SREs are software engineers, they are expected to write code to automate tasks that would otherwise be done manually by operations teams. This is a key difference between traditional operations teams and SREs.

## SRE Principles

Google's rule of thumb is that SREs should spend no more than 50% of their time on operational work. The other 50% of their time should be spent on engineering work, such as writing code to automate tasks, improving system reliability, and developing new features.

the SRE approach to running large-scale systems has many advantages over traditional operations approaches. SREs are able to identify and fix problems more quickly, and they are able to build more reliable systems that can handle large amounts of traffic.

Challenges for SREs. One continuous challenge is hiring and retaining SREs. The demand for SREs is high, and the supply of qualified candidates is low. This can make it difficult for organizations to find and retain the talent they need to build and maintain reliable systems.

## SRE Postmortems

Postmortems are a key part of the SRE approach to incident management. Postmortems are used to identify the root cause of incidents and to develop strategies for preventing similar incidents in the future. Postmortems are typically conducted after an incident has been resolved, and they involve a detailed analysis of the incident, including what happened, at what time did it happen, why it happened, and what can be done to prevent it from happening again. Importantly, postmortems are blameless, meaning that they focus on the problem and not on assigning blame to individuals. This helps to create a culture of learning and continuous improvement.

## Monitoring

Email alerting is not an effective solution: a system that requires a human to read an email and decide whether or not some type of action needs to be taken in response is fundamentally flawed.

Monitoring should never require a human to interpret any part of the alerting domain. Instead, software should do the interpreting, and humans should be notified only when they need to take action

Alerts: a human should take action immediately, and the alert should be actionable.
Tickets: a human should take action within a reasonable time frame, and the ticket should be actionable.
Logging: No one needs to look at this information, but it is recorded for diagnostic or forensic purposes.

## Emergency Response

MTTR: Mean Time To Recovery (MTTR) is a key metric for measuring the effectiveness of an organization's incident response process. MTTR is calculated by taking the total time spent on incidents and dividing it by the number of incidents. A lower MTTR indicates that an organization is able to respond to incidents more quickly and effectively.

Google SRE relies on on-call playbook, in addition to exercise and training, to ensure that SREs are prepared to respond to incidents quickly and effectively. The on-call playbook is a set of procedures and guidelines that SREs follow when responding to incidents. It includes information on how to identify and diagnose incidents, how to communicate with stakeholders, and how to escalate incidents when necessary.

## Change Management

Change management is a critical aspect of SRE, as it helps to ensure that changes to systems and applications are made in a controlled and predictable manner.

SRE has found that 70% of outages are due to change in a live system. Best practices in this domain use automation to reduce the risk:

- Implementing progressive rollouts and canary releases to minimize the impact of changes on users.
- Quickly identifying and resolving issues that arise from changes.
- Quickly rolling back changes if issues are detected.

This trio of practices and removing humans from the loop is the best way to reduce the risk of outage in a live system.

## Provisioning

Provisioning is the process of setting up and configuring the infrastructure and resources needed to run applications and services. This includes tasks such as creating virtual machines, configuring networks, and installing software.
