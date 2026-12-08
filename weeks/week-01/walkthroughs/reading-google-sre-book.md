[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](../week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](../week-01-notes.md)

# Week 1 - Google SRE book: reading notes

Notes on *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google), the chapters assigned in week 1.

## Chapter 1: Introduction

SRE is a discipline that incorporates aspects of software engineering and applies them to infrastructure and operations problems. The main goals are to create scalable and highly reliable software systems. SRE is what happens when you ask a software engineer to design an operations team.

The SRE team is responsible for availability, latency, performance, efficiency, change management, monitoring, emergency response, and capacity planning.

### SRE Team Composition

At Google, 50-60% of an SRE team are regular Google software engineers. The other 40-50% are candidates who come close to the software engineering hiring bar and also have skills that are useful for SRE but rare among software engineers.
By far, UNIX system internals and networking (Layer 1 to Layer 3) are the most important skills for SREs.

In other words, because SREs are software engineers, they are expected to write code to automate tasks that would otherwise be done manually by operations teams. This is a key difference between traditional operations teams and SREs.

### SRE Principles

Google's rule of thumb is that SREs should spend no more than 50% of their time on operational work. The other 50% of their time should be spent on engineering work, such as writing code to automate tasks, improving system reliability, and developing new features.

the SRE approach to running large-scale systems has many advantages over traditional operations approaches. SREs are able to identify and fix problems more quickly, and they are able to build more reliable systems that can handle large amounts of traffic.

Challenges for SREs. One continuous challenge is hiring and retaining SREs. The demand for SREs is high, and the supply of qualified candidates is low. This can make it difficult for organizations to find and retain the talent they need to build and maintain reliable systems.

### SRE Postmortems

Postmortems are a key part of the SRE approach to incident management. Postmortems are used to identify the root cause of incidents and to develop strategies for preventing similar incidents in the future. Postmortems are typically conducted after an incident has been resolved, and they involve a detailed analysis of the incident, including what happened, at what time did it happen, why it happened, and what can be done to prevent it from happening again. Importantly, postmortems are blameless, meaning that they focus on the problem and not on assigning blame to individuals. This helps to create a culture of learning and continuous improvement.

### Monitoring

Email alerting is not an effective solution: a system that requires a human to read an email and decide whether or not some type of action needs to be taken in response is fundamentally flawed.

Monitoring should never require a human to interpret any part of the alerting domain. Instead, software should do the interpreting, and humans should be notified only when they need to take action

Alerts: a human should take action immediately, and the alert should be actionable.
Tickets: a human should take action within a reasonable time frame, and the ticket should be actionable.
Logging: No one needs to look at this information, but it is recorded for diagnostic or forensic purposes.

### Emergency Response

MTTR: Mean Time To Recovery (MTTR) is a key metric for measuring the effectiveness of an organization's incident response process. MTTR is calculated by taking the total time spent on incidents and dividing it by the number of incidents. A lower MTTR indicates that an organization is able to respond to incidents more quickly and effectively.

Google SRE relies on on-call playbook, in addition to exercise and training, to ensure that SREs are prepared to respond to incidents quickly and effectively. The on-call playbook is a set of procedures and guidelines that SREs follow when responding to incidents. It includes information on how to identify and diagnose incidents, how to communicate with stakeholders, and how to escalate incidents when necessary.

### Change Management

Change management is a critical aspect of SRE, as it helps to ensure that changes to systems and applications are made in a controlled and predictable manner.

SRE has found that 70% of outages are due to change in a live system. Best practices in this domain use automation to reduce the risk:

- Implementing progressive rollouts and canary releases to minimize the impact of changes on users.
- Quickly identifying and resolving issues that arise from changes.
- Quickly rolling back changes if issues are detected.

This trio of practices and removing humans from the loop is the best way to reduce the risk of outage in a live system.

### Provisioning

Provisioning is the process of setting up and configuring the infrastructure and resources needed to run applications and services. This includes tasks such as creating virtual machines, configuring networks, and installing software.

