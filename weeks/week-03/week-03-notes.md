[← Week 3 - Linux performance for SRE](week-03-linux-performance-for-sre.md)

# Week 3 - Linux performance for SRE: notes

**Status:** started

## Chapter 1: Introduction

### Linux perf analysis in 60 seconds

Source: _Systems Performance_ (2nd ed.), section 1.10.1, Table 1.1. Run these in order during the first minute of a performance problem, before you dig deeper. Commands ending in `1` print a line every second: stop with `Ctrl+C`. `mpstat`, `pidstat`, `iostat` and `sar` come from the `sysstat` package (`sudo apt install sysstat`).

| # | Command | What it shows | What to check | Book section |
| --- | --- | --- | --- | --- |
| 1 | `uptime` | Load averages over 1, 5 and 15 minutes | Is load going up or down? Compare the three averages | 6.6.1 |
| 2 | `sudo dmesg -T \| tail` | The last kernel messages, with readable timestamps | Kernel errors, including OOM kills. Needs `sudo` on Ubuntu (`kernel.dmesg_restrict = 1`); `journalctl -k -n 20` also works | 7.5.11 |
| 3 | `vmstat -SM 1` | System-wide CPU, memory and swap, in MB, every second | Run queue length (`r`), swapping (`si`/`so`), overall CPU use | 7.5.1 |
| 4 | `mpstat -P ALL 1` | CPU usage for each CPU separately | Balance: one busy CPU while the rest are idle points to a single-threaded bottleneck | 6.6.3 |
| 5 | `pidstat 1` | CPU usage per process | Unexpected CPU users, and the user vs system CPU time of each process | 6.6.7 |
| 6 | `iostat -sxz 1` | Disk I/O per device (`-x` extended, `-s` short, `-z` skip idle devices) | IOPS and throughput, average wait time, percent busy (`%util`) | 9.6.1 |
| 7 | `free -m` | Memory usage in MB | Used vs available memory, including the file system cache (`buff/cache`) | 8.6.2 |
| 8 | `sar -n DEV 1` | Network interface statistics | Packets and throughput per interface | 10.6.6 |
| 9 | `sar -n TCP,ETCP 1` | TCP statistics | Connection rates (`active/s`, `passive/s`) and retransmits (`retrans/s`) | 10.6.6 |
| 10 | `top` | A live overview of the system and its busiest processes | Overview, and a check of what the earlier commands showed | 6.6.6 |

## Chapter 2: Methodologies

### Terminology

Source: _Systems Performance_ (2nd ed.), section 2.1. Key terms used throughout the book:

- **IOPS:** input/output operations per second, a measure of the _rate_ of data transfer operations. For disks: reads and writes per second.
- **Throughput:** the rate of work performed. In networking it usually means the data rate (bytes or bits per second); for databases it can mean operations or transactions per second.
- **Response time:** the total time for an operation to complete: time spent waiting plus time being serviced (service time), including returning the result.
- **Latency:** the time an operation spends _waiting_ to be serviced. Some contexts use it for the whole operation time, the same as response time, so check which one is meant.
- **Utilization:** how busy a resource is, as the share of an interval it spent doing work (for example 80% CPU). For storage resources it can mean capacity used (for example memory utilization).
- **Saturation:** the degree to which a resource has queued work it cannot service yet. A resource at 100% utilization starts to saturate.
- **Bottleneck:** a resource that limits the performance of the whole system. Finding and removing bottlenecks is a key activity.
- **Workload:** the input to the system, or the load applied to it. For a database: the queries and commands its clients send.
- **Cache:** a fast storage area that duplicates or buffers a limited amount of data, so the system can avoid a slower storage tier. A cache is usually smaller than the tier behind it.

### Chapter 2 wrap-up

Source: _Systems Performance_ (2nd ed.), chapter 2. This is the theory chapter, and the one that changed least since the first edition: tools change, but methods last. It has three parts: background (terms, models, concepts, perspectives), methodology (how to analyze, model and plan capacity) and metrics (statistics, monitoring, visualizations).

#### Key concepts (2.2–2.3)

