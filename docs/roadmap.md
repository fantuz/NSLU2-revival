# Roadmap

The goal is a repeatable modern Linux boot on an original 32 MiB Linksys
NSLU2, with a usable USB root and a documented route back to the original
system. See the [revival journey](revival-journey.md) for reproduction and the
[evidence ledger](progress.md) for observations.

## Milestones as of December 11, 2026

| Milestone | What is established | Evidence still needed |
| --- | --- | --- |
| [M1 · Baseline and recovery](https://github.com/fantuz/NSLU2-revival/issues/10) | Unit A's OEM RedBoot, TFTP checksum and receive-only serial path. | Per-unit PSU and USB inventory, RedBoot version and read-only recovery route for Units B and C. Use the [inventory record](../tests/unit-inventory-template.md). |
| [M2 · RAM DHCP and shell](https://github.com/fantuz/NSLU2-revival/issues/11) | Unit A restored the factory MAC before DHCP, waited for CRNG, then opened an authenticated PTY shell. | Record both a denied and accepted token session, downloaded SHA-256 and both RedBoot checksums together in the next current-artifact trial. |
| [M3 · USB ext4 root](https://github.com/fantuz/NSLU2-revival/issues/12) | One spare key enumerates and diagnostics v6 passed build/validation CI. The earlier mount did not qualify as no-write. | Run the v6 read-only gate and real front-button power-off. Then build, review and run the separate writable handoff. Record `procd` as PID 1, USB at `/`, factory MAC and router DHCP, authenticated access, memory, clean shutdown and a clean host filesystem check. Repeat from power-off. |
| [M4 · Reproducible lean kernel](https://github.com/fantuz/NSLU2-revival/issues/13) | Linux 6.12.33 is the board-proven RAM baseline. Two clean CI builds produced identical Linux 6.18.66 kernel bytes after the build identity was pinned. [PR #17](https://github.com/fantuz/NSLU2-revival/pull/17). | Qualify the 6.18 baseline on Unit A before measuring one config change at a time against memory, Ethernet, USB and ext4. |
| [M5 · Optional persistent boot](https://github.com/fantuz/NSLU2-revival/issues/14) | OEM RedBoot/TFTP provides the temporary path. | After repeatable USB boot, decide whether persistence warrants the extra recovery work. Review per-unit backups, MTD policy, the precise image and recovery procedure before any separately authorized flash test. |
| [M6 · Tiny appliance services](https://github.com/fantuz/NSLU2-revival/issues/16) | Recovery, DNS-filtering and ChaosKey/time profiles are documented. | After M2–M4, pick one native big-endian role and measure representative workload, at least 8 MiB idle `MemAvailable`, bounded writes/logs, clean shutdown, repeated cold boots and a 24–72-hour soak. [Service profiles](service-profiles.md). |

## Immediate sequence

1. [#48](https://github.com/fantuz/NSLU2-revival/issues/48) — generate the
   v6 artifact-verified pin from
   [post-merge run 48619553452](https://github.com/fantuz/NSLU2-revival/actions/runs/48619553452).
   Validate names, versions, hashes, checksums, sizes and load ranges as a set.
   Keep the historical v4 values associated with their own build.
2. Run the v6 campaign on Unit A with one expendable key. Collect M2 login
   evidence and the read-only part of M3 in the same boot, then test the front
   Power button after collecting logs. Verify a real reboot in its own run.
   [Campaign gate](revival-journey.md#continue-to-the-diagnostics-v6-hardware-gate).
3. Use the [guarded handoff design](openwrt-switchroot-handoff.md) for the
   distinct writable-root test. The read-only v6 campaign establishes the
   media preflight before the writable artifact is promoted.

## Follow-up work

- [#46](https://github.com/fantuz/NSLU2-revival/issues/46) adds same-boot
  testing of both ports with serial-based rediscovery, clean unmount and a
  fresh read-only guard for the re-enumerated device. First prove one port.
- [#47](https://github.com/fantuz/NSLU2-revival/issues/47) adds simulated
  shutdown dispatch/cleanup checks while retaining physical power-off and
  reboot criteria.
- [#49](https://github.com/fantuz/NSLU2-revival/issues/49) tracks
  manifest-driven host preparation and redacted report collection for repeated
  tests.
- Per-unit recovery inventory and offline kernel work can proceed alongside
  Unit A's acceptance. Debian and service work follow the relevant stable
  hardware baseline.

## Integration and evidence rules

- Treat each PR as an incremental change. Record its base and dependent PRs. Merge the oldest dependency first, retarget the child to `main`, and inspect the resulting diff before the next merge.
- A conflict resolution must retain each PR's unique behavior or explicitly document why it was superseded. Rebuild and regenerate checksums whenever image bytes change. Historical checksums remain labeled with their original artifact.
- After merging, verify each intended head commit is in `main` history and that unique files and behavior are present. Update this roadmap, [progress ledger](progress.md), and the relevant test record.
- Distinguish **offline/CI pass**, **hardware observation**, and **working boot path**. A shell prompt, USB detection, or DHCP client configuration alone does not prove a mounted USB root or a usable network shell.
- M1–M4 use RAM and expendable USB media, without flashing. M5 requires a separately reviewed image, a recovery plan, and explicit authorization. Do not modify RedBoot or SysConf during these milestones.

## Kernel-size direction

A historical [6.12 network-probe CI build](https://github.com/fantuz/NSLU2-revival/actions/runs/48225503966) measured a 3,141,223-byte patched zImage, an 11,038,520-byte decompressed Image, and a 261,068-byte initramfs. Kernel rebuilding offers more room than removing small BusyBox applets. Candidates for a dedicated USB ext4 build include size optimization and dropping filesystem and board drivers that the NSLU2 does not use. Keep PCI, EHCI/OHCI, USB storage, SCSI disk, ext4, Ethernet/NPE/QMGR/firmware loading, serial, and swap until the final boot path is measured. The published June 2025 binary's exact `.config` is not available here, so candidate removals need a reproducible build and board comparison.
