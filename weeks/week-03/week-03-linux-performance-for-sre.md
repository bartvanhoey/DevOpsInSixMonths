[Overview](../../README.md) | [My notes](week-03-notes.md) | [Exercises](week-03-exercises.md) | [← Week 2](../week-02/week-02-pipelines-as-code.md) | [Week 4 →](../week-04/week-04-linux-internals-for-containers.md)

# Week 3 - Linux performance for SRE

*Phase 1: Foundations for DevOps and SRE (Weeks 1-4)*

- [ ] **Done**

**Goal:** Find the bottleneck with a method instead of guessing: apply the USE method with standard tools, and name the bottleneck from evidence.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-03-exercises.md](week-03-exercises.md); your results and write-ups go in [week-03-notes.md](week-03-notes.md).

**Reading:**

- *[Systems Performance](https://www.brendangregg.com/systems-performance-2nd-edition-book.html)* (Brendan Gregg): the methodology chapter (USE method) and the chapters on CPU, memory and disks.
- Brendan Gregg's website: the [USE method page](https://www.brendangregg.com/usemethod.html) and the [Linux performance page](https://www.brendangregg.com/linuxperf.html) (tools overview), plus the [Linux performance analysis in 60,000 milliseconds](https://netflixtechblog.com/linux-performance-analysis-in-60-000-milliseconds-accc10403c55) checklist.
- *[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)* (Google, free online): the chapter on [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) (the four golden signals), as a preview of Phase 4.
- Manual pages: `man vmstat`, `man iostat`, `man pidstat`, `man ss`, `man proc` (the `/proc/pressure` and `/proc/meminfo` parts). Online: [proc(5)](https://man7.org/linux/man-pages/man5/proc.5.html), [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html).

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | The USE method, load average and CPU tools | 1.5 h | 1 |
| 2 | Memory: free, page cache, swap, PSI and the OOM killer | 1.5 h | 2 |
| 3 | Disk and network: iostat, sar, ss, ip -s | 1.5 h | 3 + 4 (part 1) |
| 4 | Tracing: strace, perf, bpftrace and flame graphs | 1 h | 4 (part 2) |
| 5 (weekend) | Performance triage runbook | 1.5-2 h | 5 + deliverable |

## Session 1: USE method and CPU (Exercise 1)

- **USE method:** for every resource (CPU, memory, disk, network interface) check **Utilization** (how busy), **Saturation** (queued work it cannot serve yet) and **Errors**. It is a checklist that stops you from guessing. Start with errors, they are quick to check and easy to interpret.
- **Install sysstat:** `sudo apt install sysstat` gives `mpstat`, `pidstat`, `iostat` and `sar`. `sar` history collection needs to be enabled in sysstat's configuration; check the package's defaults on your Ubuntu release.
- **Load average:** `uptime` shows 1, 5 and 15 minute averages of tasks that are runnable **or** in uninterruptible sleep (usually disk I/O) on Linux. Compare it with the number of CPUs (`nproc`): a load of 4 on a 4-core machine is fully busy, not overloaded. High load with low CPU use often means tasks are waiting for I/O.
- **Tools, in the order to use them:**
  - `uptime` and `dmesg -T | tail`: load and recent kernel complaints.
  - `vmstat 1`: `r` (runnable, a saturation signal when above CPU count), `b` (blocked), `si`/`so` (swap), `us sy id wa st`.
  - `mpstat -P ALL 1`: per-CPU, shows one saturated core hidden in an average.
  - `pidstat 1`: per-process CPU, and `pidstat -d 1` for per-process disk I/O.
  - `top` or `htop`: interactive, sort by CPU or memory.
- **CPU states:** `us` user, `sy` system, `wa` iowait (idle while I/O is pending, not a busy CPU), `st` steal (a VM waiting for the host; relevant on a VPS and in WSL2).
- **PSI:** `/proc/pressure/cpu` shows how long tasks waited for CPU. Pressure Stall Information is a direct saturation measure; see session 2.
- **Pitfall:** `top` percentages can be per core (above 100 percent for multithreaded processes); `vmstat` and `mpstat` are system-wide percentages.

**Write down:** for a busy machine, the numbers that tell utilization (`us+sy`) from saturation (`r` and the PSI `some` value).

## Session 2: Memory (Exercise 2)

- **`free -h`:** look at `available`, not `free`. Linux uses spare memory for the **page cache** (file data), which it drops when applications need memory. Low `free` is normal.
- **`/proc/meminfo`:** `MemAvailable`, `Cached`, `Dirty`, `SwapTotal`, `SwapFree`, `Slab`. `vmstat -s` and `vmstat 1` show paging activity.
- **Swap:** some swap use is not a problem. Constant swapping (`si` and `so` non-zero in `vmstat 1`) is: it means memory saturation and the machine slows down badly. `swapon --show` lists swap devices. On the Pi's SD card, swap hurts both speed and card life.
- **PSI:** `cat /proc/pressure/memory` and `/proc/pressure/io`. `some` is the share of time at least one task stalled; `full` is when all non-idle tasks stalled. The averages are over 10, 60 and 300 seconds. If the files do not exist, PSI is off in that kernel (check the kernel config, or the boot parameter `psi=1` on kernels where it is optional). On WSL2, check whether the files are present.
- **OOM killer:** when memory runs out the kernel kills a process. Find it with `dmesg -T | grep -i -E "out of memory|oom"` or `journalctl -k`. The log shows who was killed and the memory state at the time. A cgroup memory limit (week 4) produces a cgroup OOM kill with a similar message. Note that systemd-oomd may act earlier on some systems.
- **Page cache tests:** read a file twice with `time cat bigfile > /dev/null` and watch the second run speed up. As root you can drop caches with `echo 3 > /proc/sys/vm/drop_caches` for a fair test; do that only on a lab machine.
- **Pitfall:** a process's RSS counts shared pages in each process; for a better per-process number look at PSS in `/proc/<pid>/smaps_rollup`.

**Write down:** what `MemAvailable` was before and during a memory test, and what PSI memory showed.

## Session 3: Disk and network (Exercises 3 and 4 part 1)

- **Disk:** `iostat -xz 1` is the main tool. Key columns (names vary slightly between sysstat versions, check `man iostat`): `r/s`, `w/s`, throughput (`rkB/s`, `wkB/s`), average wait (`r_await`, `w_await`) in ms, queue size (`aqu-sz`) and `%util`.
  - **Latency** (`await`) is what applications feel. A rising await with a rising queue means saturation.
  - `%util` near 100 on a single spinning disk means saturated; for SSDs and NVMe, which serve parallel requests, `%util` is less meaningful, so rely on await and queue size.
  - `iotop` or `pidstat -d 1` finds which process does the I/O.
- **Filesystem space:** `df -h` and `df -i` (inodes). A full disk is an error condition, not a performance one, but it looks like an outage.
- **Generating disk load:** `fio` for controlled tests (sequential vs random, queue depth, block size), `dd` for a quick sanity test with `oflag=direct` to bypass the cache.
- **Network:**
  - `ip -s link` shows per-interface counters including errors and drops.
  - `ss -s` summary; `ss -tan` and `ss -tlnp` for connections and listeners; look at the `Recv-Q`/`Send-Q` columns for listening sockets (the accept queue) as a saturation signal.
  - `sar -n DEV 1` throughput per interface, `sar -n TCP,ETCP 1` for retransmissions and errors.
  - `iperf3` measures throughput between two hosts: `iperf3 -s` on one side, `iperf3 -c <host>` on the other.
  - `nstat` and `ethtool -S` give kernel and NIC counters where available.
- **Pi 5 notes:** the SD card is the usual disk bottleneck; run `fio` with small random writes to see how slow it is, and remember this number for week 17. Throttling shows as `vcgencmd get_throttled` if the tool is installed (it is part of the Raspberry Pi utilities, check availability for your Ubuntu image).

**Write down:** random-write IOPS and latency of your SD card, and a baseline for network throughput between WSL2 and the Pi.

## Session 4: Tracing and profiling (Exercise 4 part 2)

- **`strace`:** `strace -c -p <pid>` counts syscalls and time; `strace -f -tt -e trace=file <cmd>` follows file access. It slows the target a lot, so use it carefully on production. `-e trace=network` is useful for connection problems.
- **`perf`:** `sudo perf top` shows hot functions live; `sudo perf record -g -p <pid> -- sleep 30` then `perf report` shows where CPU time goes. The package is `linux-tools-<kernel>` or `linux-tools-generic`; on WSL2 and on the Pi it may need a matching kernel tools package, so check with `perf --version`. If it is not available for your kernel, that is a result worth noting, and `strace`, `pidstat` and `top` still carry most investigations.
- **bpftrace and bcc tools:** eBPF lets you trace the kernel with low overhead. Check what you have:
  - `bpftrace --version` and `sudo bpftrace -l 'tracepoint:syscalls:sys_enter_*' | head`.
  - `apt list --installed 2>/dev/null | grep -i -E "bpftrace|bcc"`. On Ubuntu, the bcc tools install as `bpfcc-tools` with names suffixed `-bpfcc` (for example `execsnoop-bpfcc`, `biolatency-bpfcc`, `opensnoop-bpfcc`). Check your release's package names with `apt search`.
  - eBPF needs kernel support (BTF, headers). Stock Ubuntu on the Pi usually works; the default WSL2 kernel may lack parts. If it does not work, note it and move on.
- **Flame graphs:** a visualisation of sampled stack traces: the x axis is the share of samples (not time order), the y axis is stack depth, wide boxes are where time goes. You produce one from `perf record -g` output with Brendan Gregg's FlameGraph scripts. For .NET, resolving managed frames needs extra setup (perf map support in the runtime); for now learn to read a flame graph, not to produce one for .NET.
- **Pitfall:** tracing tools have overhead and need root. Know which ones are safe in production (counting is cheaper than printing every event).

**Write down:** which of `perf`, `bpftrace` and bcc tools work on WSL2 and on the Pi.

## Session 5 (weekend): Performance triage runbook (Exercise 5)

- Combine everything into one ordered checklist, the first minutes of any "the server is slow" ticket:
  - Errors and recent events: `dmesg -T | tail`, `journalctl -p err -n 50`, `uptime`.
  - CPU: `vmstat 1 5`, `mpstat -P ALL 1 3`, `pidstat 1 3`.
  - Memory: `free -h`, `cat /proc/pressure/memory`, `vmstat 1 5` (si/so).
  - Disk: `iostat -xz 1 3`, `df -h`, `df -i`, `pidstat -d 1 3`.
  - Network: `ip -s link`, `ss -s`, `sar -n DEV 1 3`.
  - Then drill into one process: `strace -c`, `perf`, logs.
- For each step the runbook says what a bad value looks like and which resource it names.
- Practise on a deliberately stressed machine with the load tools, and have someone (or a script) hide which stressor runs, so you must name it from evidence.
- Remember this is a method, not a recipe: **measure, form a hypothesis, change one thing, measure again.**

## Deliverable

A `runbooks/performance-triage.md` page in your lab repo: the commands in order, what to look for in each, example outputs from your own stress tests, and a table mapping symptoms to the bottleneck.

## What you should be able to explain at the end of the week

- The USE method, and utilization versus saturation versus errors for each resource.
- What load average means on Linux and why high load can mean an I/O problem.
- Why low `free` memory is not a problem and what `MemAvailable` and PSI tell you instead.
- How to find an OOM kill after the fact.
- What `await` and queue size tell you that `%util` does not.
- How to read a flame graph.

---

[Overview](../../README.md) | [My notes](week-03-notes.md) | [Exercises](week-03-exercises.md) | [← Week 2](../week-02/week-02-pipelines-as-code.md) | [Week 4 →](../week-04/week-04-linux-internals-for-containers.md)
