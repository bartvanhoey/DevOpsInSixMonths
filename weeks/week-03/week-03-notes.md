[← Week 3 - Linux performance for SRE](week-03-linux-performance-for-sre.md)

# Week 3 - Linux performance for SRE: notes

**Status:** Not started

## Linux perf analysis in 60 seconds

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

## Exercise 1

> CPU load: utilization vs saturation.

_Commands, results, what surprised me._

## Exercise 2

> Memory pressure and the OOM killer.

_Commands, results, what surprised me._

## Exercise 3

> Disk latency with fio.

_Commands, results, what surprised me._

## Exercise 4

> Network, strace and eBPF availability.

_Commands, results, what surprised me._

## Exercise 5

> Blind triage and the runbook.

_Commands, results, what surprised me._
