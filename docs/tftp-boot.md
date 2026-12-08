# TFTP boot from RAM

**Status:** proposed; no TFTP test has yet been run on this unit.

The purpose of this test is to run a known matching OpenWrt kernel and USB root filesystem while leaving the old flash image untouched. The IXP4xx revival author [documents UART and TFTP for mainline kernel development](https://dflund.se/~triad/krad/ixp4xx/), and [NSLU2 RedBoot TFTP-to-RAM booting](https://wiki.netbsd.org/tutorials/how_to_install_netbsd_on_the_linksys_nslu2___40__slug__41___without_a_serial_port__44___using_nfs_and_telnet/) has been demonstrated historically.

## Inputs

- A complete serial boot log and RedBoot inventory from [recovery](recovery.md), including the RAM range and supported `load` and `exec` commands.
- A Linux host with Ethernet connected to the NSLU2 and a TFTP server on an isolated network.
- An ext4 USB key prepared from the [published OpenWrt root filesystem archive](https://dflund.se/~triad/krad/linksys-nslu2/), preserving Unix ownership, modes, and links. Put it in the NSLU2 port nearest the power connector; leave the other port and hub disconnected for the first test.
- A matching **raw big endian `zImage` with the NSLU2 DTB appended**. We [extracted and hashed a candidate](../tests/offline-build-2026-12-08.md) from the published 2025 factory image with [`slugimage.pl --unpack`](https://github.com/openwrt/openwrt/blob/6ffeea6a003e522200170da4e431cf1009d3b0d2/scripts/slugimage.pl). Alternatively, build both kernel and root filesystem from the same pinned OpenWrt revision. The [image recipe](https://github.com/openwrt/openwrt/blob/main/target/linux/ixp4xx/image/Makefile) wraps the raw kernel with APEX and Sercomm data. Do not TFTP the complete `factory.bin` or mix a current kernel with the 2025 root filesystem's kernel modules.

## Test sequence

1. Record the raw kernel's file name, byte size, SHA-256, source revision, endianness, and appended DTB. Record the USB key layout and root filesystem archive SHA-256.
2. Start the TFTP server and verify from the host that it serves the intended raw kernel file.
3. Interrupt RedBoot from the serial terminal. Set the host address, load the raw kernel into a RAM address checked against this unit's RedBoot memory banner and kernel size, and start it with RedBoot's Linux `exec` command. Record the **exact** commands in the [test template](../tests/boot-session-template.md).
4. Capture the complete serial output. Check kernel decompression, device-tree identification, USB storage enumeration, `/dev/sda1` root mount, an interactive shell, and Ethernet initialization.
5. On a failed RAM boot, power-cycle to return to the existing flash boot path. Record the failure stage before changing the image or commands.

The published NSLU2 TFTP examples boot older BSD images; their RAM addresses and `go` command are not a copy-and-paste Linux 6.x procedure. We will set the Linux load address and `exec` arguments after reading this unit's RedBoot output and checking the selected image size. No flash command is part of this test.

The [network RedBoot helper](network-redboot.md) can collect the bootloader inventory without a serial adapter. A later kernel boot may produce no visible output over that Telnet connection after `exec`; a missing ping is therefore ambiguous. A 3.3 V UART adapter is the practical way to capture early kernel messages and distinguish a bad load address from USB or root-filesystem failure.

## Pass criteria

| Stage | Evidence to record |
| --- | --- |
| Bootloader | RedBoot prompt and RAM range |
| Transfer | TFTP image name and reported byte range |
| Kernel | Decompression and NSLU2 device tree in serial log |
| Storage | USB key detected and `/dev/sda1` mounted |
| Userspace | Shell prompt and `uname -a` |
| Network | Interface detection and NPE firmware load; [OpenWrt packages the firmware](https://github.com/openwrt/openwrt/blob/main/package/firmware/linux-firmware/ixp4xx.mk) |
