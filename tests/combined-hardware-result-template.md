# Combined RAM, USB and power result — YYYY-MM-DD

**Status:** NOT RUN / PASS / FAIL / INCONCLUSIVE

Use one copy for each RAM boot in the
[combined hardware plan](combined-usb-power-control-hardware-plan.md). Keep raw
serial and terminal captures outside this file until the diagnostic token and
private inventory details have been removed. Never publish the accepted token.

## Run identity

- Unit label and private-inventory reference:
- Redacted factory MAC or evidence-file reference:
- Physical USB port: nearest the DC jack / farther from the DC jack / empty
- Host date, timezone and operator:
- Serial capture file, 115200 8N1, flow control None:
- Ethernet/TFTP path and host address:
- Router DHCP server and test segment:
- Artifact CI run, artifact ID and expiry:
- Artifact ZIP byte length and SHA-256:
- Build source commit:

| Payload | Filename | Load address | Bytes | SHA-256 | Host POSIX checksum | RedBoot checksum |
| --- | --- | --- | --- | --- | --- | --- |
| Initramfs | | | | | | |
| Kernel | | | | | | |

- Packed DTB boot arguments:
- Exact RedBoot `load`, `cksum` and `exec` transcript location:
- Both USB ports empty through RAM attestation: yes / no

## Gate A — RAM, identity and network

- RedBoot version and reported RAM/flash:
- Kernel `Linux version`, command line and boot-time `Memory:` line:
- `/proc/sys/kernel/random/boot_id`:
- Factory MAC applied before DHCP: PASS / FAIL
- DHCP lease, subnet, router and server:
- `NSLU2_NET_CRNG_READY` before token/listener: PASS / FAIL
- Wrong dummy token rejected without a shell: PASS / FAIL
- Real token accepted, with value redacted: PASS / FAIL
- RAM suite version and result:
- Attestation schema, status, boot ID and RAM-log SHA-256:
- `/proc/mounts` proves RAM-backed `/` with no disk mounted: PASS / FAIL
- MTD policy result or warning:
- Gate A result and first failed marker, if any:

### Memory evidence

| Snapshot | Host time | Target uptime | MemAvailable kB | Slab / SUnreclaim kB | Dirty / Writeback kB | pgmajfault | oom_kill | allocstall | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| After login, before USB | | | | | | | | | |
| After guarded unmount | | | | | | | | | |
| Five minutes idle | | | | | | | | | |

Record the helper's before-read, after-read and after-unmount memory markers in
the raw disk log as well.

## Gate B — guarded USB inspection

- Expendable key model and expected serial:
- Expected label and UUID:
- Host pre-run whole-device hash, if taken:
- Enumerated disk/partition and major:minor values:
- Resolved USB sysfs path, devpath and negotiated speed:
- Partition start, size and whole-disk geometry:
- Pre-run disk and partition `stat` lines:
- Pre-run sysfs flags (`/sys/class/block/sda/ro`, `/sys/class/block/sda1/ro`):
- No target mount before campaign: PASS / FAIL
- Campaign command: `/sbin/nslu2-test campaign --confirm-readonly`

| Evidence | Observed value or log reference | Result |
| --- | --- | --- |
| Same-boot RAM attestation reuse | | |
| Exact USB serial, label, UUID and partition map | | |
| Disk and partition block-read-only | | |
| 8 MiB read with `128+0` records in/out | | |
| `ro,noload` request and `ro,norecovery` mount | | |
| 24 pinned rootfs hashes and OpenWrt readiness | | |
| No reset, disconnect, I/O/ext4/OOM/allocation error | | |
| Unchanged disk and partition write counters | | |
| Clean unmount and empty final mount state | | |
| Schema-4 handoff marker and campaign PASS | | |

- Post-run disk and partition `stat` lines:
- Post-run sysfs flags (require `1` for both the disk and partition):
- Timed read result:
- Final `dmesg` capture:
- Gate B result and first failed marker, if any:

## Reports saved before terminal power action

| RAM-backed report | SHA-256 | Saved capture location |
| --- | --- | --- |
| `/tmp/nslu2-ram-tests.log` | | |
| `/tmp/nslu2-ram-attestation` | | |
| `/tmp/nslu2-disk-tests.log` | | |
| `/tmp/nslu2-campaign-summary` | | |

- Boot ID and report hashes agree across attestation and summary: PASS / FAIL
- Diagnostic token removed from every publishable file: PASS / FAIL

## Gate C — front Power button

- Key unmounted before press: PASS / FAIL
- Button press/release host time:
- `NSLU2_BUTTON_POWER_REQUEST`:
- `NSLU2_SHUTDOWN_BEGIN: poweroff`:
- `NSLU2_SHUTDOWN_SYNCED: poweroff`:
- Final serial line and LED sequence:
- Physical power removed within the expected timeout: PASS / FAIL
- Host post-run whole-device hash matches pre-run, if taken: PASS / FAIL / NOT TAKEN
- Gate C result:

## Separate USB-free reboot

- New boot ID:
- Both ports empty: yes / no
- Payload checksums reverified: yes / no
- `NSLU2_SHUTDOWN_BEGIN: reboot` and `NSLU2_SHUTDOWN_SYNCED: reboot`:
- Fresh OEM RedBoot banner observed:
- Result:

## Final assessment

| Gate | Result | Evidence link |
| --- | --- | --- |
| Artifact and RedBoot checks | | |
| Gate A RAM/network | | |
| Gate B guarded USB | | |
| Gate C physical power-off | | |
| USB-free reboot | | |

- This boot qualifies physical port:
- It does not claim USB as `/` or `procd` as PID 1: acknowledged / not applicable
- Evidence-backed diagnosis:
- Next authorized action:
