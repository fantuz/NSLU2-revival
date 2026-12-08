# OpenWrt kernel TFTP-to-RAM test — 2026-12-08

**Status:** host image prepared and checked. TFTP server, NSLU2 RAM load, RedBoot checksum, and kernel execution have not yet been reported.

The owner prepared `out/mini-os/openwrt-2025/openwrt-raw-kernel.bin` on a Debian or Ubuntu Linux host using `scripts/prepare-mini-os.sh openwrt` and reported:

| Check | Result |
| --- | --- |
| File size | 3,141,155 bytes, matching the [offline extraction](offline-build-2026-12-08.md) |
| SHA-256 | `a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9`, matching the offline extraction |
| Host POSIX `cksum`, first field | `970996322` |

The complete host `cksum` output was not pasted, but the matching size and SHA-256 identify the intended file. The [RAM-only playbook](../docs/tftp-boot.md) next serves that file by TFTP and compares RedBoot's decimal POSIX checksum and byte count. No USB key is needed at this stage. No flash write or kernel execution has been requested.
