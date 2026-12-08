# Minimal USB userspace experiment

**Status:** the [LED-observable build](https://github.com/fantuz/NSLU2-revival/actions/runs/48051720602) succeeded. The archive has **not** yet booted on an NSLU2. This is a RAM-boot and USB-root test; it does not change NSLU2 flash.

| Artifact | Size | SHA-256 |
| --- | ---: | --- |
| `mini-rootfs.tar.gz` | 101,102 bytes | `b48b72b1a12d0569878e31d97bce43646b1a6d03e597206dc93e2f5080d62e17` |

Download the [build artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48051720602/artifacts/16164035469), extract the ZIP, and verify the inner `mini-rootfs.tar.gz` against the hash above. The [build script](../scripts/build-mini-rootfs.sh) compiles a static big-endian ARM BusyBox 1.37.0 using the pinned OpenWrt 25.12.5 IXP4xx toolchain. The binary is ELF32 ARM EABI5 and has no interpreter or shared-library dependency. The [previous serial-only archive](https://github.com/fantuz/NSLU2-revival/actions/runs/48022668831/artifacts/16151065787) and [freestanding serial probe](../mini-os/README.md) remain available as separate earlier artifacts.

The matching kernel is the [2025 OpenWrt NSLU2 raw zImage with appended device tree](https://dflund.se/~triad/krad/linksys-nslu2/) already extracted and checksummed in the [RAM transfer record](../tests/tftp-ram-transfer-2026-12-08.md). Its device tree requests `root=/dev/sda1 rw rootwait`, so this archive must be extracted to a one-partition ext4 USB key before booting.

## Visible marker without serial

The archive's `/sbin/init` mounts `proc` and `sysfs`, then changes the NSLU2's [device-tree LEDs](https://github.com/torvalds/linux/blob/v6.12/arch/arm/boot/dts/intel/ixp/intel-ixp42x-linksys-nslu2.dts) **before** opening the serial console:

- Red Ready/Status: heartbeat blinking stops; red stays on.
- Both green disk LEDs: stay on.

It then attempts to remount `/` read-only, prints a serial marker, and keeps PID 1 alive in a serial shell loop. The remount is best effort; it does not guarantee a clean power cut. A transition to the stated LED pattern would show that Linux mounted the USB root and ran this PID 1 script. An unchanged LED pattern is inconclusive: USB discovery, root mounting, init execution, sysfs mounting, or LED access could have failed. This minimal archive intentionally has **no DHCP client or SSH server**; no network request is expected from it.

## Prepare and test a separate expendable key

Keep the original USB key and, if possible, the prepared full OpenWrt key separate. Use another expendable key so the full root filesystem remains available for comparison.

1. Identify the new key by model, serial, capacity, and a stable `/dev/disk/by-id/` path on the Linux host. Create one MBR partition and ext4 filesystem on **that verified key only**. This erases its prior contents.
2. Mount partition 1 on the host. Extract the verified `mini-rootfs.tar.gz` as root with `tar --numeric-owner --same-owner --same-permissions -xzpf`. Confirm `/sbin/init` is executable, `/bin/sh` resolves to BusyBox, and `/dev/console` is a character device. Unmount cleanly.
3. With NSLU2 power off, insert this key in the USB port nearest the power plug, the port used by the [published OpenWrt boot](https://dflund.se/~triad/krad/linksys-nslu2/). Keep other USB storage detached.
4. Use the [RAM-only RedBoot load and checksum procedure](first-linux-ram-boot.md), then `exec`. Observe the red Ready/Status and both green disk LEDs for several minutes. Record any transition and the exact RedBoot output in a new test log.

The archive is a **USB root filesystem**, not an initramfs, bootloader, factory firmware, or flash image. It is meant to locate the boot stage after the full OpenWrt image produced a kernel-like blinking status LED but no DHCP request; it cannot diagnose failures before this PID 1 script runs.
