# Unslung, Debian, and modern OpenWrt boot paths

This note separates three historical NSLU2 boot arrangements from our 2026 RAM-only test. It is an evidence summary, not a flashing procedure.

| System | First Linux image | How USB root is reached | What was installed in flash |
| --- | --- | --- | --- |
| Linksys stock / Unslung 6.x | OEM RedBoot loads a Linux 2.4.22-based kernel and internal filesystem | After Unslung firmware boots, `/sbin/unsling` prepares an external device and Unslung's startup scripts select its root filesystem | Unslung replacement firmware, while keeping RedBoot |
| Debian on NSLU2 | RedBoot loads APEX; APEX loads Linux and an initramfs | The initramfs loads USB support and mounts the disk | APEX, kernel, and initramfs in an NSLU2-specific Sercomm layout; RedBoot remains |
| Published 2025 OpenWrt | OEM RedBoot loads APEX from the flashed factory layout; APEX starts the 6.12.33 kernel with appended device tree | The device tree requests `root=/dev/sda1 rw rootwait`; the author supplies a matching single-partition ext4 USB root | The published factory firmware including APEX and kernel |

The [contemporary Unslung account](https://www.usenix.org/system/files/login/articles/609-chak.pdf) says Unslung replaced the stock firmware and that `unsling` ran only after the new firmware had booted. Its 6.8 procedure formatted a USB device into ext3 root, configuration, and swap partitions. An [earlier Unslung 3.17 README](https://sourceforge.net/projects/nslu/files/Unslung/3.17-beta/) is a reminder that releases differed: its internal flash remained the root filesystem, so old partition instructions cannot be applied wholesale to a modern image. Unslung did not add a general USB boot capability to OEM RedBoot.

[Debian's boot-chain explanation](https://www.cyrius.com/debian/nslu2/boot/) documents why APEX was placed where OEM RedBoot expected a kernel: RedBoot has hard-coded flash offsets and requires Sercomm headers, leaving only about 1 MiB for the original kernel slot. APEX loaded Debian's later kernel and initramfs; the initramfs then handled USB root. These Sercomm constraints apply to the **flash image layout**, not to the raw kernel transferred by our TFTP `load -r`.

The [2025 NSLU2 author](https://dflund.se/~triad/krad/linksys-nslu2/) demonstrated a flashed factory image and a matching ext4 USB root in the port nearest power. OpenWrt's [NSLU2 image recipe](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/target/linux/ixp4xx/image/Makefile) wraps an appended-DTB kernel with APEX, while its [device-tree patch](https://github.com/openwrt/openwrt/blob/53b213b99b9ff801336a44354b9f163847b2a13b/target/linux/ixp4xx/patches-6.12/301-ARM-dts-ixp4xx-Boot-NSLU2-from-harddrive.patch) supplies the USB root argument. This modern root filesystem is **one ext4 partition**; it does not call for Unslung's ext3/conf/swap preparation or `/sbin/unsling`.

## What direct RedBoot RAM boot established

The first transfer put a published raw kernel at `0x01000000`. Its
[checked transfer record](../tests/tftp-ram-transfer-2026-12-08.md) establishes
the bytes in RAM. An early attempt to reach USB root produced inconclusive
LED and network evidence.

The later RAM probe used a matched kernel and initramfs with an explicit
`exec 0x01000000`. It reached Linux 6.12.33 and BusyBox `/init` on Unit A
with OEM RedBoot still installed. This established a direct RedBoot-to-Linux
handoff for the **paired RAM probe**. Starting the unmodified published raw
kernel and mounting the published OpenWrt USB root as `/` remain separate
tests. [RAM hardware record](../tests/ram-boot-2026-12-09.md).

RedBoot's Telnet console ends at handoff. Use the receive-only UART at
`ttyS0,115200n8` for early kernel output and the RAM probe's diagnostic
network shell after userspace comes up. See the
[reproduction steps](revival-journey.md#reproduce-the-working-baseline).
