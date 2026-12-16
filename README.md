# NSLU2 revival

<p align="center">
  <a href="https://github.com/fantuz/NSLU2-revival/actions/workflows/build-usb-inspection-ram-probe.yml?query=branch%3Amain"><img src="https://img.shields.io/github/actions/workflow/status/fantuz/NSLU2-revival/build-usb-inspection-ram-probe.yml?branch=main&amp;label=USB%20inspection" alt="USB inspection RAM probe" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/actions/workflows/test-redboot-helper.yml?query=branch%3Amain"><img src="https://img.shields.io/github/actions/workflow/status/fantuz/NSLU2-revival/test-redboot-helper.yml?branch=main&amp;label=RedBoot%20helper" alt="RedBoot helper tests" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/actions/workflows/build-openwrt-6.18-baseline.yml?query=branch%3Amain"><img src="https://img.shields.io/github/actions/workflow/status/fantuz/NSLU2-revival/build-openwrt-6.18-baseline.yml?branch=main&amp;label=OpenWrt%206.18" alt="OpenWrt 6.18 baseline" height="20"></a>
  <br>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--2.0--only-blue.svg" alt="License: GPL-2.0-only" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/stargazers"><img src="https://img.shields.io/github/stars/fantuz/NSLU2-revival?style=flat" alt="GitHub stars" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/issues"><img src="https://img.shields.io/github/issues/fantuz/NSLU2-revival" alt="Open issues" height="20"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/commits/main"><img src="https://img.shields.io/github/last-commit/fantuz/NSLU2-revival/main" alt="Last commit on main" height="20"></a>
  <br>
  <a href="docs/hardware-intake.md"><img src="https://img.shields.io/badge/platform-Linksys%20NSLU2%20%C2%B7%20ARMv5TE-507269" alt="Platform: Linksys NSLU2, ARMv5TE" height="20"></a>
  <a href="docs/mini-os-tests.md"><img src="https://img.shields.io/badge/kernel-Linux%206.12.33-2e7d32" alt="Proven Linux kernel: 6.12.33" height="20"></a>
  <a href="docs/tftp-boot.md"><img src="https://img.shields.io/badge/boot-RAM%2FTFTP%20%C2%B7%20no%20flash%20writes-286090" alt="RAM and TFTP boot; no flash writes" height="20"></a>
</p>

<p align="center">
  <a href="https://github.com/fantuz/NSLU2-revival/archive/refs/heads/main.zip"><img src="https://img.shields.io/badge/Download-Source%20ZIP-16794b?style=for-the-badge&amp;logo=github" alt="Download the main branch as a source ZIP"></a>
  <a href="https://github.com/fantuz/NSLU2-revival/releases"><img src="https://img.shields.io/badge/View-Releases-365aa2?style=for-the-badge&amp;logo=github" alt="Check GitHub Releases for published builds"></a>
</p>

**Source only.** No installable release has been published. The ZIP contains scripts, build instructions and test records. The experiments boot from RAM over TFTP. **Do not flash the device.**

| Start here | What you can check |
| --- | --- |
| [RAM boot record](tests/ram-boot-2026-12-09.md) | Linux 6.12.33 reached BusyBox on a 32 MiB NSLU2. |
| [Combined test plan](tests/combined-usb-power-control-hardware-plan.md) | Reproduce RAM diagnostics and read-only USB inspection. |

<table>
  <tr>
    <td width="50%" align="center"><a href="docs/images/ram-transfer.png"><img src="docs/images/ram-transfer.png" alt="RedBoot reported a matching POSIX checksum after receiving 3,141,155 bytes in RAM"></a><br><sub><a href="tests/tftp-ram-transfer-2026-12-08.md"><b>RAM transfer</b></a> · RedBoot matched the host checksum.</sub></td>
    <td width="50%" align="center"><a href="docs/images/usb-enumeration.png"><img src="docs/images/usb-enumeration.png" alt="Linux detected an 8 GB test drive as sda with one partition, sda1"></a><br><sub><a href="tests/network-probe-factory-mac-crng-hardware-2026-12-09.md#additional-usb-enumeration-evidence"><b>USB detection</b></a> · Linux saw the spare drive and its partition.</sub></td>
  </tr>
