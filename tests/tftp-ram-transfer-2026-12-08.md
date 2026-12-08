# OpenWrt kernel TFTP-to-RAM test — 2026-12-08

**Status:** host-to-host TFTP and NSLU2 TFTP-to-RAM transfer verified. The kernel has not been executed.

The owner prepared `out/mini-os/openwrt-2025/openwrt-raw-kernel.bin` on a Debian or Ubuntu Linux host using `scripts/prepare-mini-os.sh openwrt` and reported:

| Check | Result |
| --- | --- |
| File size | 3,141,155 bytes, matching the [offline extraction](offline-build-2026-12-08.md) |
| SHA-256 | `a4dde8bab2dec277bdc8717b0576f7a9a033d079dd7f7443117a18a805e5e0d9`, matching the offline extraction |
| Host POSIX `cksum`, first field | `970996322` |

The complete host `cksum` output was not pasted, but the matching size and SHA-256 identify the intended file. The [RAM-only playbook](../docs/tftp-boot.md) served that file by TFTP. No USB key was needed at this stage. No flash write or kernel execution has been requested.

An initial host-to-host TFTP check returned `tftp: invalid command: (null)`. This came from an incorrect playbook command that quoted the entire `-c "get ..."` string. The `tftp-hpa` client expects `-c get remotefile localfile` as separate arguments; the [playbook has been corrected](../docs/tftp-boot.md). This error occurred in the host client before it attempted the NSLU2 RAM load. The owner retried with the corrected command and reported that the TFTP transfer worked and the downloaded file's SHA-256 matched the expected value.

At the OEM RedBoot 1.92 prompt, the owner first entered bare `load`, which had no filename and timed out with `Can't load '<null>': operation timed out`. The explicit load then succeeded:

```text
RedBoot> load -r -b 0x01000000 -h 192.168.0.2 openwrt-raw-kernel.bin
Using default protocol (TFTP)
Raw file loaded 0x01000000-0x012fee22, assumed entry at 0x01000000
RedBoot> cksum -b 0x01000000 -l 0x002fee23
POSIX cksum = 970996322 3141155 (0x39e03a62 0x002fee23)
RedBoot>
```

The RedBoot decimal checksum and byte count match the host file exactly. The confirmed loaded address range is within the unit's [reported available RAM](redboot-first-session-2026-12-08.md). This proves transfer integrity, not Linux kernel entry, USB root mounting, or networking. The next stage is to prepare the expendable USB key with the matching published OpenWrt root filesystem and make the home DHCP service reachable for a later RAM boot test.
