[← Week 3 - Linux performance for SRE](week-03-linux-performance-for-sre.md) | [My notes](week-03-notes.md)

# Week 03 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-03-linux-performance-for-sre.md). Run the load generators only on your own lab machines, and keep a second terminal open for observing.

Setup, on WSL2 and on the Pi:

```bash
sudo apt update
sudo apt install -y sysstat stress-ng fio iperf3 htop
```

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | CPU load: utilization vs saturation | 1 |
| 2 | Memory pressure and the OOM killer | 2 |
| 3 | Disk latency with fio | 3 |
| 4 | Network, strace and eBPF availability | 3 + 4 |
| 5 | Blind triage and the runbook | 5 |

## Exercise 1: CPU load: utilization vs saturation

**Task:**

1. Step 1: Baseline

   Note `nproc` and the idle `uptime`.

   > **Note:** this is your baseline; the later numbers only mean something next to it.
   >
   > - _nproc_ prints the number of logical CPUs available, which is how many tasks can run at the same instant. On WSL2 this is what Windows gives the VM.
   > - _uptime_ shows the load average over 1, 5 and 15 minutes: the average number of tasks running, waiting for a CPU, or in uninterruptible sleep (usually disk I/O). It is a count of tasks, not a percentage.
   > - Compare the two. For pure CPU work, load equal to `nproc` means full, and load above it means tasks are queuing (saturation). With 32 CPUs, a load of 0.16 is idle, 32 is full and 64 is about 32 running and 32 waiting.
   > - A 1-minute value above the 15-minute value means load is rising; below it, load is falling.

   ```bash
       :~$ nproc
       32
       :~$ uptime
       14:13:10 up  5:38,  1 user,  load average: 0.16, 0.16, 0.06

       # Baseline: you have 32 logical CPUs, so the machine is exactly full at a load of 32.
       # Your load of 0.16 is about 0.5% of that (0.16 / 32), so it's idle. All three averages are close to zero,
       # so nothing heavy ran in the last 15 minutes, which makes this a clean starting point.
   ```

2. Step 2: Setup the live view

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

3. Step 3: Run 1, one worker per CPU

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

4. Step 4: Run 2, two workers per CPU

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

5. Step 5: One worker, one busy CPU

   Keep `mpstat -P ALL 1` open and start a single worker:

   ```bash
   # Terminal C
   stress-ng --cpu 1 --timeout 20s
   ```

   > **Note:** a single-threaded process can use only one CPU at a time, so the other 31 can't help it.

   ```bash
       14:48:32     CPU    %usr   %nice    %sys %iowait    %irq   %soft  %steal  %guest  %gnice   %idle
       14:48:33     all    3.22    0.00    0.03    0.00    0.00    0.03    0.00    0.00    0.00   96.72
       14:48:33      22    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00  100.00
       14:48:33      23  100.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00
       14:48:33      24    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00    0.00  100.00

       # Shortened: the other CPUs were 99-100% idle.
       # CPU 23 is completely full, but the average (all) shows only 3.22% because 100 / 32 is about 3%.
   ```

   **Conclusion:** a low average doesn't rule out a CPU bottleneck. One single-threaded process can fill its CPU while the machine looks 97% idle, so check `mpstat -P ALL` as well as `vmstat`.

6. Repeat on the Pi. _Postponed: no Pi available at the moment. Also record PSI there._

```bash
nproc
stress-ng --cpu "$(nproc)" --timeout 60s --metrics-brief
stress-ng --cpu "$(( $(nproc) * 2 ))" --timeout 60s --metrics-brief
```

**Done when:**

- Your notes show, for both runs, `us`, `r` (from `vmstat`), the load average and the PSI `some` value, and one sentence explaining which run was saturated and how you can tell.
- You have shown that one single-threaded process (`stress-ng --cpu 1`) saturates one core in `mpstat -P ALL` while the average stays low.

**Hints:**

- Wait about a minute for the 1-minute load average to climb.
- PSI under `/proc/pressure/` may be missing on some WSL2 kernels; note that if so.
- Run `pidstat 1` to see `stress-ng` workers by process.

**Stretch:** on the Pi, watch `vcgencmd get_throttled` (if the tool is available) and `cat /sys/class/thermal/thermal_zone0/temp` during the run, and note whether the CPU throttled.

## Exercise 2: Memory pressure and the OOM killer

**Task:**

1. Record `free -h`, `MemAvailable` and `cat /proc/pressure/memory` at idle.
2. Show the page cache at work: create a file larger than the idle free memory (a few GB on WSL2, 1 GB on the Pi), read it twice with `time`, and note both timings.
3. Create real memory pressure and watch `vmstat 1` (`si`, `so`) and PSI. Do this on a machine where nothing important runs.
4. Cause an OOM kill in a limited, safe way, then find the evidence in the kernel log.

```bash
dd if=/dev/zero of=/tmp/big bs=1M count=2048 status=progress
time cat /tmp/big > /dev/null
time cat /tmp/big > /dev/null

# gradual memory pressure (about 70 percent of RAM)
stress-ng --vm 1 --vm-bytes 70% --timeout 60s

# OOM in a limited scope: a transient service with a memory cap (needs systemd)
systemd-run --user --scope -p MemoryMax=200M stress-ng --vm 1 --vm-bytes 1G --timeout 30s
dmesg -T | grep -i -E "out of memory|oom" | tail
```

