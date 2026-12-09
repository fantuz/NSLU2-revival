# NSLU2 revival

<!-- project-badges:start -->
<p align="center">
  <!-- Reproducible builds and recovery helpers on the default branch -->
  <a href="https://github.com/fantuz/NSLU2-revival/actions/workflows/build-openwrt-6.18-baseline.yml?query=branch%3Amain"><img src="https://github.com/fantuz/NSLU2-revival/actions/workflows/build-openwrt-6.18-baseline.yml/badge.svg?branch=main" alt="OpenWrt 6.18 NSLU2 baseline build on main" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/actions/workflows/build-network-ram-probe.yml?query=branch%3Amain"><img src="https://github.com/fantuz/NSLU2-revival/actions/workflows/build-network-ram-probe.yml/badge.svg?branch=main" alt="RAM network probe build on main" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/actions/workflows/test-redboot-helper.yml?query=branch%3Amain"><img src="https://github.com/fantuz/NSLU2-revival/actions/workflows/test-redboot-helper.yml/badge.svg?branch=main" alt="RedBoot helper tests on main" height="20"></a>
  <br>
  <!-- Durable hardware facts and the current experimental safety boundary -->
  <a href="docs/hardware-intake.md"><img src="https://img.shields.io/badge/hardware-Linksys%20NSLU2-507269" alt="Hardware: Linksys NSLU2" height="20"></a>
  <a href="docs/first-linux-ram-boot.md"><img src="https://img.shields.io/badge/architecture-ARMv5TE%20big--endian-555555" alt="Architecture: ARMv5TE big-endian" height="20"></a>
  <a href="docs/tftp-boot.md"><img src="https://img.shields.io/badge/boot-RedBoot%20%2B%20TFTP-365aa2" alt="Boot path: RedBoot and TFTP" height="20"></a>
  <a href="docs/recovery.md"><img src="https://img.shields.io/badge/safety-RAM--only%20first-176d5e" alt="Safety boundary: RAM-only first" height="20"></a>
  <a href="docs/roadmap.md"><img src="https://img.shields.io/badge/status-experimental-d97706" alt="Project status: experimental" height="20"></a>
  <br>
  <!-- Repository activity -->
  <a href="https://github.com/fantuz/NSLU2-revival/stargazers"><img src="https://img.shields.io/github/stars/fantuz/NSLU2-revival?style=flat" alt="GitHub stars" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/issues"><img src="https://img.shields.io/github/issues/fantuz/NSLU2-revival" alt="Open issues" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/pulls"><img src="https://img.shields.io/github/issues-pr/fantuz/NSLU2-revival" alt="Open pull requests" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/commits/main"><img src="https://img.shields.io/github/last-commit/fantuz/NSLU2-revival/main" alt="Last commit on main" height="20"></a>
</p>
<!-- project-badges:end -->

A proof of concept for running a recent Linux kernel on an original Linksys NSLU2 (Intel IXP420, 32 MiB RAM, 8 MiB flash) with its root filesystem on USB. This repository records sources, repeatable procedures, firmware provenance, and observed results.

## Status — 2026-12-10

| Item | Evidence and limit |
| --- | --- |
| Modern Linux on our NSLU2 | RedBoot handed off with `exec 0x01000000`. Linux 6.12.33 identified the Linksys NSLU2 and 32 MiB RAM, executed RAM `/init`, and started BusyBox. [Hardware record](tests/ram-boot-2026-12-09.md). |
| Boot control | OEM RedBoot 1.92 was caught over Ethernet, a TFTP RAM load was checked, and serial output works at 115200 8N1. Serial V2 reached its ready marker, but repeated blank received lines prevented a reliable input shell. [Progress ledger](docs/progress.md). |
| RAM network console | Hardware-accepted artifact 16320423392 restores factory MAC `00:14:bf:62:ce:c2` before router DHCP, waits for CRNG readiness, then starts the token-gated PTY shell. Unit A received `192.168.2.177/24` and completed an authenticated interactive session with 16,584 kB available memory. [Corrected hardware record](tests/network-probe-factory-mac-crng-hardware-2026-12-09.md). |
| USB root | The expendable Cruzer Blade now enumerates reliably both by hotplug and at boot as exactly `sda` plus `sda1` (`8:0`/`8:1`) without USB errors. The current RAM probe deliberately lacks block nodes, so no filesystem was opened; read-only inspection and USB-root boot remain unverified. The original Debian media remains set aside. [Progress ledger](docs/progress.md). |
| Other candidates | APEX, NetBSD, and small-OS experiments were built or inspected offline; they have not been booted on this unit. [Offline record](tests/offline-build-2026-12-08.md). |
| Preservation | No experimental image has been written to NSLU2 flash. RedBoot is functional; this project has not changed SysConf. |

