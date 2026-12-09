# Roadmap

**Project goal:** establish a repeatable way to boot a modern Linux userspace on an original 32 MiB Linksys NSLU2 while preserving its existing flash and original USB media. OpenWrt Linux 6.12.33 is the working kernel candidate; a different distribution can follow once boot, network, and USB root are measured.

This page is a plan, not a claim that every stage works on hardware. [Progress and evidence](progress.md) records what was actually observed. [Test records](../tests/) carry commands, checksums, and logs.

| Milestone | Status on 2026-12-09 | Acceptance evidence |
| --- | --- | --- |
| **[M1 — Baseline and recovery](https://github.com/fantuz/NSLU2-revival/issues/10)** | Working-unit baseline complete; the other two units and serial input remain to inventory | OEM RedBoot 1.92 caught over Ethernet; TFTP RAM load checked; Linux 6.12.33 identifies the NSLU2 and executes BusyBox `/init` in RAM. The V2 marker was observed, but no reliable bidirectional serial shell. No flash write was made by this project. |
| **[M2 — RAM DHCP/Telnet hardware](https://github.com/fantuz/NSLU2-revival/issues/11)** | Partial hardware pass; corrected shell pending | Hardware proved NPE-B/eth0, static fallback at `192.168.0.77`, ping, and TCP 2323. The earlier image then failed PTY allocation. Load the [PTY-corrected DHCP RAM probe](ram-network-probe.md), verify both RedBoot checksums and the repeated token, and save one accepted token-gated shell session. A DHCP lease and corrected board shell remain unverified. |
| **[M3 — USB ext4 root](https://github.com/fantuz/NSLU2-revival/issues/12)** | Pending M2 or another control channel | Detect the expendable key, create or discover `/dev/sda1`, mount ext4 first for inspection, then run the published OpenWrt root filesystem. Record `/proc/mounts`, boot log, network address, and a repeated clean boot/shutdown. Keep the original Debian key aside. |
| **[M4 — Reproducible lean kernel](https://github.com/fantuz/NSLU2-revival/issues/13)** | Pending a stable M2/M3 baseline | Reproduce a kernel from a recorded source commit and saved `.config`; change one group of options at a time; compare compressed size, decompressed Image, boot memory, Ethernet, USB, and ext4. Preserve the known-working RAM image. A different userspace such as Debian is a subsequent experiment on the fresh key. |
| **[M5 — Optional persistent boot and recovery](https://github.com/fantuz/NSLU2-revival/issues/14)** | Deferred | Only after M2–M4: document backup of original flash and USB, a verified recovery path, a reviewed persistent image, and a separate explicit decision to flash. The proof of concept does not require a flash write. |
| **[M6 — Tiny-appliance service profiles](https://github.com/fantuz/NSLU2-revival/issues/16)** | Design captured; pending a stable M2–M4 base | Qualify one bounded role at a time from the [service-profile plan](service-profiles.md). Preserve source/package locks, at least 8 MiB idle `MemAvailable`, controlled shutdown, explicit port/log limits, repeated cold boots, workload evidence, and a 24–72 hour soak. |

## Immediate sequence

1. Continue M2 with **both USB ports empty** and serial receive-only. The first hardware run proved NPE/Ethernet, static fallback, ping, and TCP 2323, then exposed a PTY-allocation defect. The [network probe build record](../tests/ram-network-build-2026-12-09.md) identifies the corrected CI artifact; its repeated token and PTY-backed shell still require a board trial, and no DHCP lease has been observed.
2. If M2 fails, preserve the full serial and host logs. Separate firmware/PHY startup, link, DHCP, IP reachability, and Telnet/PTY failures before changing the image. The [output-only RAM marker](output-only-ram-marker.md) is an integrated, CI-checked fallback for isolating serial output; it has not been tried on this board.
3. For M3, add a block device node for the spare key: the minimal initramfs has no `/dev/sda1`. A fixed one-key trial can stage block major 8, minor 1; a later multi-key/hub procedure should discover devices via sysfs or `mdev`. Mount read-only for the first inspection.
4. After a working M2/M3 baseline, start M4 as a separate kernel branch. The current probe patches a published zImage's device tree; it does not rebuild or shrink the kernel. Keep M5 optional.
5. Treat M6 as three separate appliance experiments, not a package bundle: recovery shepherd first, then a DNS canary and ChaosKey/time node after the base image has measurable headroom.

## Integration and evidence rules

- Treat each PR as an incremental change. Record its base and dependent PRs. Merge the oldest dependency first, retarget the child to `main`, and inspect the resulting diff before the next merge.
- A conflict resolution must retain each PR's unique behavior or explicitly document why it was superseded. Rebuild and regenerate checksums whenever image bytes change. Historical checksums remain labeled with their original artifact.
- After merging, verify each intended head commit is in `main` history and that unique files and behavior are present. Update this roadmap, [progress ledger](progress.md), and the relevant test record.
- Distinguish **offline/CI pass**, **hardware observation**, and **working boot path**. A shell prompt, USB detection, or DHCP client configuration alone does not prove a mounted USB root or a usable network shell.
- M1–M4 use RAM and expendable USB media, without flashing. M5 requires a separately reviewed image, a recovery plan, and explicit authorization. Do not modify RedBoot or SysConf during these milestones.

## Kernel-size direction

The current [CI build](https://github.com/fantuz/NSLU2-revival/actions/runs/48225503966) measured a 3,141,223-byte patched zImage, an 11,038,520-byte decompressed Image, and a 261,068-byte initramfs. Kernel rebuilding offers more room than removing small BusyBox applets. Candidates for a dedicated USB ext4 build include size optimization and dropping filesystem and board drivers that the NSLU2 does not use. Keep PCI, EHCI/OHCI, USB storage, SCSI disk, ext4, Ethernet/NPE/QMGR/firmware loading, serial, and swap until the final boot path is measured. The published June 2025 binary's exact `.config` is not available here, so candidate removals need a reproducible build and board comparison.
