# NSLU2 revival

A proof of concept for running a recent Linux kernel on an original Linksys NSLU2 (Intel IXP420, 32 MiB RAM, 8 MiB flash) with its root filesystem on USB. This repository records sources, repeatable procedures, firmware provenance, and observed results.

## Status — 2026-12-09

| Item | Evidence and limit |
| --- | --- |
| Modern Linux on our NSLU2 | RedBoot handed off with `exec 0x01000000`. Linux 6.12.33 identified the Linksys NSLU2 and 32 MiB RAM, executed RAM `/init`, and started BusyBox. [Hardware record](tests/ram-boot-2026-12-09.md). |
| Boot control | OEM RedBoot 1.92 was caught over Ethernet, a TFTP RAM load was checked, and serial output works at 115200 8N1. Serial V2 reached its ready marker, but repeated blank received lines prevented a reliable input shell. [Progress ledger](docs/progress.md). |
| RAM network console | The first board trial proved NPE-B/Ethernet, static fallback at `192.168.0.77`, ping, and TCP 2323. That image exposed missing BusyBox devpts support; the PTY-corrected artifact passes CI, but a DHCP lease and corrected token-gated board shell remain unverified. [Build and hardware record](tests/ram-network-build-2026-12-09.md). |
| USB root | The expendable Cruzer Blade was prepared with the published OpenWrt ext4 rootfs and detected as `sda: sda1` during a modern RAM boot. No USB-root mount or full OpenWrt userspace boot is verified. The original Debian media remains set aside. [Preparation record](tests/usb-rootfs-prep-2026-12-08.md). |
| Other candidates | APEX, NetBSD, and small-OS experiments were built or inspected offline; they have not been booted on this unit. [Offline record](tests/offline-build-2026-12-08.md). |
| Preservation | No experimental image has been written to NSLU2 flash. RedBoot is functional; this project has not changed SysConf. |

The [roadmap](docs/roadmap.md) sets six milestones: baseline/recovery (M1), a hardware-tested DHCP/Telnet RAM console (M2), USB ext4 root (M3), a reproducible lean kernel (M4), optional persistent boot/recovery (M5), and qualified tiny-appliance service profiles (M6). The next action is the [corrected RAM network trial](docs/ram-network-probe.md) with both USB ports empty and receive-only serial.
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
