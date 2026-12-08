[← Week 1 - The DevOps and SRE mindset, your lab and a DORA baseline](../week-01-devops-and-sre-mindset-lab-and-dora-baseline.md) | [My notes](../week-01-notes.md)

# Week 1 - Google SRE book, chapter 3: Embracing Risk

My reading notes on [this chapter](https://sre.google/sre-book/embracing-risk/) of *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google).

Past a certain point, more reliability makes a service worse for its users:

1. Extreme reliability slows feature development and product delivery. It also costs much more, which cuts the number of features a team can afford to offer.

2. Users can't tell the difference: Their experience is limited by less reliable parts such as the cellular network or their device. A user on a 99% reliable smartphone can't distinguish 99.99% from 99.999% service reliability.

3. SRE doesn't maximize uptime. It balances the risk of unavailability against rapid innovation and efficient operations, to optimize users' overall happiness with features, service and performance.

## Managing Risk

Unreliable systems can quickly erode users’ confidence, so we want to reduce the chance of system failure.

Reliability gets expensive fast. An extra bit of reliability can cost a lot of money, and the return on investment diminishes as reliability increases.

The cost has 2 parts:

1. Redundant machines and compute
2. Opportunity costs, engineering time spent on reliability instead of features.

SRE manages reliability by balancing the cost of reliability against the cost of failure.

Google wants to be reliable enough, but not more reliable than necessary.
Trying to make a system more reliable than necessary is a waste of resources, and it can also slow down innovation and feature development.

## Measuring Service Risk

Service failures cause many kinds of harm, including: user dissatisfaction, lost revenue, and damage to the company's reputation. These are hard to measure, but they are real costs that need to be considered when making decisions about reliability.

Google focuses on **unplanned downtime**, which is the time when a service is unavailable due to an unexpected failure. This is the most important metric for measuring service risk, as it directly impacts users and can lead to lost revenue and damage to the company's reputation.

Risk tolerance becomes a **target availability level**, stated as a number of "nines" (99.9%, 99.99%, 99.999%).

### Time-based availability

**availability = uptime / (uptime + downtime)**

From the target you can work out how much downtime a year allows. At 99.99%, that's about 52.56 minutes a year.

Google rarely uses this. Its services run worldwide and faults are isolated, so some part of a service is almost always serving traffic. A service is rarely fully "up" or fully "down", which makes uptime a poor measure.

### Aggregate availability

**availability = successful requests / total requests**, over a rolling window such as one day.

At 2.5M requests a day and a 99.99% target, a service can afford 250 failed requests.

- **Limitation:** requests aren't all equally important. A failed sign-up matters more than a failed background email poll. Even so, the overall success rate is usually a good stand-in for unplanned downtime as users see it.
- **Advantage:** it also works for systems that don't serve users directly, such as batch jobs, pipelines and storage. Anything with clear units of work that succeed or fail can be measured this way. For example, an ETL job's availability is the share of records it processed successfully, even though it only runs now and then.

Google sets availability targets per quarter and checks against them weekly or even daily, so the team can spot real deviations and fix them early (more in the Service Level Objectives chapter).

**Main point:** measure availability as the share of work that succeeds, not as time the service was up.

## Risk Tolerance of Services

How much unreliability can a service tolerate?

Consumer services (have clear product owners) vs Infrastructure services (storage systems or HTTP caching layers rarely do have product owners)

### Identifying the Risk Tolerance of Consumer Services

- What level of availability is required?
- different types of failures have different effects on the service (a constant low rate of failures vs an occasional full outage)
- what other services metrics are important (lifecycle product ... a young product, lower availability target because rapid feature development)

### Identifying the Risk Tolerance of Infrastructure Services

## Key Insights

- Managing service reliability is largely about managing risk, and managing risk can be costly.

- 100% is probably never the right reliability target: not only is it impossible to achieve, it’s typically more reliability than a service’s users want or notice. Match the profile of the service to the risk the business is willing to take.

- An error budget aligns incentives and emphasizes joint ownership between SRE and product development. Error budgets make it easier to decide the rate of releases and to effectively defuse discussions about outages with stakeholders, and allows multiple teams to reach the same conclusion about production risk without rancor.