## Chapter 3: Embracing Risk

Past a certain point, more reliability makes a service worse for its users:

1. Extreme reliability slows feature development and product delivery. It also costs much more, which cuts the number of features a team can afford to offer.

2. Users can't tell the difference: Their experience is limited by less reliable parts such as the cellular network or their device. A user on a 99% reliable smartphone can't distinguish 99.99% from 99.999% service reliability.

3. SRE doesn't maximize uptime. It balances the risk of unavailability against rapid innovation and efficient operations, to optimize users' overall happiness with features, service and performance.

### Managing Risk

Unreliable systems can quickly erode users’ confidence, so we want to reduce the chance of system failure.

Reliability gets expensive fast. An extra bit of reliability can cost a lot of money, and the return on investment diminishes as reliability increases.

The cost has 2 parts:

1. Redundant machines and compute
2. Opportunity costs, engineering time spent on reliability instead of features.

SRE manages reliability by balancing the cost of reliability against the cost of failure.

Google wants to be reliable enough, but not more reliable than necessary.
Trying to make a system more reliable than necessary is a waste of resources, and it can also slow down innovation and feature development.

### Measuring Service Risk

Service failures cause many kinds of harm, including: user dissatisfaction, lost revenue, and damage to the company's reputation. These are hard to measure, but they are real costs that need to be considered when making decisions about reliability.

Google focuses on **unplanned downtime**, which is the time when a service is unavailable due to an unexpected failure. This is the most important metric for measuring service risk, as it directly impacts users and can lead to lost revenue and damage to the company's reputation.

Risk tolerance becomes a **target availability level**, stated as a number of "nines" (99.9%, 99.99%, 99.999%).

#### Time-based availability

**availability = uptime / (uptime + downtime)**

From the target you can work out how much downtime a year allows. At 99.99%, that's about 52.56 minutes a year.

Google rarely uses this. Its services run worldwide and faults are isolated, so some part of a service is almost always serving traffic. A service is rarely fully "up" or fully "down", which makes uptime a poor measure.

#### Aggregate availability

**availability = successful requests / total requests**, over a rolling window such as one day.

At 2.5M requests a day and a 99.99% target, a service can afford 250 failed requests.

- **Limitation:** requests aren't all equally important. A failed sign-up matters more than a failed background email poll. Even so, the overall success rate is usually a good stand-in for unplanned downtime as users see it.
- **Advantage:** it also works for systems that don't serve users directly, such as batch jobs, pipelines and storage. Anything with clear units of work that succeed or fail can be measured this way. For example, an ETL job's availability is the share of records it processed successfully, even though it only runs now and then.

Google sets availability targets per quarter and checks against them weekly or even daily, so the team can spot real deviations and fix them early (more in the Service Level Objectives chapter).

**Main point:** measure availability as the share of work that succeeds, not as time the service was up.

### Risk Tolerance of Services

How much unreliability can a service tolerate?

Consumer services (have clear product owners) vs Infrastructure services (storage systems or HTTP caching layers rarely do have product owners)

#### Identifying the Risk Tolerance of Consumer Services

- What level of availability is required?
- different types of failures have different effects on the service (a constant low rate of failures vs an occasional full outage)
- what other services metrics are important (lifecycle product ... a young product, lower availability target because rapid feature development)

#### Identifying the Risk Tolerance of Infrastructure Services

### Key Insights

- Managing service reliability is largely about managing risk, and managing risk can be costly.

- 100% is probably never the right reliability target: not only is it impossible to achieve, it’s typically more reliability than a service’s users want or notice. Match the profile of the service to the risk the business is willing to take.

- An error budget aligns incentives and emphasizes joint ownership between SRE and product development. Error budgets make it easier to decide the rate of releases and to effectively defuse discussions about outages with stakeholders, and allows multiple teams to reach the same conclusion about production risk without rancor.
