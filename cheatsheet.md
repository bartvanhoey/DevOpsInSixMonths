[Overview](README.md)

# DevOps and SRE cheat sheet

My own quick reference, built up week by week over the 26-week plan. One line per command or idea, with only what I actually use. The details and the stories behind them are in the weekly notes.

**How to add to it:** after each week, move the commands and rules of thumb I keep looking up into the right section. Short entries; link to the notes for the long explanation.

## Contents

- [Linux performance (week 3)](#linux-performance-week-3)
- [Namespaces and cgroups (week 4)](#namespaces-and-cgroups-week-4)
- [Images (week 5)](#images-week-5)
- [kubectl and Kubernetes (weeks 6-10)](#kubectl-and-kubernetes-weeks-6-10)
- [Terraform and cloud-init (weeks 11-13)](#terraform-and-cloud-init-weeks-11-13)
- [GitOps and supply chain (weeks 14-16)](#gitops-and-supply-chain-weeks-14-16)
- [Observability (weeks 17-21)](#observability-weeks-17-21)
- [SRE (weeks 22-26)](#sre-weeks-22-26)

## Linux performance (week 3)

| Command | What it does |
| --- | --- |
| `uptime` | Load averages (1, 5, 15 minutes). |
| `vmstat 1` | CPU, memory, swap and I/O per second. |
| `iostat -x 1` | Per-disk utilization and latency (needs `sysstat`). |
| `ss -tulpn` | Listening sockets and their processes. |

## Namespaces and cgroups (week 4)

| Command | What it does |
| --- | --- |
| `lsns` | List namespaces. |
| `systemd-run --scope -p MemoryMax=100M cmd` | Run a command with a memory limit. |

## Images (week 5)

| Command | What it does |
| --- | --- |
| `docker buildx build --platform linux/amd64,linux/arm64 .` | Multi-arch build. |

## kubectl and Kubernetes (weeks 6-10)

| Command | What it does |
| --- | --- |
| `kubectl get pods -A` | All pods in all namespaces. |
| `kubectl describe pod NAME` | Details and events for a pod. |
| `kubectl logs NAME --previous` | Logs of the previous (crashed) container. |
| `kubectl rollout undo deploy/NAME` | Roll back a Deployment. |

## Terraform and cloud-init (weeks 11-13)

| Command | What it does |
| --- | --- |
| `terraform plan -out plan.tfplan` | Show and save the planned changes. |
| `cloud-init status --long` | First-boot result and errors. |

## GitOps and supply chain (weeks 14-16)

| Command | What it does |
| --- | --- |
| _To fill in._ | _Argo CD, SOPS, cosign and Trivy commands I keep looking up._ |

## Observability (weeks 17-21)

| Query | What it does |
| --- | --- |
| `rate(metric_total[5m])` | Per-second rate of a counter over 5 minutes. |
| `histogram_quantile(0.95, sum by (le) (rate(metric_bucket[5m])))` | p95 from a histogram. |

## SRE (weeks 22-26)

| Idea | Rule of thumb |
| --- | --- |
| Error budget | `1 - SLO` over the window: 99.9% over 30 days is 43.2 minutes. |
| Burn rate | Budget consumption speed: 14.4x on a 30-day window empties it in 50 hours. |