</table>

These excerpts come from separate hardware logs. Booting Linux with USB as the root filesystem remains unverified.

A proof of concept for running a recent Linux kernel on an original Linksys NSLU2 (Intel IXP420, 32 MiB RAM, 8 MiB flash) with its root filesystem on USB. This repository records sources, repeatable procedures, firmware provenance, and observed results.

Start with the [revival journey](docs/revival-journey.md) for the history, the working RAM boot procedure, and instructions for adapting it. The [evidence ledger](docs/progress.md) records results and the [roadmap](docs/roadmap.md) tracks the remaining tests. The [outstanding work register](docs/outstanding-work.md) maps every open issue to a proposed improvement, dependency, artifact impact, and closure gate.

## Status — 2026-12-15

| Item | Evidence |
| --- | --- |
| Modern Linux on our NSLU2 | Linux 6.12.33 now boots from RedBoot-loaded RAM on the original 32 MiB unit and reaches an ARMv5 big-endian BusyBox userspace. Serial evidence records the NSLU2 device tree, USB controllers, roughly 23 MiB usable RAM, and `/init` execution. The image is RAM/TFTP-only and disappears at reboot. |
| Network recovery path | Unit A restored the factory MAC, obtained a router lease, waited for CRNG and opened an interactive shell. The operator saw `Denied` for the dummy token and the [v7 session](tests/unit-a-v7-2026-12-15.md) recorded a successful login with the valid token. [Earlier network trial](tests/network-probe-factory-mac-crng-hardware-2026-12-09.md). |
| RedBoot and flash safety | [OEM RedBoot 1.92 is catchable over Ethernet](tests/redboot-first-session-2026-12-08.md), and the improved helper can retain an interactive console. No project test has written RedBoot, SysConf, Loader, Kernel, Ramdisk, the FIS directory, or any other flash region. |
| Spare USB root | The exact published OpenWrt root archive is on an expendable ext4 key. Hardware has enumerated the key and read it, but the [first inspection candidate was retired](tests/usb-inspection-hardware-2026-12-10.md) after a manual read-only mount allowed ext4 orphan cleanup. The replacement procedure sets both disk and partition read-only at the block layer before mounting. |
| Combined diagnostic | [Unit A v7 results](tests/unit-a-v7-2026-12-15.md) include three successful read-only campaigns in one boot on the connector nearest the power jack, all 24 file checks, zero recorded writes, clean unmounts and front-button power-off. The [earlier v6 trial](tests/unit-a-ram-usb-power-2026-12-15.md) needed a temporary fix. |
| OpenWrt USB boot | The [Linux host preflight](docs/usb-host-preflight.md) preserves the single Cruzer and rechecks its saved disk image with the key unplugged. The physical backup and clean ext4 result are pending. USB as `/` and `procd` as PID 1 have yet to be demonstrated. |
| Two USB ports | The [two-key copy plan](tests/dual-usb-copy-plan.md) covers mounted ext4 images in CI and two future physical trials. Keep the 4 GB key detached during v7 and the Cruzer backup. |
| Debian | Debian 13 `armel` is a possible later experiment using a custom little endian kernel. There is no verified Debian 13 boot on this NSLU2. |

