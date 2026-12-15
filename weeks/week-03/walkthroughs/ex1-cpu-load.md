[← Week 3 - Linux performance for SRE](../week-03-linux-performance-for-sre.md) | [My notes](../week-03-notes.md#exercise-1) | [Exercises](../week-03-exercises.md#exercise-1-cpu-load-utilization-vs-saturation)

# Week 3 - CPU load: utilization vs saturation

My write-up of [Exercise 1](../week-03-exercises.md#exercise-1-cpu-load-utilization-vs-saturation): load the CPUs with `stress-ng`, and use `vmstat`, `mpstat` and the load average to tell full CPUs from saturated ones. Run on WSL2 with 32 logical CPUs.

## 1. Baseline

Note `nproc` and the idle `uptime`.

> **Note:** this is your baseline; the later numbers only mean something next to it.
>
> - _nproc_ prints the number of logical CPUs available, which is how many tasks can run at the same instant. On WSL2 this is what Windows gives the VM.
> - _uptime_ shows the load average over 1, 5 and 15 minutes: the average number of tasks running, waiting for a CPU, or in uninterruptible sleep (usually disk I/O). It is a count of tasks, not a percentage.
> - Compare the two. For pure CPU work, load equal to `nproc` means full, and load above it means tasks are queuing (saturation). With 32 CPUs, a load of 0.16 is idle, 32 is full and 64 is about 32 running and 32 waiting.
> - A 1-minute value above the 15-minute value means load is rising; below it, load is falling.

```text
:~$ nproc
32
:~$ uptime
14:13:10 up  5:38,  1 user,  load average: 0.16, 0.16, 0.06

# Baseline: you have 32 logical CPUs, so the machine is exactly full at a load of 32.
# Your load of 0.16 is about 0.5% of that (0.16 / 32), so it's idle. All three averages are close to zero,
# so nothing heavy ran in the last 15 minutes, which makes this a clean starting point.
```

## 2. Set up the live view

Start a CPU stress equal to the core count, then 2x the core count, and watch with `vmstat 1`, `mpstat -P ALL 1` and `cat /proc/pressure/cpu` in other terminals.

> **Note:** load average reacts slowly. To see what happens right now, you need two tools that print new numbers every second. Run each in its own terminal and start them before the stress run.
>
> _vmstat 1_ shows the whole machine. For this exercise, look at these columns:
>
> | Column | Meaning | Tells you |
> | --- | --- | --- |
> | `r` | tasks running **or** waiting for a CPU | **saturation**, when it stays above `nproc` (32 here) |
> | `us` | % of CPU time in normal program code | utilization |
> | `sy` | % of CPU time in the kernel | utilization |
> | `id` | % of CPU time idle | what's left |
>
> - Ignore the first line of numbers: it's mostly averages since boot, not the current second.
> - The percentages cover all 32 CPUs together, so one fully busy CPU shows as only about 3% (100 / 32). `vmstat` can therefore hide one overloaded core.
>
> _mpstat -P ALL 1_ solves that by showing one row per CPU, plus an `all` row with the average. Here `%usr` is the same idea as `us`, and `%idle` the same as `id`.

```bash
# Terminal A
vmstat 1

# Terminal B (make it tall: 32 CPUs is a lot of rows)
mpstat -P ALL 1
```

## 3. Run 1, one worker per CPU

Keep both live views running and start this in a third terminal:

```bash
# Terminal C
stress-ng --cpu "$(nproc)" --timeout 60s --metrics-brief
```

> **Note:** this starts as many CPU workers as there are logical CPUs (32 here), so the machine should be full without much queuing.
>
> - _--cpu "$(nproc)"_ sets the number of workers; the shell replaces `$(nproc)` with 32.
> - _--timeout 60s_ stops the run after 60 seconds.
> - _--metrics-brief_ prints a short summary of the work done at the end.
> - Expect `us` near 100, `id` near 0 and `r` around 32 in `vmstat`, and every CPU near 0% `%idle` in `mpstat`.
> - Just before the run ends, run `uptime; cat /proc/pressure/cpu` in another terminal to record the load average and PSI.

## 4. Run 2, two workers per CPU

Wait a few minutes so the 1-minute load average can drop, then start the second run with the live views still open:

```bash
# Terminal C
stress-ng --cpu "$(( $(nproc) * 2 ))" --timeout 60s --metrics-brief
```

> **Note:** this starts 64 workers on 32 CPUs, so about 32 run while 32 wait.
>
> - _$(( ... ))_ is shell arithmetic: `$(nproc) * 2` becomes 64.
> - Just before the run ends, run `uptime; cat /proc/pressure/cpu` in another terminal again.

Compare the runs (`vmstat 1` on WSL2, 32 CPUs):

| Measure | Idle | 32 workers | 64 workers |
| --- | --- | --- | --- |
| `us` | 0 | 100 | 99-100 |
| `id` | 100 | 0 | 0 |
| `r` | 0-1 | 32-33 | 64-66 |
| `r` / `nproc` | about 0 | 1x | 2x |
| `cs` per second | 1,580-4,221 | 733-3,873 | 2,288-7,530 |
| Load average (1 min, at 55 s) | 0.16 | 25.35 | 43.33 |
| PSI `some` `avg10` | not available | not available | not available |

PSI is not available on this WSL2 kernel: `/proc/pressure/` does not exist. Record it on the Pi instead.

The load averages are a bit high: both runs started before the load from the previous run had dropped. From idle, expect about 19 (32 workers) and 38 (64 workers) at 55 seconds.

**Conclusion:** both runs showed about 100% `us`, but only the 64-worker run was saturated, because `r` stayed around 64 on 32 CPUs, while the 32-worker run stayed around 32.

## 5. One worker, one busy CPU

Keep `mpstat -P ALL 1` open and start a single worker:

```bash
# Terminal C
stress-ng --cpu 1 --timeout 20s
```

> **Note:** a single-threaded process can use only one CPU at a time, so the other 31 can't help it.

```text
14:48:32     CPU    %usr   %nice    %sys %iowait    %irq   %soft  %steal  %guest  %gnice   %idle
14:48:33     all    3.22    0.00    0.03    0.00    0.00    0.03    0.00    0.00    0.00   96.72
14:48:33      22    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00  100.00
14:48:33      23  100.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00
14:48:33      24    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00  100.00

# Shortened: the other CPUs were 99-100% idle.
# CPU 23 is completely full, but the average (all) shows only 3.22% because 100 / 32 is about 3%.
```

**Conclusion:** a low average doesn't rule out a CPU bottleneck. One single-threaded process can fill its CPU while the machine looks 97% idle, so check `mpstat -P ALL` as well as `vmstat`.

## 6. Repeat on the Pi

**Status:** postponed, no Pi available at the moment. Also record PSI there.