- **System under test:** results get disturbed by other activity (cron jobs, other users, noisy cloud neighbors). Drawing a map of all the parts (load balancers, caches, databases) often reveals that interference.
- **Latency is the common unit:** because it is time, you can compare and rank issues across components and estimate the speedup of a fix. IOPS cannot do that. Always say _which_ latency: DNS latency, TCP connection latency, request latency.
- **Time scales:** if one CPU cycle (0.3 ns) took 1 second, a DRAM access would take about 6 minutes, an SSD I/O 9–90 hours, a rotational disk I/O 1–12 months, and a San Francisco to New York round trip 4 years.
- **Trade-offs:** good, fast, cheap: pick two. Also CPU versus memory (cache results, or compress data), and tunables such as file system record size (small for random I/O, large for streaming).
- **Tune close to the work:** a fix in the application can give 20x; tuning the storage layer gives maybe 20%. But _observe_ from the OS as well: it often shows application problems too.
- **When to stop:** when you have explained the bulk of the problem, when the possible gain is worth less than the analysis, or when there are bigger wins elsewhere.
- **Point-in-time advice:** tunables copied from the internet expire after upgrades or load changes. Keep tuning in version control with the reason for each change.
- **Load versus architecture:** work queues but is done correctly = too much load (add instances). A single-threaded app maxing one CPU while others idle = architecture.
- **Scalability:** throughput grows linearly up to a _knee point_, then contention bends it, and past saturation it can even drop. Response time degrades "fast" (memory paging, disk I/O) or "slow" (CPU).
- **Utilization, two meanings:** time-based (U = B/T, "percent busy", what `iostat` shows) and capacity-based (how much of the capacity is used). _100% busy is not 100% capacity_: a busy elevator can still take more passengers.
- **Saturation:** starts at 100% capacity utilization. Any saturation is a problem, because it is time spent waiting.
- **Profiling:** sampling the state of the system at intervals (for example CPU stack traces), which gives a coarse but useful picture.
- **Caching:** hit ratio = hits / (hits + misses). The gain is non-linear: 98% to 99% matters far more than 10% to 11%. The miss _rate_ (misses per second) is often easier to reason about. Caches start cold, warm up, and become hot (over 99% hits).
- **Known-unknowns:** the more you learn, the more unknown-unknowns turn into known-unknowns that you can go and check.
- **Metrics are not free or always right:** collecting them costs CPU (the observer effect), and some are buggy or out of date.

#### Two perspectives (2.4)

| | Resource analysis | Workload analysis |
| --- | --- | --- |
| Direction | Bottom-up, from the hardware | Top-down, from the application |
| Usually done by | System administrators | Developers and support staff |
| Looks at | CPUs, memory, disks, network | Requests, latency, completion (errors) |
| Best metrics | IOPS, throughput, utilization, saturation | Throughput (transactions per second), latency |

#### Methodologies (2.5)

For a new issue, always start with the **problem statement**. Its six questions often solve the issue by themselves:

1. What makes you think there is a performance problem?
2. Has this system ever performed well?
3. What changed recently? Software, hardware, load?
4. Can the problem be expressed in latency or runtime?
5. Does it affect other people or applications?
6. What is the environment: software, hardware, versions, configuration?

The methods, from weakest to most useful:

| Method | In one line |
| --- | --- |
| Streetlight (anti-method) | Use the tools you happen to know and hope something shows up |
| Random change (anti-method) | Change tunables until the problem goes away, without understanding why |
| Blame someone else (anti-method) | "Maybe it's the network", without data. Ask for the evidence |
| Ad hoc checklist | A prescriptive list of checks, like the 60-second checklist. Must be kept up to date |
| Scientific method | Question, hypothesis, prediction, test, analysis. Change one factor at a time |
| Diagnosis cycle | Hypothesis, instrumentation, data, new hypothesis. Get to data fast |
| Tools method | Go through every tool and metric. Thorough but slow, and blind to what the tools do not show |
| **USE method** | For every resource, check utilization, saturation and errors |
| **RED method** | For every service, check request rate, errors and duration |
| Workload characterization | Who causes the load, why, what it looks like, and how it changes over time |
| Drill-down analysis | Monitoring, then identification, then analysis. Add the Five Whys |
| Latency analysis | Split the time of an operation in two, follow the bigger half, repeat: a binary search of latency |
| Method R | Latency analysis for Oracle databases, focused on where response time goes |
| Event tracing | Inspect single events (`tcpdump`, `biosnoop`, `strace`): their input, times and result |
| Baseline statistics | Record "normal" metrics regularly and before and after changes, to compare against |
| Static performance tuning | Check the configuration at rest: wrong NIC speed, failed RAID disk, debug mode left on, nearly full file system |
| Cache tuning | Cache as high in the stack as possible, check that it works, check hit ratio and miss rate, avoid double caching |
| Micro-benchmarking | Test one simple operation (for example `iperf` for TCP throughput) to find limits |
| Performance mantras | A tuning to-do list, from most to least effective (below) |

