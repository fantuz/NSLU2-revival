# NSLU2 revival

A proof of concept for running a recent Linux kernel on an original Linksys NSLU2 (Intel IXP420, 32 MiB RAM, 8 MiB flash) with its root filesystem on USB. This repository records sources, repeatable procedures, firmware provenance, and observed results.

## Status — 2026-12-08

| Item | Evidence |
| --- | --- |
| Modern Linux on NSLU2 | [Linus Walleij reports a real NSLU2 boot](https://dflund.se/~triad/krad/linksys-nslu2/) with Linux 6.12.33 and an OpenWrt USB root filesystem on 2025-06-15. This is an external result, not a test of our unit. |
| Our units | Three NSLU2 units are available. One still has a small USB memory device inserted; it may be the original Debian root filesystem. [One unit's OEM RedBoot 1.92 has now been caught over Ethernet](tests/redboot-first-session-2026-12-08.md); its flash contents remain unknown. |
| Offline build | An NSLU2-specific APEX second-stage loader, a tiny ARMv5 big-endian init probe, and a static BusyBox USB root filesystem compiled successfully. Published NetBSD and OpenWrt RAM-test kernels were fetched and inspected; [results and hashes](tests/offline-build-2026-12-08.md). None has been booted on our units. |
| Hardware progress | [TFTP-loaded the extracted OpenWrt kernel into RAM and matched its POSIX checksum](tests/tftp-ram-transfer-2026-12-08.md): 3,141,155 bytes, checksum `970996322`. No flash write or kernel execution. |
| Spare USB root | The published OpenWrt archive was extracted to an ext4 key and confirmed unmounted. Its [NSLU2 board rule uses DHCP](tests/usb-rootfs-prep-2026-12-08.md). |
| Next experiment | [Test Linux kernel entry from RedBoot RAM](docs/first-linux-ram-boot.md) with the spare USB key and home-network DHCP visibility. Preserve an image of the old USB device when practical. |
| Debian | Debian 13 `armel` is a possible later experiment using a custom little endian kernel. There is no verified Debian 13 boot on this NSLU2. |

## Project files

- [Sources and artifacts](docs/sources.md): published downloads and reusable upstream code.
- [Hardware intake and original-media preservation](docs/hardware-intake.md): identify the three units, verify power, and image the surviving USB device.
- [Inspect and recover the unit](docs/recovery.md): serial connection, boot diagnosis, and RedBoot recovery.
- [Catch RedBoot over Ethernet](docs/network-redboot.md): a Linux-host procedure when no serial adapter is available.
- [TFTP transfer to RAM](docs/tftp-boot.md): Debian/Ubuntu host setup, exact image checksum, and a transfer-only RedBoot test.
- [Prepare the published OpenWrt USB root](docs/openwrt-usb-root.md): verify the archive and make one ext4 partition on a fresh key.
- [First Linux RAM boot](docs/first-linux-ram-boot.md): cold USB insertion, home-network DHCP, RedBoot `exec`, and observation without serial.
- [Build the NSLU2 APEX loader](docs/bootloader-build.md): pinned source, compile attempt, and offline validation.
- [Small-OS RAM test matrix](docs/mini-os-tests.md): NetBSD, OpenWrt, and minimal userspace checkpoints.
- [Minimal USB userspace experiment](docs/mini-rootfs.md): a static BusyBox root filesystem for a fresh USB key.
- [Freestanding init probe](mini-os/README.md): a 976-byte userspace marker for a serial USB-root test.
- [Boot session template](tests/boot-session-template.md): record exact commands and observed results.
- [Firmware inventory](firmware/README.md): provenance requirements for images saved here later.

The next milestone is a **measured Linux boot from RAM and a fresh USB key**. No image has been flashed by this project. Keep the existing RedBoot and SysConf partitions intact while establishing a working boot path.
