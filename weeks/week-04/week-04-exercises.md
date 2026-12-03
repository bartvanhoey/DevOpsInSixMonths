[← Week 4 - Linux internals for containers](week-04-linux-internals-for-containers.md) | [My notes](week-04-notes.md)

# Week 04 - Exercises

Do each task yourself first. Every task has a **Done when** check and hints. There is no single right answer for infrastructure work, so compare your result with the check, not with a fixed solution. The tasks follow the sessions in the [week file](week-04-linux-internals-for-containers.md).

Requirements: WSL2 needs systemd enabled (`[boot]` `systemd=true` in `/etc/wsl.conf`, then `wsl --shutdown`). Check both machines first. Do the root-level experiments on WSL2 or the Pi, never on a production server.

```bash
systemctl is-system-running
stat -fc %T /sys/fs/cgroup          # expect cgroup2fs
cat /sys/fs/cgroup/cgroup.controllers
sudo apt install -y util-linux libcap2-bin stress-ng
```

| Exercise | Topic | Session |
| --- | --- | --- |
| 1 | Namespaces with unshare, nsenter and lsns | 1 |
| 2 | A cgroup by hand | 2 |
| 3 | systemd resource control | 2 |
| 4 | Capabilities and seccomp | 3 |
| 5 | A container by hand and the mapping to runc | 4 + 5 |

## Exercise 1: Namespaces with unshare, nsenter and lsns

**Task:**

1. Start a shell in new pid, mount and uts namespaces and prove isolation: PID 1 is your shell, `ps` shows few processes, and changing the hostname does not change the host's.
2. From a second terminal on the host, find that shell with `lsns`, and enter its namespaces with `nsenter`.
3. Create a network namespace with a veth pair to the host, give both ends addresses and ping across.

```bash
sudo unshare --pid --fork --mount-proc --uts bash
# inside:
echo $$ ; ps -ef ; hostname demo ; hostname

# host, other terminal:
sudo lsns
ls -l /proc/<pid>/ns/
sudo nsenter --target <pid> --pid --mount --uts ps -ef

# network
sudo ip netns add demo
sudo ip link add veth-host type veth peer name veth-demo
sudo ip link set veth-demo netns demo
sudo ip addr add 10.200.0.1/24 dev veth-host && sudo ip link set veth-host up
sudo ip netns exec demo ip addr add 10.200.0.2/24 dev veth-demo
sudo ip netns exec demo ip link set veth-demo up
ping -c 2 10.200.0.2
```

**Done when:**

- Inside the unshared shell `echo $$` prints `1` and the host's hostname is unchanged.
- `nsenter` shows the same process list as inside the namespace.
- The ping across the veth pair succeeds and `ip netns exec demo ip addr` shows only `lo` and `veth-demo`.

**Hints:**

- Without `--fork` the new pid namespace does not apply to the shell itself.
- Clean up with `sudo ip netns del demo`; deleting a namespace removes its veth end and the peer.
- If `ip netns` fails on WSL2, check the kernel's namespace support in your notes and test on the Pi.

**Stretch:** repeat with `--user --map-root-user` as a normal user and show that `id` says root inside while the file ownership on the host is your user; note if Ubuntu blocks it.

## Exercise 2: A cgroup by hand

**Task:**

1. As root, create `/sys/fs/cgroup/demo`, enable the `memory`, `cpu` and `pids` controllers in the parent if needed, and set `memory.max` to 100 MB, `cpu.max` to half a CPU and `pids.max` to 20.
2. Move a shell into it and run `stress-ng` to prove each limit.
3. Read `memory.events` and `cpu.stat` afterwards.

```bash
sudo bash
cd /sys/fs/cgroup
echo "+cpu +memory +pids" > cgroup.subtree_control
mkdir demo && cd demo
echo 104857600 > memory.max
echo "50000 100000" > cpu.max
echo 20 > pids.max
echo $$ > cgroup.procs
stress-ng --cpu 1 --timeout 10s &        # watch in top: capped near 50%
stress-ng --vm 1 --vm-bytes 300M --timeout 10s
cat memory.events cpu.stat
```

**Done when:**

- `top` shows `stress-ng --cpu` capped near 50 percent of one core, and `nr_throttled` in `cpu.stat` is greater than zero.
- `memory.events` shows `oom_kill` above zero after the memory test, and `dmesg -T | tail` shows the cgroup OOM message.
- A loop of `sleep 100 &` hits the pids limit with a fork error.

**Hints:**

- Moving a process out and `rmdir` removes the cgroup, which must be empty; open a new shell, then `rmdir /sys/fs/cgroup/demo`.
- With systemd on a cgroup v2 host, enabling controllers at the root may be rejected for some setups; if so, create the cgroup below a systemd slice or use Exercise 3 instead and note it.
- The `+cpu` controller may already be enabled; the write is harmless.

**Stretch:** set `memory.high` lower than `memory.max` and watch the process slow down (throttle) instead of dying; see `memory.events` `high`.

## Exercise 3: systemd resource control

**Task:**

1. Run a memory hog with `systemd-run` and `MemoryMax`, and a CPU burner with `CPUQuota`. Observe with `systemd-cgtop` and `systemctl status`.
2. Create a transient service (not a scope) with limits and read its properties and cgroup path.
3. Make a limit persistent on a real unit (for example a simple test unit) with a drop-in or `systemctl set-property`.