The [roadmap](docs/roadmap.md) sets six milestones: baseline/recovery (M1), a hardware-tested DHCP/Telnet RAM console (M2), USB ext4 root (M3), a reproducible lean kernel (M4), optional persistent boot/recovery (M5), and qualified tiny-appliance service profiles (M6). M2 is now accepted on Unit A. The next action is a dedicated read-only USB inspection initramfs with explicit block nodes, identity checks, and an ext4 `ro,noload` mount before any writable-root trial.
## Project files

- [Roadmap and milestones](docs/roadmap.md): goals, acceptance evidence, and integration rules.
- [Progress and evidence ledger](docs/progress.md): verified hardware results, CI-only results, and open questions.
- [Sources and artifacts](docs/sources.md): published downloads and reusable upstream code.
- [Hardware intake and original-media preservation](docs/hardware-intake.md): identify the three units, verify power, and image the surviving USB device.
- [Inspect and recover the unit](docs/recovery.md): serial connection, boot diagnosis, and RedBoot recovery.
- [Catch RedBoot over Ethernet](docs/network-redboot.md): a Linux-host procedure when no serial adapter is available.
- [TFTP transfer to RAM](docs/tftp-boot.md): Debian/Ubuntu host setup, exact image checksum, and a transfer-only RedBoot test.
- [Prepare the published OpenWrt USB root](docs/openwrt-usb-root.md): verify the archive and make one ext4 partition on a fresh key.
- [Graceful front power button](docs/graceful-power-button.md): GPIO-based shutdown and safe reset-button policy for a persistent USB-root image.
- [Optional factory-MAC profile](docs/openwrt-factory-mac.md): restore the per-unit RedBoot MAC in a future DHCP USB-root image without changing the reproducible baseline.
- [Tiny-appliance service profiles](docs/service-profiles.md): recovery, DNS-filtering, and ChaosKey/time roles with architecture and memory gates.
- [First Linux RAM boot](docs/first-linux-ram-boot.md): the original cold-USB trial procedure and observations.
- [RAM initramfs probe](docs/ram-initramfs-probe.md): current serial V2 image and exact checksums.
- [Output-only RAM marker](docs/output-only-ram-marker.md): integrated fallback that prints a unique heartbeat without serial input; hardware trial pending.
- [DHCP RAM network probe](docs/ram-network-probe.md): corrected CI artifact, RedBoot loads, serial output, and Telnet trial.
- [Build the NSLU2 APEX loader](docs/bootloader-build.md): pinned source, compile attempt, and offline validation.
- [Small-OS RAM test matrix](docs/mini-os-tests.md): NetBSD, OpenWrt, and minimal userspace checkpoints.
- [Minimal USB userspace experiment](docs/mini-rootfs.md): a static BusyBox root filesystem for a fresh USB key.
- [Freestanding init probe](mini-os/README.md): a 976-byte userspace marker for a serial USB-root test.
- [Boot session template](tests/boot-session-template.md): record exact commands and observed results.
- [Firmware inventory](firmware/README.md): provenance requirements for images saved here later.

No image has been flashed by this project. Keep the existing RedBoot and SysConf partitions untouched while establishing a working RAM and USB boot path.
