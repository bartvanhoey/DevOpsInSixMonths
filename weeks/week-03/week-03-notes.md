[← Week 3 - Linux performance for SRE](week-03-linux-performance-for-sre.md)

# Week 3 - Linux performance for SRE: notes

**Status:** started

## Reading

My reading notes on *[Systems Performance](https://www.brendangregg.com/systems-performance-2nd-edition-book.html)* (2nd ed., Brendan Gregg), one file per chapter:

- [Chapter 1: Introduction](walkthroughs/ch01-introduction.md)
- [Chapter 2: Methodologies](walkthroughs/ch02-methodologies.md)
- [Chapter 7: Memory](walkthroughs/ch07-memory.md)

## Exercises

### Exercise 1

> CPU load: utilization vs saturation.

**Status:** Done on WSL2; the Pi run is postponed (no Pi available). With 32 and with 64 workers the CPUs were about 100% busy, but only the 64-worker run was saturated: `r` stayed around 64 on 32 CPUs. One single-threaded worker filled one CPU while the average showed 3%. PSI is not available on this WSL2 kernel.

The full write-up, with every command, its output and what it means, is in [ex1-cpu-load.md](walkthroughs/ex1-cpu-load.md).
