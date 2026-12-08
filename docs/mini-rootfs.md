# Minimal USB userspace experiment

**Status:** the [build succeeded](https://github.com/fantuz/NSLU2-revival/actions/runs/48022668831). The 100,807-byte archive and its SHA-256 are in [the results log](../tests/offline-build-2026-12-08.md); download the [build artifact](https://github.com/fantuz/NSLU2-revival/actions/runs/48022668831/artifacts/16151065787). No NSLU2 hardware boot has been attempted.

The [build script](../scripts/build-mini-rootfs.sh) compiles a static, big-endian ARM BusyBox 1.37.0 using the pinned [OpenWrt 25.12.5 IXP4xx toolchain](https://downloads.openwrt.org/releases/25.12.5/targets/ixp4xx/generic/). It packages `/sbin/init`, `/bin/sh`, a serial shell loop, and essential `/dev` nodes as `mini-rootfs.tar.gz`. Its `/sbin/init` prints a marker, `uname -a`, and `/proc/meminfo` to the serial console. There are no network services or kernel modules in this root filesystem.

The intended kernel is the **matching raw 2025 NSLU2 OpenWrt `zImage`** extracted from [Linus Walleij's published factory image](https://dflund.se/~triad/krad/linksys-nslu2/); it already expects `root=/dev/sda1` on USB. Its [offline extraction and hash](../tests/offline-build-2026-12-08.md) are recorded separately. The tiny userspace was built later with a static C library, so a hardware test must confirm it runs under that kernel.

## Prepare a fresh USB key

1. Complete [original-media preservation](hardware-intake.md). Use a **different, expendable** USB key. Identify it by model, capacity, and `/dev/disk/by-id` path on the Linux host before any formatting.
2. Create one Linux partition on that fresh key, occupying the space intended for the test. Confirm its partition symlink ends in `-part1` and points to the expected key. Format **that partition** as ext4. This erases its previous contents.
3. Mount the new ext4 partition on the host. Extract `mini-rootfs.tar.gz` there as root using GNU tar's `--numeric-owner -xpf` options. Preserving the `/dev/console` character node, BusyBox symlinks, modes, and root ownership is required. Verify `/sbin/init` is executable and `/bin/sh` resolves to BusyBox on the mounted key. Unmount it cleanly.
4. Insert the new key into the NSLU2's USB port nearest the power connector **only while power is off**. Keep the original key detached.

Use the [TFTP RAM-boot playbook](tftp-boot.md) for the kernel. Record this unit's serial RedBoot banner, RAM range, exact `load`/`exec` commands, and full boot log before trying to boot. If Linux prints `NSLU2 mini rootfs reached userspace` and shows a serial shell, the kernel, USB root mount, static userland, and console path have all worked together. A root-mount failure or missing init marker is a useful partial result to diagnose from the serial log.

The tar archive is a **USB root filesystem**, not an initramfs, NSLU2 factory firmware, or flash image. No step in this experiment writes the NSLU2's flash.
