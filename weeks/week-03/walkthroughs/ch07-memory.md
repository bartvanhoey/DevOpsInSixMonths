[← Week 3 - Linux performance for SRE](../week-03-linux-performance-for-sre.md) | [My notes](../week-03-notes.md#reading)

# Week 3 - Systems Performance, chapter 7: Memory

My reading notes on chapter 7 of _[Systems Performance](https://www.brendangregg.com/systems-performance-2nd-edition-book.html)_ (2nd ed., Brendan Gregg).

## 7.1 Terminology

## 7.2 Concepts

### 7.2.1 Virtual Memory

### 7.2.2 Paging

### 7.2.3 Demand Paging

### 7.2.4 Overcommit

### 7.2.5 Process Swapping

### 7.2.6 File System Cache Usage

### 7.2.7 Utilization and Saturation

### 7.2.8 Allocators

### 7.2.9 Shared Memory

### 7.2.10 Working Set Size

### 7.2.11 Word Size

## 7.3 Architecture

### 7.3.1 Hardware

### 7.3.2 Software

### 7.3.3 Process Virtual Address Space

## 7.4 Methodology

### 7.4.1 Tools Method

### 7.4.2 USE Method

### 7.4.3 Characterizing Usage

### 7.4.4 Cycle Analysis

### 7.4.5 Performance Monitoring

### 7.4.6 Leak Detection

### 7.4.7 Static Performance Tuning

### 7.4.8 Resource Controls

### 7.4.9 Micro-Benchmarking

### 7.4.10 Memory Shrinking

## 7.5 Observability Tools

### 7.5.1 `vmstat`

### 7.5.2 PSI

### 7.5.3 `swapon`

### 7.5.4 `sar`

### 7.5.5 `slabtop`

### 7.5.6 `numastat`

### 7.5.7 `ps`

### 7.5.8 `top`

### 7.5.9 `pmap`

### 7.5.10 `perf`

### 7.5.11 `drsnoop`

### 7.5.12 `wss`

### 7.5.13 `bpftrace`

### 7.5.14 Other Tools

## 7.6 Tuning

### 7.6.1 Tunable Parameters

### 7.6.2 Multiple Page Sizes

### 7.6.3 Allocators

### 7.6.4 NUMA Binding

### 7.6.5 Resource Controls

## 7.7 Exercises

## 7.8 References
