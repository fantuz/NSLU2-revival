# Staged RAM boot and small-OS tests

**Status:** research and proposed tests. No image in this matrix has been booted on our three NSLU2 units.

These tests establish one capability at a time while retaining the existing RedBoot and flash contents. First complete [hardware intake and original-media imaging](hardware-intake.md). Keep the original USB key detached during tests; use a different key or a verified clone. Start on a unit without original media.

## Test matrix

| Stage | Image and method | What a pass proves | What it does not prove |
| --- | --- | --- | --- |
| 0. RedBoot inventory | Serial console; interrupt automatic boot and record banner, RAM map, `help`, and read-only flash inventory. | Power, UART, CPU, and the actual RedBoot build are observable. | That any new kernel or filesystem will boot. |
| 1. NetBSD kernel | TFTP a decompressed, published NSLU2 `netbsd-NSLU2.bin` into RAM; attempt the documented `go` path after checking the unit's RAM map. | Kernel entry, early console, and hardware discovery if serial output appears. | A usable root filesystem or recent hardware validation by NetBSD. |
| 2. OpenWrt kernel and USB root | TFTP a **raw** big-endian NSLU2 kernel with its device tree appended; use its matching ext4 USB root filesystem on a separate key. | Modern Linux kernel, USB storage, root mount, and shell if all stages complete. | That the same image is safe to flash or that it works on every hardware revision. |
| 3. Minimal USB root | Use the same raw kernel with the [freestanding init probe](../mini-os/README.md) or a [static BusyBox root filesystem](mini-rootfs.md) on a fresh USB key. | A small, independent userspace can run after the kernel mounts USB root. | Probe-only testing cannot prove shell or network operation. |
| 4. Tiny initramfs | Build a minimal big-endian kernel with a small built-in initramfs and `/init`, then TFTP it. | Kernel and userspace can run without USB storage. | Long-term usability or sufficient memory for larger services. |

Record each attempt in the [boot session template](../tests/boot-session-template.md), including image hashes, byte lengths, exact commands, and the complete serial transcript. Stop after the first unexplained failure and preserve the output before changing one variable.

## Stage 0: establish this unit's boot environment

The OEM RedBoot has NSLU2-specific behavior: it uses fixed flash offsets and Sercomm headers. Historical Debian firmware kept RedBoot and placed [APEX as a second-stage loader](https://www.cyrius.com/debian/nslu2/boot/) to handle a larger kernel. Record the existing banner and memory range before selecting any TFTP load address. Do not run `fis write`, `fis create`, `fconfig`, `upslug2`, or other flash-changing commands during these tests.

## Stage 1: published NetBSD checkpoint

The [NetBSD 10.2 `evbarm-earmv5eb` kernel directory](https://wwwcdn.netbsd.org/pub/NetBSD/NetBSD-10.2/evbarm-earmv5eb/binary/kernel/) lists `netbsd-NSLU2.bin.gz` and a `SHA512` manifest. [`prepare-mini-os.sh`](../scripts/prepare-mini-os.sh) fetched both, verified the release checksum, and decompressed the raw `.bin`; see [offline results](../tests/offline-build-2026-12-08.md). The presence of an official build artifact is **not** evidence of a NetBSD 10.2 boot on our hardware.

The [NetBSD NSLU2 README](https://github.com/NetBSD/src/blob/netbsd-10/sys/arch/evbarm/nslu2/README) records this older RAM boot sequence:

```text
redboot> ip_address -h 192.168.0.2
redboot> load -r -b 0x200000 netbsd.bin
redboot> go
```

Treat those commands and `0x200000` as **historical hypotheses**, not a script for our units. Check the actual RedBoot `help`, RAM map, selected binary size, TFTP server address, and entry behavior first. The README was last revised in 2009. A serial kernel banner followed by a root-mount failure is a useful partial result; it is not a successful OS boot. NetBSD root filesystem preparation is a separate later step.

## Stage 2: recent OpenWrt baseline

[Linus Walleij reports an NSLU2 boot](https://dflund.se/~triad/krad/linksys-nslu2/) on Linux 6.12.33, dated 2025-06-15. That page publishes a factory firmware image and a matching OpenWrt root filesystem archive. Prepare the archive on a **new** ext4 USB key with a single `/dev/sda1` partition, preserving Unix ownership, permissions, and links. The reported setup uses the USB port nearest the power connector.

The [OpenWrt NSLU2 image recipe](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile) produces `kernel-bin | append-dtb`, then wraps that kernel with APEX and Sercomm data in `factory.bin`. Our [offline extraction](../tests/offline-build-2026-12-08.md) used a pinned [`slugimage.pl`](https://github.com/openwrt/openwrt/blob/6ffeea6a003e522200170da4e431cf1009d3b0d2/scripts/slugimage.pl) to recover the **raw kernel**. Do not TFTP `factory.bin` as if it were a raw kernel. Do not pair an arbitrary newer kernel with the 2025 root filesystem's kernel modules.

The [OpenWrt device-tree patch](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/patches-6.18/301-ARM-dts-ixp4xx-Boot-NSLU2-from-harddrive.patch) sets `console=ttyS0,115200n8 root=/dev/sda1 rw rootwait`. The current target config enables big-endian ARM, an appended device tree, ext4, and USB storage. The NSLU2 image is [present in source but disabled by default](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile) because the board has only 32 MiB RAM. A raw-kernel TFTP `load`/`exec` sequence remains to be established from our actual RedBoot output; see the [TFTP playbook](tftp-boot.md).

## Stage 3: minimal USB root

The [freestanding probe](../mini-os/README.md) is a library-free ARMv5 big-endian `/sbin/init` that only prints a serial marker and stays alive. Its [offline build](../tests/offline-build-2026-12-08.md) succeeded, but a serial log is needed to observe it on hardware. The [mini-rootfs procedure](mini-rootfs.md) builds a more useful static BusyBox shell and essential device nodes on a **new** ext4 key; its offline build also succeeded. Both pair with the extracted 2025 OpenWrt kernel; only a hardware boot can establish compatibility with it.

## Stage 4: tiny self-contained Linux

Only after one matching kernel has produced useful serial output, build a tiny initramfs with a single `/init` that reports `uname`, `/proc/meminfo`, and USB discovery, then provides a serial shell. Use a statically linked **big-endian ARM** userland and include it in the kernel image. The [Linux initramfs documentation](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html) describes this mechanism. Keep the archive small enough for a 32 MiB machine and measure the built image and boot-time free memory. This is a new project experiment, not a previously verified NSLU2 image.

No stage here changes flash. A successful RAM test should return to the original boot path after power cycling. Preserve the original media image and all serial logs outside the public repository when they contain identifiers or secrets; publish hashes and redacted findings.
