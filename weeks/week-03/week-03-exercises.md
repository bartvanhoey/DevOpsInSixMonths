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

1. Note `nproc` and the idle `uptime`.
2. Start a CPU stress equal to the core count, then 2x the core count, and watch with `vmstat 1`, `mpstat -P ALL 1` and `cat /proc/pressure/cpu` in other terminals.
3. Repeat on the Pi.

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