```bash
sudo systemd-run --scope -p MemoryMax=100M stress-ng --vm 1 --vm-bytes 300M --timeout 20s
sudo systemd-run --unit=burner -p CPUQuota=25% stress-ng --cpu 1 --timeout 60s
systemctl status burner
systemctl show burner -p CPUQuotaPerSecUSec -p ControlGroup
systemd-cgtop
sudo systemctl stop burner
```

**Done when:**

- `systemctl status` shows the Memory and CPU values of the transient unit, and `systemd-cgtop` shows the burner near 25 percent CPU.
- The memory-capped run is killed, and `journalctl -k` or `journalctl -u <unit>` shows why.
- You can name the file under `/sys/fs/cgroup` that `CPUQuota=25%` sets (`cpu.max`) and show its content.

**Hints:**

- The cgroup path appears in `systemctl show burner -p ControlGroup`; prepend `/sys/fs/cgroup`.
- `systemctl set-property` writes a drop-in under `/etc/systemd/system.control/` that persists.

**Stretch:** place two services in a custom slice and give the slice a shared `MemoryMax`; show that the sum is limited.

## Exercise 4: Capabilities and seccomp

**Task:**

1. Show your shell's capabilities with `capsh --print` and `getpcaps $$`; compare with a root shell.
2. Show that a process without `CAP_NET_RAW` cannot use `ping`, and that a non-root process cannot bind port 80 but can after you give it `CAP_NET_BIND_SERVICE` (use a tiny listener, for example `python3 -m http.server 80`).
3. Run a container with `--cap-drop ALL` and check its capabilities and seccomp status in `/proc/1/status`.

```bash
capsh --print | head
getpcaps $$
sudo capsh --drop=cap_net_raw -- -c 'ping -c1 127.0.0.1'
python3 -m http.server 80                                  # expect permission denied as non-root
sudo setcap cap_net_bind_service=+ep "$(readlink -f "$(command -v python3)")"
python3 -m http.server 80                                  # now works; remove it afterwards
sudo setcap -r "$(readlink -f "$(command -v python3)")"

docker run --rm --cap-drop ALL alpine sh -c 'grep -E "Cap|Seccomp" /proc/1/status'
docker run --rm alpine sh -c 'grep -E "Cap|Seccomp" /proc/1/status'
```

**Done when:**

- Notes show the capability sets of both container runs and the difference between them (`CapEff` hex values).
- `Seccomp: 2` appears for the default container.
- The `setcap` experiment is reverted (`getcap` on the python binary prints nothing).

**Hints:**

- `capsh --decode=<hex>` turns a `CapEff` value into names.
- File capabilities need a real binary: use the resolved path, not a symlink, and revert afterwards.
- Ping may still work through an unprivileged ICMP socket setting (`net.ipv4.ping_group_range`); if so, note it and try another capability, for example `CAP_CHOWN` with `chown`.

**Stretch:** run the same alpine with `--security-opt seccomp=unconfined` and compare the `Seccomp:` line; read `aa-status` for the AppArmor profile names on the Pi.

## Exercise 5: A container by hand and the mapping to runc

**Task:**

1. Create a root filesystem: `docker export $(docker create alpine) | tar -x -C ~/rootfs` (on the Pi this is an arm64 Alpine, on WSL2 amd64: note the difference).
2. Write `scripts/mini-container.sh` (with `set -euo pipefail`, passing `shellcheck`) that:
   - creates a cgroup with `memory.max`, `cpu.max` and `pids.max` (or uses `systemd-run`),
   - starts a shell in new pid, mount, uts, ipc and net namespaces with the rootfs,
   - mounts `/proc` inside and sets a hostname,
   - cleans up the cgroup when done.
3. Inside, prove the limits and isolation, and compare with `docker run --memory 100m --cpus 0.5 --pids-limit 20 alpine`.
4. Write a half-page mapping: each line of your script and its counterpart in the OCI `config.json` that runc uses (`runc spec` generates a template to read).

A starting shape using `systemd-run` so the cgroup handling stays simple:

```bash
#!/usr/bin/env bash
set -euo pipefail
ROOTFS="${1:?usage: mini-container.sh <rootfs>}"
sudo systemd-run --scope -p MemoryMax=100M -p CPUQuota=50% -p TasksMax=20 \
  unshare --pid --fork --mount --uts --ipc --net \
  chroot "$ROOTFS" /bin/sh -c 'mount -t proc proc /proc; hostname mini; exec /bin/sh'
```

**Done when:**

- Inside the script's shell: `hostname` prints your chosen name, `ps` shows only the shell tree, and `ip link` shows only `lo`.
- A memory hog inside is killed at the limit and `memory.events` or `journalctl` shows it.
- The mapping document lists at least namespaces, cgroup limits, rootfs, mounts and capabilities.

**Hints:**

- `unshare` with `--mount` needs `mount --make-rprivate /` in some setups so mounts do not leak to the host; the `unshare` default is private propagation on current util-linux, but verify with `findmnt` on the host afterwards.
- Alpine's shell is `/bin/sh` (BusyBox), no bash.
- `runc spec` needs `runc` installed (`apt install runc`); Docker installs its own copy.

**Stretch:** add `capsh --drop=...` for a few capabilities inside the container and verify with `grep Cap /proc/self/status`.