The independent [2025 Linux 6.12.33/OpenWrt result](https://dflund.se/~triad/krad/linksys-nslu2/) remains the source of the matching kernel and USB root filesystem. This project has now independently proven the kernel and RAM userspace path on its own unit, but not yet the publisher's writable OpenWrt-root boot.

## Release readiness

Original NSLU2-revival code and documentation are licensed under
[GPL-2.0-only](LICENSE). Third-party kernels, firmware, libraries, toolchains,
and reference images retain their own licenses; see the
[component notices](THIRD-PARTY-NOTICES.md) and
[source-provenance ledger](SOURCE-PROVENANCE.md).

The existing diagnostics build now feeds a deterministic, allowlisted release
packager. It deliberately reports `publication_status: blocked` until the
Linux 6.12.33 corresponding-source chain, remaining runtime notices, NPE-B
byte identity, and the combined hardware gate are complete. CI artifacts are
candidates, not public firmware releases.

- [Read-first operator boundary](release/README-FIRST.md)
- [Release checklist](RELEASE-CHECKLIST.md)
- [Draft v0.1.0-alpha.1 notes](docs/releases/v0.1.0-alpha.1.md)
- [Contribution policy](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## Project files

- [Sources and artifacts](docs/sources.md): published downloads and reusable upstream code.
- [Hardware intake and original-media preservation](docs/hardware-intake.md): identify the three units, verify power, and image the surviving USB device.
- [Inspect and recover the unit](docs/recovery.md): serial connection, boot diagnosis, and RedBoot recovery.
- [Catch RedBoot over Ethernet](docs/network-redboot.md): a Linux-host procedure when no serial adapter is available.
- [TFTP transfer to RAM](docs/tftp-boot.md): Debian/Ubuntu host setup, exact image checksum, and a transfer-only RedBoot test.
- [Prepare the published OpenWrt USB root](docs/openwrt-usb-root.md): verify the archive and make one ext4 partition on a fresh key.
- [First Linux RAM boot experiment](docs/first-linux-ram-boot.md): the original direct USB-root attempt and its setup.
- [Combined hardware test plan](tests/combined-usb-power-control-hardware-plan.md): exact artifact, RedBoot checksums, RAM/network checks, guarded USB inspection and power acceptance.
- [Combined hardware result template](tests/combined-hardware-result-template.md): one redacted record for artifact identity, RAM attestation, USB no-write evidence, memory snapshots and terminal power results.
- [Outstanding work and issue plan](docs/outstanding-work.md): proposals, dependencies, artifact boundaries and closure evidence for every open issue.
- [Guarded RAM-to-USB OpenWrt handoff design](docs/openwrt-switchroot-handoff.md): the separate two-boot architecture proposed only after the read-only gate passes; it is not yet implemented or authorized for hardware.
- [Retired first USB inspection trial](tests/usb-inspection-hardware-2026-12-10.md): useful hardware evidence and why block-layer read-only protection is mandatory.
- [Factory-MAC profile](docs/openwrt-factory-mac.md): preserve each unit's RedBoot identity when moving toward a durable OpenWrt root.
- [Modern OpenWrt kernel profile](docs/openwrt-6.18-kernel.md): reproducible newer-kernel work kept separate from the accepted 6.12 hardware baseline.
- [Build the NSLU2 APEX loader](docs/bootloader-build.md): pinned source, compile attempt, and offline validation.
- [Small-OS RAM test matrix](docs/mini-os-tests.md): NetBSD, OpenWrt, and minimal userspace checkpoints.
- [Minimal USB userspace experiment](docs/mini-rootfs.md): a static BusyBox root filesystem for a fresh USB key.
- [Freestanding init probe](mini-os/README.md): a 976-byte userspace marker for a serial USB-root test.
- [Boot session template](tests/boot-session-template.md): record exact commands and observed results.
- [Three-unit inventory template](tests/unit-inventory-template.md): keep Unit A, B and C hardware and recovery evidence separate.
- [Tiny-appliance service profiles](docs/service-profiles.md): later native big-endian roles and their memory and soak gates.
- [Firmware inventory](firmware/README.md): provenance requirements for images saved here later.

## Milestones

1. Complete the [v7 network evidence](tests/combined-usb-power-control-hardware-plan.md) with both token outcomes and transfer checksums in one session. Test reboot with USB detached. Optionally qualify the farther connector separately.
2. [Back up the existing Cruzer and verify the copy offline](docs/usb-host-preflight.md), then implement and independently review the separate explicit-confirmation RAM artifact described in the [guarded handoff design](docs/openwrt-switchroot-handoff.md).
3. Perform one controlled writable `switch_root` trial and observe `procd` as PID 1, `/dev/sda1` as the root filesystem, home-router DHCP, the factory MAC, memory headroom, remote access, and a clean shutdown followed by a clean host-side filesystem check.
4. Repeat the cold TFTP/handoff cycle before testing persistence or target-side power control.
5. Only after repeatable cold boots should the project consider durable boot changes, application services, or a Debian experiment.

No image has been flashed by this project. Keep the existing RedBoot and SysConf partitions intact while establishing a sturdy, repeatable USB-root procedure.
