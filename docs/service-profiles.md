# Tiny-appliance service profiles

This page defines possible **single-purpose** roles for the three NSLU2 units after the RAM network console, USB root, and Linux 6.18 baseline are qualified. It implements no service, changes no device, and authorizes no flash write. Hardware acceptance is tracked in [M6 issue #16](https://github.com/fantuz/NSLU2-revival/issues/16).

The design rule is one primary role per unit at first. A 32 MiB machine can still be useful when its workload is bounded, observable, and easy to recover; it is a poor miniature general-purpose server.

## Platform constraints

- CPU and package ABI are ARMv5TE **big-endian**: OpenWrt `armeb_xscale`, not the common little-endian `armv5` ABI.
- RAM is 32 MiB. The working RAM probe reported roughly 17–18 MiB available after a minimal boot, but every persistent build must be measured again.
- USB storage is slower and less durable than modern internal flash. Logs, databases, queues, and write amplification must be bounded.
- The first deployment remains RAM/TFTP plus an expendable USB root. RedBoot and SysConf stay untouched.
- A service profile is not qualified merely because its package installs or its process starts.

## Why ordinary GHCR containers are not a runtime

Conventional OCI images labeled `linux/arm/v5` are normally built for little-endian ARM. The [OCI image configuration](https://github.com/opencontainers/image-spec/blob/main/config.md#properties) records architecture and optional variant, but has no separate endianness field. An NSLU2 binary must instead target the big-endian `armeb-openwrt-linux-muslgnueabi` ABI.

Containerd, Podman, namespaces, cgroups, overlay storage, and QEMU user emulation would also consume memory better reserved for the service. Therefore:

- do not run generic GHCR/Docker images on the NSLU2;
- build native OpenWrt packages or static `armeb` binaries from pinned sources;
- GHCR may hold an OCI **artifact**, tar archive, manifest, SBOM, or checksums for off-device distribution;
- unpack and verify those artifacts on the build host, not through a container runtime on the NSLU2.

## Profile A — recovery shepherd

**Purpose:** make one NSLU2 help recover and refresh the other units.

Candidate components:

- isolated DHCP/BOOTP plus TFTP using a minimal `dnsmasq` configuration or `atftpd`;
- `ser2net` for a deliberately scoped serial console gateway;
- append-only boot and test logs on expendable USB storage;
- a small read-only endpoint for manifests and checksums, if measurement permits it.

Security boundary:

- connect this role only to a bench switch, recovery VLAN, or otherwise isolated interface;
- never expose TFTP, RedBoot access, or an unauthenticated serial gateway to the normal home LAN or Internet;
- bind each service to the recovery interface and use an allowlist of client MAC/IP addresses where practical;
- rotate and cap logs; preserve artifacts on the build host as the durable source of truth.

This is the first-choice profile because it directly improves the repeatability of every later NSLU2 refresh.

## Profile B — DNS filtering canary

**Purpose:** provide small, observable DNS filtering without recreating the Pi-hole application stack.

Candidate components:

- OpenWrt `dnsmasq`;
- [`adblock-fast`](https://git.openwrt.org/feed/packages/tree/net/adblock-fast/README.md) to compile a bounded block list;
- a curated initial list of roughly 5,000–20,000 domains;
- no LuCI, PHP, FTL, SQL database, or continuously growing query-history store.

Deployment policy:

1. Run it as a secondary/canary resolver first.
2. Confirm list generation does not exhaust memory.
3. Measure normal and worst-case query load.
4. Promote it only after a 24–72 hour soak with no OOM, service restart, or unbounded log growth.
5. Keep a known-good upstream resolver available so this experiment cannot disable the home network.

The domain count is a starting bound, not a target. Reduce it if idle memory or reload time misses the gate below.

## Profile C — ChaosKey, time, and telemetry

**Purpose:** turn USB and the RTC into a small infrastructure-observation node.

Candidate components:

- [ChaosKey](https://altusmetrum.org/ChaosKey/) through the mainline [Linux USB ChaosKey driver](https://github.com/torvalds/linux/blob/v6.18/drivers/usb/misc/chaoskey.c);
- `CONFIG_HW_RANDOM=y` plus `CONFIG_USB_CHAOSKEY=y` in a dedicated, measured kernel variant;
- BusyBox `ntpd` as a LAN time client/server;
- optional `mosquitto-nossl` only on a trusted VLAN, with persistence disabled and strict queue/client limits;
- small health metrics for entropy-source presence, sample health, uptime, temperature/sensors if later attached, and service state.

Entropy policy:

- let the kernel hwrng/CSPRNG path consume ChaosKey output;
- use the resulting kernel CSPRNG locally for SSH keys, nonces, and services;
- do **not** publish raw ChaosKey bytes as another machine's sole trusted entropy source;
- export health and throughput observations, or at most a separately designed signed public beacon;
- do not add `rngd` automatically: first verify the modern kernel path and measure whether a userspace feeder adds value.

The current generic OpenWrt IXP4xx configuration must be checked explicitly because ChaosKey support is not part of the proven baseline.

## Package and source policy

A package appearing in an `armeb_xscale` snapshot feed proves availability, not compatibility with our pinned firmware. Each profile must:

1. pin the same OpenWrt source commit, package-feed commits, toolchain, and kernel ABI used for its base image;
2. build selected packages in that source environment;
3. save the expanded and differential configs, package manifest, source locks, compiler identity, SBOM if generated, SHA-256, and POSIX `cksum`;
4. reject arbitrary packages copied from a later snapshot;
5. publish artifacts only after an exact allowlist check.

Package archive size is a storage measurement, not process RSS. No service is accepted from package size alone.

## Qualification gate

Measure each role after a cold boot, after 10 minutes idle, under a representative workload, and after a 24–72 hour soak.

Required evidence:

- `/proc/meminfo`, slab usage, and per-process `VmRSS`;
- at least **8 MiB `MemAvailable` at idle**;
- no OOM event, kernel warning, crash, or unexpected service restart;
- no sustained swap I/O while idle;
- bounded logs, leases, block lists, queues, and retained files;
- listening sockets match an explicit allowlist;
- controlled shutdown leaves the ext4 USB root clean;
- three successful cold boots on Unit A, then two on Units B and C;
- both NSLU2 USB ports sampled for any role that depends on USB.

Record boot time, workload parameters, service versions, and the exact rollback image. A failure returns the device to the last known-good kernel/root pair before changing another variable.

## Fleet sequence

1. Qualify the unmodified Linux 6.18/USB-root baseline.
2. Measure a package-minimal base with networking, SSH, USB storage, ext4, RTC, and graceful power-off.
3. Add exactly one service profile to Unit A.
4. Pass cold-boot, workload, shutdown, and soak gates.
5. Rebuild from the recorded locks and repeat on Units B and C only if desired.
6. Combine roles only after their separate memory and failure behavior is understood.

A sensible initial assignment is:

| Unit | Primary role | Reason |
| --- | --- | --- |
| A | Recovery shepherd | Improves recovery and logging for the fleet. |
| B | DNS filtering canary | Useful but easy to bypass during qualification. |
| C | ChaosKey/time/telemetry | Exercises USB/RTC without a heavy application stack. |

## Deferred or unsuitable first roles

Defer until the base is stable and measured:

- read-only USB file service; if SMB is eventually required, evaluate `ksmbd` before Samba 4;
- NUT/UPS, USB sensor, or serial-device gateways;
- lightweight SNMP/health reporting.

Avoid as initial roles:

- VPN termination or general routing/firewall duty;
- full Pi-hole, Unbound, SmartDNS, database-backed dashboards, or heavy web interfaces;
- Prometheus exporters or other large Go runtimes;
- mail, relational databases, build jobs, or writable multi-user NAS workloads;
- any service that makes the NSLU2 a single point of failure for the home network.

The point is not to maximize process count. It is to produce small, characterful appliances whose behavior can still be reproduced and understood.
