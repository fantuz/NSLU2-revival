# Unit A · RAM, USB inspection and power-off · 15 December 2026

The front Power button shut the NSLU2 down cleanly. The read-only USB
inspection passed on a second attempt with temporary scripts. The original
diagnostic image failed that check and remains retired for qualification.

## What ran

The operator used the RAM-only diagnostics v6 pair from
[build 48924348827](https://github.com/fantuz/NSLU2-revival/actions/runs/48924348827)
and confirmed both RedBoot checksums before execution. Both USB ports were
empty until Gate B. No flash changes or writable USB boot were attempted.

| Gate | Outcome | What the test established |
| --- | --- | --- |
| A · RAM and network | RAM PASS, full gate INCONCLUSIVE | Linux 6.12.33 ran from RAM. Router DHCP and a remote shell worked. The RAM suite passed 33 checks with 7 warnings and zero failures. Evidence for both token denial and acceptance is still incomplete. |
| B · unmodified v6 | **FAIL** | Media identity passed. The read-only setters succeeded, but BusyBox reported both devices writable. The guard stopped before the bounded read or mount. |
| B · temporary sysfs retry | **PASS with modified scripts** | In the same boot the guard and dispatcher read the kernel flags. Both devices were protected. The 8 MiB read, ext4 inspection, 24 file hashes, clean unmount and zero-write checks passed. |
| C · front button | **PASS** | The diagnostic received the button request, synchronized and reached kernel power-down. The operator confirmed all LEDs off and physical power-down. |

The retry reused the RAM attestation and kept both `blockdev --setro`
operations. Both sysfs flags remained 1 after unmount. Completed writes and
sectors written remained zero for both devices. The kernel skipped orphan
cleanup. No USB mount remained and the final kernel error screen passed.
These observations cover read-only inspection. No whole-disk before/after
digest comparison was recorded.

Available memory recovered to within 204 KiB of the pre-USB reading after
about ten minutes idle, without swap. Sampled major faults, OOM kills and
allocation stalls stayed at zero. Service headroom and flash write-policy
warnings remain relevant. Persistent-image promotion stays blocked.

The six report digests and same-boot references were checked privately.
This summary omits raw transcripts, identifiers, tokens and report hashes.

## What changes in v7

The observed readback discrepancy is enough to retire the v6 check. Its
internal cause remains unconfirmed. Diagnostics v7 checks the disk and
partition separately in sysfs before the sample, after mount, after
unmount and again in the dispatcher. Failed reads and values other than
`1` stop the test.

Repeat the [combined hardware plan](combined-usb-power-control-hardware-plan.md)
with the unmodified v7 pair and retain both login outcomes. Record the
physical connector in that run. The other connector, a USB-free reboot
and the separate OpenWrt USB-root path still need hardware validation.