**Done when:**

- The notes contain two `cat` timings and an explanation of the difference.
- You found an OOM or "Killed" message in `dmesg` or `journalctl -k` with the victim process and the cgroup or total memory figures, or you documented why you could not (for example, no user-level cgroup delegation) and what you did instead.
- You can say what `MemAvailable` did under pressure.

**Hints:**

- `systemd-run --user` needs a systemd user session and cgroup v2 delegation; if it fails, use `sudo systemd-run --scope -p MemoryMax=200M ...`.
- Do not run the 70 percent test with swap on the Pi's SD card for long; stop it if the system becomes unresponsive.
- `dmesg` may need `sudo`.

**Stretch:** compare `swapon --show` before and after, and read `/proc/<pid>/smaps_rollup` for the `stress-ng` worker to compare RSS and PSS.

## Exercise 3: Disk latency with fio

**Task:**

1. Run a sequential write and a random 4k write test with `fio` on WSL2 and on the Pi's SD card, using direct I/O.
2. While it runs, watch `iostat -xz 1` and `pidstat -d 1`.
3. Fill a table: test, IOPS, throughput, average latency, p99 latency (fio reports completion latency percentiles).

```bash
mkdir -p ~/fio-test && cd ~/fio-test
fio --name=seqwrite --rw=write --bs=1M --size=1G --direct=1 --ioengine=libaio --runtime=30 --time_based
fio --name=randwrite --rw=randwrite --bs=4k --size=1G --direct=1 --ioengine=libaio --iodepth=16 --runtime=30 --time_based
```

**Done when:**

- The table exists for both machines with at least two rows each.
- You can point to the `iostat -x` columns (`w_await`, `aqu-sz`, `%util`) during the random test and explain what they showed.

**Hints:**

- `--direct=1` bypasses the page cache; without it you measure RAM.
- On filesystems that do not support direct I/O (some WSL2 mounts such as `/mnt/c`), run in the Linux filesystem (`~`), not `/mnt/c`.
- If `libaio` is not available, try `--ioengine=io_uring` or `psync`; check `fio --enghelp`.
- Delete the test files afterwards.

**Stretch:** repeat on the VPS or a local VM and compare the three environments in one table.

## Exercise 4: Network, strace and eBPF availability

**Task:**

1. Run `iperf3 -s` on the Pi and `iperf3 -c <pi-ip>` from WSL2; record throughput, and the reverse direction with `-R`. Watch `sar -n DEV 1` and `ip -s link` on the Pi during the test.
2. List listeners and connections with `ss -tlnp` and `ss -s`; open a connection to a service (for example `curl` to a local nginx) and find it with `ss -tan`.
3. Use `strace -c` on a short command and `strace -f -e trace=file` on another, and explain the output.
4. Check which tracing tools work on each machine and record the result.

```bash
iperf3 -s                      # on the Pi
iperf3 -c <pi-ip> -t 20        # from WSL2
iperf3 -c <pi-ip> -t 20 -R     # reverse direction

strace -c ls /etc > /dev/null
strace -f -e trace=file cat /etc/hostname

perf --version
bpftrace --version
sudo apt install -y bpfcc-tools bpftrace    # package names: check apt search on your release
sudo execsnoop-bpfcc                        # run ls in another terminal
```

**Done when:**

- Notes have both iperf3 directions with throughput and any retransmits seen.
- The notes have a table: tool (`perf`, `bpftrace`, bcc tools, `strace`) vs machine (WSL2, Pi) with works/does not work and the error message when it does not.
- You can explain the top three syscalls in the `strace -c` summary.

**Hints:**

- Open the iperf3 port in `ufw` on the Pi (default 5201), then close it again.
- Wi-Fi vs Ethernet changes the result a lot; use Ethernet and note it.
- The default WSL2 kernel may not support all eBPF features or have matching `perf` tools; that is a valid result.

**Stretch:** use `biolatency-bpfcc` during the fio test on the Pi to see the I/O latency histogram.

## Exercise 5: Blind triage and the runbook

**Task:**

1. Write `runbooks/performance-triage.md` in your lab repo: the ordered commands from the week file, a "bad looks like" note for each, and a symptom-to-bottleneck table.
2. Blind test: have a script pick one of four stressors at random (CPU, memory, disk, network) and start it in the background without printing which. Follow only your runbook to name the bottleneck, then check.
3. Do it four times and keep a score with the evidence you used each time.

```bash
#!/usr/bin/env bash
set -euo pipefail
case $((RANDOM % 4)) in
  0) stress-ng --cpu "$(nproc)" --timeout 90s & ;;
  1) stress-ng --vm 2 --vm-bytes 60% --timeout 90s & ;;
  2) stress-ng --hdd 2 --timeout 90s & ;;
  3) stress-ng --sock 2 --timeout 90s & ;;
esac
echo "started a hidden stressor"
```

**Done when:**

- The runbook exists in the repo and passes markdownlint.
- Your notes have four attempts with the command output that settled each answer, and at least one case where the runbook was wrong or incomplete and what you changed.

**Hints:**

- Resist `top` only; follow the USE order so you also see saturation and errors.
- Run `stress-ng --hdd` in a directory on the Linux filesystem; it writes temporary files.

**Stretch:** run the same blind test on the Pi, and add a section "Pi specifics" (SD card latency, thermal throttling, power).
