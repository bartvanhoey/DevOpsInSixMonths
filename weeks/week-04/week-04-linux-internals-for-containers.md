[Overview](../../README.md) | [My notes](week-04-notes.md) | [Exercises](week-04-exercises.md) | [← Week 3](../week-03/week-03-linux-performance-for-sre.md) | [Week 5 →](../week-05/week-05-container-images-done-right.md)

# Week 4 - Linux internals for containers

*Phase 1: Foundations for DevOps and SRE (Weeks 1-4)*

- [ ] **Done**

**Goal:** Understand namespaces, cgroups and capabilities, the base of every container, by building a "container" by hand.

**Budget:** 6-8 hours in 5 sessions. This file is the study guide. The tasks to do are in [week-04-exercises.md](week-04-exercises.md); your results and write-ups go in [week-04-notes.md](week-04-notes.md).

**Reading:**

- Manual pages: [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html), [unshare(1)](https://man7.org/linux/man-pages/man1/unshare.1.html), [nsenter(1)](https://man7.org/linux/man-pages/man1/nsenter.1.html), [user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html), [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html), [cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html), [systemd.resource-control](https://man.archlinux.org/man/systemd.resource-control.5), [systemd-run](https://man.archlinux.org/man/systemd-run.1).
- The Linux kernel documentation: ["Control Group v2"](https://docs.kernel.org/admin-guide/cgroup-v2.html) (the cgroup-v2 admin guide) and the [overlayfs document](https://docs.kernel.org/filesystems/overlayfs.html).
- *[Systems Performance](https://www.brendangregg.com/systems-performance-2nd-edition-book.html)* (Brendan Gregg): the containers section of the OS virtualization chapter.
- Docker documentation: the ["Docker security"](https://docs.docker.com/engine/security/) overview, for the mapping to namespaces, cgroups and capabilities.

**Requirements:** this week needs systemd and cgroup v2. On WSL2, systemd must be enabled: `/etc/wsl.conf` needs `[boot]` and `systemd=true`, then run `wsl --shutdown` from Windows and reopen the distro. Check with `systemctl is-system-running` and `stat -fc %T /sys/fs/cgroup` (expect `cgroup2fs`). Newer WSL2 releases use cgroup v2 by default; if yours does not, say so in your notes and use the Pi for the cgroup exercises. The Pi (Ubuntu Server, arm64) has both by default.

## Overview

| Session | Focus | Time | Exercise |
| --- | --- | --- | --- |
| 1 | Namespaces: unshare, nsenter, lsns | 1.5 h | 1 |
| 2 | cgroups v2 and systemd resource control | 1.5 h | 2 + 3 |
| 3 | Capabilities, seccomp and AppArmor | 1 h | 4 |
| 4 | overlayfs, chroot and the pieces of an image | 1.5 h | 5 (part 1) |
| 5 (weekend) | Build a container by hand and map it to runc | 1.5-2 h | 5 + deliverable |
| Optional | Stretch: blue-green deployment with systemd and nginx | 2-3 h | 6 |

## Session 1: Namespaces (Exercise 1)

- **A container is a process** (or a group of processes) with restricted views (namespaces), restricted resources (cgroups) and restricted privileges (capabilities, seccomp, LSMs). There is no "container" object in the kernel.
- **Namespace types:**
  - `pid`: own process tree, the first process is PID 1.
  - `net`: own network interfaces, routes, iptables rules and ports.
  - `mnt`: own mount table.
  - `uts`: own hostname and domain name.
  - `ipc`: own System V IPC and POSIX message queues.
  - `user`: own UID and GID mappings; root inside can be an unprivileged user outside.
  - Also `cgroup` and `time` namespaces exist; see `man namespaces`.
- **Tools:**
  - `unshare --pid --fork --mount-proc bash` starts a shell in new pid and mount namespaces; `--uts`, `--net`, `--ipc`, `--mount`, `--user --map-root-user` add more.
  - `lsns` lists namespaces on the system; `ls -l /proc/<pid>/ns/` shows a process's namespaces (the inode in the link identifies the namespace).
  - `nsenter --target <pid> --net --pid --mount` runs a command in the namespaces of an existing process. This is how `docker exec` style debugging works.
  - `ip netns add`, `ip netns exec` manage named network namespaces; `ip link add veth0 type veth peer name veth1` creates a virtual cable pair that connects two namespaces.
- **Pitfalls:**
  - `--pid` only affects children, so you need `--fork`.
  - Without `--mount-proc`, `ps` still reads the host's `/proc` and shows host processes.
  - Some distributions restrict unprivileged user namespaces (an AppArmor setting on recent Ubuntu releases). If `unshare --user` fails, use `sudo` for the exercise and note it.

**Write down:** the inode numbers of a host shell's `pid` namespace and of your unshared shell's, and what differs.

## Session 2: cgroups v2 and systemd (Exercises 2 and 3)

- **cgroup v2** is one unified hierarchy mounted at `/sys/fs/cgroup`. Each directory is a cgroup; processes belong to exactly one. A parent must enable controllers for its children through `cgroup.subtree_control`. `cat /sys/fs/cgroup/cgroup.controllers` lists what is available.
- **Key files:**
  - `cpu.max` (`quota period`, for example `50000 100000` is half a CPU) and `cpu.stat` (look at `nr_throttled`).
  - `memory.max`, `memory.high` (throttling threshold), `memory.current`, and `memory.events` (counters `high`, `max`, `oom`, `oom_kill`).
  - `io.max` and `io.stat` for block I/O limits (needs the `io` controller and a device number from `lsblk`).
  - `pids.max` and `pids.current`; a limit stops fork bombs.
  - `cgroup.procs` lists the processes; write a PID there to move it.
- **Manual cgroup:** as root, `mkdir /sys/fs/cgroup/demo`, enable controllers in the parent if needed, write limits, then `echo $$ > cgroup.procs` to move the shell. Remove with `rmdir` once empty.
- **systemd** owns the cgroup tree on a systemd system, so prefer its tools to hand-editing:
  - `systemd-run --scope -p MemoryMax=100M -p CPUQuota=50% <cmd>` (with `--user` for the user manager if delegation is set up, or `sudo` for the system).
  - Properties: `MemoryMax`, `MemoryHigh`, `CPUQuota`, `CPUWeight`, `TasksMax`, `IOWeight`. Persist them in a unit with `systemctl set-property` or a drop-in file.
  - `systemd-cgls` shows the tree (slices: `system.slice`, `user.slice`, `machine.slice`); `systemd-cgtop` shows live usage per cgroup.
- **Why it matters for Kubernetes:** kubelet maps pod resource requests and limits onto these same files: a CPU limit becomes `cpu.max`, a memory limit becomes `memory.max`. A pod "OOMKilled" is a `memory.events` `oom_kill` event. CPU limits cause throttling (visible as `nr_throttled`), not killing.
- **Pitfall:** a CPU limit throttles in periods, so latency spikes appear even when average CPU looks low.

**Write down:** the exact file and value that limit memory to 100 MB, and what `memory.events` showed after the kill.

## Session 3: Capabilities, seccomp and AppArmor (Exercise 4)

- **Capabilities** split root's power into units such as `CAP_NET_BIND_SERVICE` (ports below 1024), `CAP_NET_ADMIN`, `CAP_SYS_ADMIN` (the dangerous catch-all), `CAP_CHOWN`. Each process has permitted, effective, inheritable, bounding and ambient sets.
- **Tools:** `getpcaps <pid>` shows a process's capabilities, `capsh --print` shows your shell's, `capsh --drop=cap_net_raw -- -c 'ping -c1 127.0.0.1'` runs with a capability removed, `getcap` and `setcap` handle file capabilities. Packages: `libcap2-bin` (`getpcaps`, `capsh`, `setcap`).
- **Containers drop most capabilities** by default. Docker's `--cap-drop ALL --cap-add NET_BIND_SERVICE` is the least-privilege pattern, and `--privileged` is the opposite. In Kubernetes the same is set in `securityContext.capabilities`.
- **seccomp** filters syscalls with a BPF program. Container runtimes apply a default profile that blocks dozens of risky syscalls. `grep Seccomp /proc/<pid>/status` shows whether a process is filtered (`2` means filter mode). Write profiles only after you can read the default one.
- **AppArmor** (Ubuntu's default) is a mandatory access control module: profiles restrict file, network and capability access. `sudo aa-status` lists loaded profiles; Docker loads a default `docker-default` profile if AppArmor is available.
- **Overview only:** you are not expected to write seccomp or AppArmor profiles this week; know that they exist, what they restrict, and where they are set (Docker `--security-opt`, Kubernetes `securityContext`).
- **Pitfall:** a "root in a container" process without the user namespace is uid 0 on the host with fewer capabilities. Run as non-root (week 5) to reduce risk.

**Write down:** which capabilities your shell has, and which one a process needs to bind port 80 as non-root.

## Session 4: overlayfs and the pieces of an image (Exercise 5 part 1)

- **overlayfs** stacks directories: read-only `lowerdir` layers, a writable `upperdir`, a `workdir`, and a merged view. Reads fall through the layers; writes go to `upper` (copy-up). A container image is a stack of lower layers and the container's writable layer is the upper one.
- **Try it:** `mkdir lower upper work merged`, put a file in `lower`, then `sudo mount -t overlay overlay -o lowerdir=lower,upperdir=upper,workdir=work merged`. Change a file in `merged` and see it appear in `upper` while `lower` is untouched. Deleting a lower file creates a whiteout entry in `upper`.
- **Root filesystem:** a container needs a root filesystem. Get one from an image without running Docker: `docker export $(docker create alpine) | tar -x -C rootfs` (the Alpine image is multi-arch, so this works on the Pi too), or use `debootstrap` for a Debian or Ubuntu tree.
- **chroot vs pivot_root:** `chroot` changes the apparent root but is easy to escape for a privileged process; runtimes use `pivot_root` inside a new mount namespace. For learning, `chroot` is fine.
- **Where Docker stores it:** `docker info` shows the storage driver (usually `overlay2`) and the root directory; `docker inspect` shows the `LowerDir`, `UpperDir` and `MergedDir` of a container.

**Write down:** the three directories of a running container from `docker inspect` and what each holds.

## Session 5 (weekend): Build a container by hand (Exercise 5)

- **Recipe:**
  - Get a root filesystem (`rootfs/`).
  - `unshare` with `--pid --fork --mount --uts --ipc --net` (add `--user --map-root-user` if allowed) and `--mount-proc` where you have a mount namespace.
  - Set the hostname inside, mount `/proc` in the new root, `chroot rootfs /bin/sh`.
  - Create a cgroup (or use `systemd-run`) with `memory.max`, `cpu.max` and `pids.max` and put the process in it.
  - Optionally drop capabilities with `capsh --drop=...`.
- **Map it to the real stack:** Docker CLI talks to `dockerd`, which uses `containerd`, which starts a `containerd-shim` and calls `runc`. `runc` reads an OCI bundle (`config.json` with namespaces, cgroups, capabilities, mounts and the rootfs), sets up exactly what you did by hand, and executes the process. Kubernetes (week 6) talks to containerd directly through the CRI, with no Docker daemon.
- **What the hand-made version lacks:** image layers and distribution, networking setup (bridge, veth, NAT), seccomp, AppArmor, volumes, logging, lifecycle management and security hardening. That list is the value of a runtime.
- **Inspect a real one:** `docker run -d --name demo --memory 100m --cpus 0.5 alpine sleep 600`, then `docker inspect demo --format '{{.State.Pid}}'`, `lsns -p <pid>` and the cgroup files under `/sys/fs/cgroup` for its scope. Compare with your own script.

## Deliverable

A shell script `scripts/mini-container.sh` in your lab repo that starts a limited process in new namespaces (pid, mount, uts, ipc, net) with a root filesystem, memory, CPU and pids limits, plus a short README with notes on what each line does and what is missing compared to runc. It must pass `shellcheck`.

## What you should be able to explain at the end of the week

- What a container is in kernel terms, and which parts are namespaces, cgroups and capabilities.
- How to see which namespaces a process is in, and how to enter them.
- How `memory.max`, `cpu.max` and `memory.events` relate to Kubernetes limits and OOMKilled.
- What overlayfs does for image layers.
- How `docker run` maps to containerd and runc.

---

[Overview](../../README.md) | [My notes](week-04-notes.md) | [Exercises](week-04-exercises.md) | [← Week 3](../week-03/week-03-linux-performance-for-sre.md) | [Week 5 →](../week-05/week-05-container-images-done-right.md)