**USE method details:** list every resource (CPUs, memory, network interfaces, storage, controllers, interconnects), and also software resources (locks, thread pools, file descriptors) and container limits (cgroups). Check errors first (quick to judge), then saturation (any non-zero value counts), then utilization. Above about 60% utilization, queueing delays already become noticeable, and long averages can hide short bursts at 100%. Metrics you cannot measure are known-unknowns: write them down.

**RED method details:** created by Tom Wilkie for microservices, often built with Prometheus and Grafana. USE shows machine health, RED shows user health. If the request rate is steady but duration rises, the service itself (architecture) is the problem. If both rise, it is the load.

**Performance mantras:**

1. Don't do it (remove unnecessary work).
2. Do it, but don't do it again (caching).
3. Do it less (poll or refresh less often).
4. Do it later (write-back caching).
5. Do it when they're not looking (off-peak scheduling).
6. Do it concurrently (multi-threading).
7. Do it more cheaply (faster hardware).

#### Modeling and capacity planning (2.6–2.7)

- **Three ways to evaluate performance:** measure production, simulate a workload, or build an analytical model. Use at least two of them together. In the cloud you can often rent the real scale and test instead of modeling.
- **Scalability profiles:** linear, contention, coherence, knee point and scalability ceiling. You can often spot them by plotting throughput against threads or CPUs.
- **Amdahl's Law of Scalability:** C(N) = N / (1 + α(N − 1)), where α is the serial part of the work (contention).
- **Universal Scalability Law:** adds βN(N − 1) for the cost of keeping data coherent, which can make throughput go _down_ as you scale.
- **Queueing theory:** Little's Law, L = λW (items in the system = arrival rate × time in the system). Kendall's notation A/S/m names a queue type, for example M/D/1. For an M/D/1 queue (a simple disk model), mean response time doubles at 60% utilization and triples at 80%. That is why disks hurt long before 100% busy, while CPUs can preempt work.
- **Resource limits:** measure the request rate and the resource usage, then extrapolate. Example: 1,000 requests/s with 16 CPUs at 40% gives a ceiling of about 2,500 requests/s. Then check whether that covers the _peak_, not the average.
- **Factor analysis:** start from the maximum configuration, remove one factor at a time, measure the drop, and pick the cheapest mix that still meets the target.
- **Scaling:** vertical (bigger machines) or horizontal (more machines behind a load balancer). In the cloud: auto scaling groups (Netflix targets 60% CPU) and Kubernetes horizontal pod autoscalers. For databases: sharding, with a well-chosen shard key.

#### Statistics, monitoring and visualizations (2.8–2.10)

- **Quantify gains:** by observation (a 10 ms request with 9 ms of disk I/O, moved to memory, becomes about 1 ms: about 9x) or by experiment (measure before and after a fix). Only count latency that is part of the request itself, not background I/O.
- **Averages:** the arithmetic mean is the default; the geometric mean fits multiplied effects; the harmonic mean fits averaging rates. Every average covers an interval: a 5-minute average can hide seconds at 100% CPU. Load average is a _decayed_ average.
- **Look at the distribution:** standard deviation, percentiles (p90, p99, p99.9 are used in SLAs) and the median (p50). The coefficient of variation (standard deviation / mean) expresses variation in one number.
- **Averages lie for multimodal data:** disk latency is often bimodal (cache hits and misses), and the mean (3.3 ms in the book's example) can sit where almost no I/O actually is. Outliers (a rare 1-second I/O) hide in most summaries except the maximum.
- **Monitoring:** keep time series to see hourly, daily, weekly, quarterly and yearly patterns, and irregular ones such as sales or sports finals. Without monitoring, use summary-since-boot counters.
- **Visualizations:** line charts (add percentile lines), scatter plots (show every event but do not scale), heat maps (latency over time in buckets; they scale to whole clouds and show outliers and multiple modes), timeline or waterfall charts, and surface plots.

#### Takeaways for SRE

- Start every incident with the problem statement, then run USE on the hosts and RED on the services.
- Talk about latency, and look at percentiles and distributions instead of averages.
- Treat about 60% utilization as a warning level for queueing resources such as disks, not 100%.
- Remove or reduce work before you tune or buy hardware.

## Exercises

### Exercise 1

> CPU load: utilization vs saturation.

**Status:** Done on WSL2; the Pi run is postponed (no Pi available). With 32 and with 64 workers the CPUs were about 100% busy, but only the 64-worker run was saturated: `r` stayed around 64 on 32 CPUs. One single-threaded worker filled one CPU while the average showed 3%. PSI is not available on this WSL2 kernel.

The full write-up, with every command, its output and what it means, is in [ex1-cpu-load.md](walkthroughs/ex1-cpu-load.md).
