# LED-observable mini USB root test — 2026-12-08

**Status:** No visible PID 1 LED marker after the first RAM boot attempt. Kernel entry, USB root mounting, and init execution remain unconfirmed. No NSLU2 flash write was reported.

## Inputs

- Kernel: the same 2025 OpenWrt NSLU2 raw zImage with appended device tree used in the [earlier TFTP/RAM test](tftp-ram-transfer-2026-12-08.md), expected length 3,141,155 bytes and POSIX checksum `970996322`.
- USB userspace: the [LED-observable mini rootfs build](https://github.com/fantuz/NSLU2-revival/actions/runs/48051720602), whose inner `mini-rootfs.tar.gz` is 101,102 bytes with SHA-256 `b48b72b1a12d0569878e31d97bce43646b1a6d03e597206dc93e2f5080d62e17`.
- Expendable test key: Linux host listed a 3.8 GB `USB Flash Memory` device at `/dev/sdb`, serial `0BF1317150C368E3`. Before preparation it showed ext4 on the whole disk. The owner said another expendable key was available and followed the [preparation and RAM-boot procedure](../docs/mini-rootfs.md), but did not paste the final partition table, archive verification, tar extraction checks, or post-preparation mount state. Those remain unverified in this record.
- The original Debian key and the separately prepared full OpenWrt Cruzer key were to remain aside.

## RedBoot and visible result

The first reported POSIX checksum for this attempt was `780068488`. The owner recognized that the kernel file had not been loaded correctly, corrected the load, and reported that the checksum then matched `970996322 3141155` before issuing `exec`. The complete corrected RedBoot transcript was not pasted.

After approximately two to three minutes, the owner reported **orange Ready/Status blinking** and **both disk LEDs off**. The mini rootfs would instead stop the heartbeat and hold the red status and both green disk LEDs on if its `/sbin/init` reached the LED writes. That visible marker did not appear. The blink cadence and color interpretation have not been independently verified.

The owner also observed the **USB key's own activity LED briefly flicker during boot and then stop**. That indicator alone does not establish successful kernel USB enumeration or a mounted root filesystem.

This mini rootfs intentionally has no DHCP client or SSH server, so their absence is expected and is not a failure signal for this test.

## Interpretation and next checks

The missing LED marker does **not** by itself prove USB root was never mounted. The kernel could be waiting for `/dev/sda1`, root mounting or init execution could fail, the rootfs could have been prepared differently than intended, or sysfs/LED writes could fail after PID 1 starts. After moving the key back to the Linux host, the owner reported that **no new ext4 mount was recorded** after this run, but did not paste the labeled `dumpe2fs` fields or their values. Treat that as reported evidence, not proof that the NSLU2 never detected or mounted the key. Confirm the partition and `/sbin/init` contents, and retain the exact ext4 mount-history output before any journal replay or repair. A 3.3 V serial console would give the kernel's direct error messages. Do not infer a successful boot or write to NSLU2 flash from this attempt.
