<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Unit A · single-Cruzer host result

Copy this sheet outside the repository for each [Linux host run](../docs/usb-host-preflight.md).
Use PASS, FAIL or UNTESTED. Keep console logs, paths, image hashes, serials,
MAC addresses, credentials and filesystem identifiers in the private directory.
The date and outcomes alone are enough for the public progress record.

| Check | Result |
| --- | --- |
| Date, checkout revision and host OS | |
| NSLU2 off, original Debian media detached, desktop automount disabled | |
| Pinned v7 ZIP and OpenWrt archive, 132 files and 30 links | |
| Single unmounted Cruzer matched by identity and geometry | |
| Disk and partition protected in sysfs, no write counter increments | |
| Complete 8,002,732,032-byte image matches second direct read | |
| Clean superblock and e2fsck -fn exit 0 | |
| File hashes, permissions, links and first-boot directories matched | |
| HOST PREFLIGHT PASS and safe removal | |
| OFFLINE COPY PASS with key disconnected | |
| Last completed step and redacted reason if stopped | |

A failure means preserve the key and the evidence. Keep the original v7
recovery files. No formatting, repair, restore, writable boot or flash change
is part of this test. A pass leaves the USB-free reboot and the separate
[handoff review](../docs/openwrt-switchroot-handoff.md) outstanding.
