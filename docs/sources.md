# Sources and artifacts

Checked on 2026-12-08. GitHub Actions fetched the published OpenWrt image/root filesystem and NetBSD kernel, recorded hashes, and extracted the OpenWrt raw kernel. See the [offline results](../tests/offline-build-2026-12-08.md). These checks do not establish a boot on our hardware.

## Published NSLU2 OpenWrt pair

Linus Walleij's [NSLU2 revival page](https://dflund.se/~triad/krad/linksys-nslu2/) reports a boot of Linux 6.12.33 on 2025-06-15 and provides:

| Artifact | Intended use |
| --- | --- |
| [OpenWrt root filesystem archive](https://dflund.se/~triad/krad/linksys-nslu2/openwrt-ixp4xx-generic-linksys_nslu2-rootfs.tar.gz) | Extract onto an ext4 USB partition that becomes `/dev/sda1`; use the USB port nearest the power connector. |
| [NSLU2 factory firmware image](https://dflund.se/~triad/krad/linksys-nslu2/openwrt-ixp4xx-generic-linksys_nslu2-squashfs-factory.bin) | Published for `upslug2` after the USB root filesystem is ready. The [OpenWrt recipe](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile) packages APEX and a kernel into this flash container. We unpacked and identified its raw big-endian `zImage`; do **not** TFTP the complete factory image. |

The page does not offer a standalone NSLU2 `zImage`. Our offline extraction produced a candidate raw kernel and hash. A later [RedBoot inventory](../tests/redboot-first-session-2026-12-08.md) established a safe range for a [transfer-only RAM test](tftp-boot.md); kernel execution remains untested.

## Reusable source

- [OpenWrt IXP4xx target at commit `6ffeea6a`](https://github.com/openwrt/openwrt/tree/6ffeea6a003e522200170da4e431cf1009d3b0d2/target/linux/ixp4xx): the [target Makefile](https://github.com/openwrt/openwrt/blob/6ffeea6a003e522200170da4e431cf1009d3b0d2/target/linux/ixp4xx/Makefile) selects `ARCH:=armeb` and kernel 6.18; the [kernel configuration](https://github.com/openwrt/openwrt/blob/6ffeea6a003e522200170da4e431cf1009d3b0d2/target/linux/ixp4xx/config-6.18) has `CONFIG_CPU_BIG_ENDIAN=y`. This pins the 2026-12-08 source snapshot behind the big endian claim.
- [NSLU2 image recipe](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile): appended NSLU2 device tree, APEX second stage, `slugimage.pl` packaging, and a kernel-only factory image. `DEFAULT := n` reflects the 32 MiB RAM constraint.
- [USB root boot arguments](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/patches-6.18/301-ARM-dts-ixp4xx-Boot-NSLU2-from-harddrive.patch): `console=ttyS0,115200n8 root=/dev/sda1 rw rootwait`.
- [APEX build recipe](https://github.com/openwrt/openwrt/blob/main/package/boot/apex/Makefile) and [slugimage pack/unpack tool](https://github.com/openwrt/openwrt/blob/main/scripts/slugimage.pl): preserve the NSLU2 flash layout and Sercomm headers when making a future flash image.
- [NPE Ethernet firmware packaging](https://github.com/openwrt/openwrt/blob/main/package/firmware/linux-firmware/ixp4xx.mk): supplies the IXP4xx NPE firmware used by Linux networking.
- [IXP4xx kernel development guide](https://dflund.se/~triad/krad/ixp4xx/): the author's mainline kernel and TFTP workflow.

## Debian research track

[Debian 13 release notes](https://www.debian.org/releases/trixie/release-notes/issues.en.html) say `armel` has no installer, Debian's packaged kernels support only Raspberry Pi 1/Zero variants, and Debian 13 is the last `armel` release. [Linux 7.3 restored little endian IXP4xx support](https://www.linaro.org/blog/linaros-contributions-to-linux-7-3-platform-updates-and-reducing-scheduling-tail-latency/), but the [author's test](https://lists.openwall.net/linux-kernel/2026/07/08/2682) was on an Avila board, not an NSLU2. The old big endian boot path requires padding and 32-bit byte reversal of the new little endian kernel image. A Debian USB root filesystem cannot simply replace the published big endian OpenWrt root filesystem.
