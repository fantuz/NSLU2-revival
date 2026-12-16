# Roadmap

The goal is a repeatable modern Linux boot on an original 32 MiB Linksys
NSLU2, with a usable USB root and a documented route back to the original
system. See the [revival journey](revival-journey.md) for reproduction and the
[evidence ledger](progress.md) for observations. The [outstanding work register](outstanding-work.md)
tracks every open issue, its proposed improvement and the evidence required to close it.

## Milestones as of December 15, 2026

| Milestone | What is established | Evidence still needed |
| --- | --- | --- |
| [M1 · Baseline and recovery](https://github.com/fantuz/NSLU2-revival/issues/10) | Unit A's OEM RedBoot, TFTP checksum and receive-only serial path. | Per-unit PSU and USB inventory, RedBoot version and read-only recovery route for Units B and C. Use the [inventory record](../tests/unit-inventory-template.md). |
| [M2 · RAM DHCP and shell](https://github.com/fantuz/NSLU2-revival/issues/11) | Unit A restored the factory MAC before DHCP and waited for CRNG. The operator confirmed `Denied` for the dummy token. The saved session shows an authenticated shell. | Save the download SHA-256 check and both RedBoot checksums alongside both login outcomes during the USB-free reboot test. |
| [M3 · USB ext4 root](https://github.com/fantuz/NSLU2-revival/issues/12) | [Unit A v7](../tests/unit-a-v7-2026-12-15.md) passed read-only USB inspection and front-button power-off without a live patch. | Verify the rollback image and ext4 health. Then build, review and run the separate writable handoff. Record `procd` as PID 1, USB at `/`, factory MAC and router DHCP, authenticated access, memory, clean shutdown and a clean host filesystem check. Repeat from power-off. |
| [M4 · Reproducible lean kernel](https://github.com/fantuz/NSLU2-revival/issues/13) | Linux 6.12.33 is the board-proven RAM baseline. Two clean CI builds produced identical Linux 6.18.66 kernel bytes after the build identity was pinned. [PR #17](https://github.com/fantuz/NSLU2-revival/pull/17). | Qualify the 6.18 baseline on Unit A before measuring one config change at a time against memory, Ethernet, USB and ext4. |
| [M5 · Optional persistent boot](https://github.com/fantuz/NSLU2-revival/issues/14) | OEM RedBoot/TFTP provides the temporary path. | After repeatable USB boot, decide whether persistence warrants the extra recovery work. Review per-unit backups, MTD policy, the precise image and recovery procedure before any separately authorized flash test. |
| [M6 · Tiny appliance services](https://github.com/fantuz/NSLU2-revival/issues/16) | Recovery, DNS-filtering and ChaosKey/time profiles are documented. | After M2–M4, pick one native big-endian role and measure representative workload, at least 8 MiB idle `MemAvailable`, bounded writes/logs, clean shutdown, repeated cold boots and a 24–72-hour soak. [Service profiles](service-profiles.md). |

## Immediate sequence

1. Keep Unit A off for the [Linux host preflight](usb-host-preflight.md).
   Keep the one Cruzer intact. Check ext4 and the expanded manifest, then
   verify the saved whole-disk image with the key unplugged. Record the
   [single-key results](../tests/single-cruzer-result-template.md).
2. Complete Gate A in a USB-free session using the
   [pinned hardware plan](../tests/combined-usb-power-control-hardware-plan.md).
   Capture both token outcomes and transfer checksums. Qualify reboot with
   empty ports. Test the other connector separately if desired.
3. Review the [guarded handoff design](openwrt-switchroot-handoff.md) and
   secure first-boot access before building a distinct writable-root artifact.

## Follow-up work

- [#46](https://github.com/fantuz/NSLU2-revival/issues/46) adds same-boot
  testing of both ports with serial-based rediscovery, clean unmount and a
  fresh read-only guard for the re-enumerated device. The current plan can
  qualify each connector separately without live removal.
- [#63](https://github.com/fantuz/NSLU2-revival/issues/63) covers
  [copies between two mounted filesystems](../tests/dual-usb-copy-plan.md).
  Rehearse on disposable images in CI. After the backup and a separate RAM
  profile review, qualify both port assignments with the Cruzer read-only.
- [#47](https://github.com/fantuz/NSLU2-revival/issues/47) adds simulated
  shutdown dispatch/cleanup checks while retaining physical power-off and
  reboot criteria.
- [#49](https://github.com/fantuz/NSLU2-revival/issues/49) tracks
  manifest-driven host preparation and redacted report collection for repeated
  tests.
- [#48](https://github.com/fantuz/NSLU2-revival/issues/48) tracks automatic
  generation and repinning of artifact metadata. The historical RAM-only v6
  pin and current v7 pin were prepared manually. The generator remains open.
- Per-unit recovery inventory and offline kernel work can proceed alongside
  Unit A's acceptance. Debian and service work follow the relevant stable
  hardware baseline.

## Three-unit replication sequence

Unit A is the qualification lead. Units B and C should follow the same staged
path only after the preceding stage is understood. Never attach original USB
media during experimental boots.

1. Complete a dated intake for each unit, including measured power, physical
   labels, factory MAC, serial wiring and any original media. Preserve original
   media before using that unit.
2. With both USB ports empty, capture each unit's RedBoot banner and recovery
   path, then run Gate A from the pinned RAM-only pair. Keep one log per unit
   and boot ID.
3. Reuse the one approved expendable key serially. Run the guarded read-only
   campaign on one recorded connector at a time. A pass on Unit A does not
   substitute for B or C evidence.
4. Qualify the other connector in a separate RAM boot when the intended role
   uses it. Leave same-boot removal and reinsertion to issue #46.
5. Promote a unit to the writable handoff only after Unit A's read-only and
   power gates pass and the handoff artifact receives a separate review.

| Unit | Intake and RedBoot | RAM Gate A | Nearest-DC port | Farther-DC port | USB-free reboot | OpenWrt USB root |
| --- | --- | --- | --- | --- | --- | --- |
| A | Partial | [v7 RAM and login tests passed, transfer record pending](../tests/unit-a-v7-2026-12-15.md) | [v7 read-only passed](../tests/unit-a-v7-2026-12-15.md) | Optional | Pending | Not attempted |
| B | Pending | Pending | Pending | Optional | Pending | Not attempted |
| C | Pending | Pending | Pending | Optional | Pending | Not attempted |

The operator confirmed the connector for v7. Record the physical port and
observed path independently on each unit.

Link each completed cell to a dated record based on the
[unit inventory](../tests/unit-inventory-template.md) and
[combined result template](../tests/combined-hardware-result-template.md).

## Post-bench diagnostic hardening

Preserve the v6 and v7 evidence. Apply these improvements to a later diagnostic revision.

- Record whether the active address came from DHCP or the static fallback and
  make the qualification profile fail RAM attestation unless DHCP succeeded.
- Assert the exact RAM-only `/proc/cmdline`, a RAM-backed initial root and no
  mounted USB filesystem in the automatic RAM suite.
- Attest that no downstream USB storage device was present during the initial
  boot baseline. Keep that assertion scoped to boot so the later intentional
  insertion can still reuse the same RAM result.
- Emit an explicit cleanup-failed marker if an abort-path unmount fails, while
  retaining the block-layer read-only state and the manual mount-state check.
- Run the RedBoot-helper tests for pull requests as well as pushes. Mark the
  older serial-v2 workflows archival or make their input artifacts
  self-contained before their pinned downloads expire.

## Integration and evidence rules

- Treat each PR as an incremental change. Record its base and dependent PRs. Merge the oldest dependency first, retarget the child to `main`, and inspect the resulting diff before the next merge.
- A conflict resolution must retain each PR's unique behavior or explicitly document why it was superseded. Rebuild and regenerate checksums whenever image bytes change. Historical checksums remain labeled with their original artifact.
- After merging, verify each intended head commit is in `main` history and that unique files and behavior are present. Update this roadmap, [progress ledger](progress.md), and the relevant test record.
- Distinguish **offline/CI pass**, **hardware observation**, and **working boot path**. A shell prompt, USB detection, or DHCP client configuration alone does not prove a mounted USB root or a usable network shell.
- M1–M4 use RAM and expendable USB media, without flashing. M5 requires a separately reviewed image, a recovery plan, and explicit authorization. Do not modify RedBoot or SysConf during these milestones.

## Kernel-size direction

A historical [6.12 network-probe CI build](https://github.com/fantuz/NSLU2-revival/actions/runs/48225503966) measured a 3,141,223-byte patched zImage, an 11,038,520-byte decompressed Image, and a 261,068-byte initramfs. Kernel rebuilding offers more room than removing small BusyBox applets. Candidates for a dedicated USB ext4 build include size optimization and dropping filesystem and board drivers that the NSLU2 does not use. Keep PCI, EHCI/OHCI, USB storage, SCSI disk, ext4, Ethernet/NPE/QMGR/firmware loading, serial, and swap until the final boot path is measured. The published June 2025 binary's exact `.config` is not available here, so candidate removals need a reproducible build and board comparison.
