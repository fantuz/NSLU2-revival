# Combined RAM, USB and power-control hardware validation

Use this plan to qualify **unmodified diagnostics v7** on Unit A. The
[December 15 hardware record](unit-a-ram-usb-power-2026-12-15.md) preserves
the original v6 readback failure, the successful temporary sysfs retry
and the confirmed front-button power-off. Repeat all gates on v7 without
patching the live RAM filesystem. Never mix a v6 kernel and a v7 CPIO.
The appended device tree encodes the end of its matching initramfs.

The run starts with both USB ports empty, then inspects
one expendable OpenWrt key and tests the front Power button. Record each gate
as PASS, FAIL or INCONCLUSIVE. The v4 result lacked the post-unmount
block-device flags and power evidence. Details remain in the
[historical v4 plan](https://github.com/fantuz/NSLU2-revival/blob/8810b3b3270698802f6869cd01a0562d99922a24/tests/combined-usb-power-control-hardware-plan.md)
and the [retired hardware record](usb-inspection-hardware-2026-12-10.md).

## Pinned artifact

<!-- BEGIN RAM-ONLY ARTIFACT PIN -->
| Field | Required value |
| --- | --- |
| Green CI run and artifact | [Run 49415778599](https://github.com/fantuz/NSLU2-revival/actions/runs/49415778599), [artifact 16818699037](https://github.com/fantuz/NSLU2-revival/actions/runs/49415778599/artifacts/16818699037) |
| Artifact ZIP length and SHA-256 | 5146665 bytes, `e6e505c3989338ed2e3baef20ffe1d01871710d886159cf219bdc4ad169859bb` |
| Artifact expires | 2027-03-14 23:06:06 UTC |
| Build source commit | `ed2ae553ca8483974503e1c6301ade3a82a29c2d` |
| CPIO SHA-256 and POSIX checksum | `25a483527e9ce5a34522a339ed6490f6cd9da99fb9fd53d61d1cbf11cc7c6e3f`, `1247531511 755596` |
| CPIO length, inclusive load range and unused build allowance | `0x000b878c` bytes, `0x01d00000–0x01db878b`, 30836 bytes |
| Kernel SHA-256 and POSIX checksum | `0f77f169b4c7e331e4071b7c5f79b95bef1680a074d4459965fb32c172dfe467`, `1754742716 3141227` |
| Kernel length and inclusive load range | `0x002fee6b` bytes, `0x01000000–0x012fee6a` |
| Diagnostic kernel command line | `console=ttyS0,115200n8 root=/dev/ram ro rdinit=/init` |
<!-- END RAM-ONLY ARTIFACT PIN -->

Confirm the ZIP length and SHA-256 against this pin before extracting it. In
the extracted `usb-inspection-probe` directory, check `manifest.json` for
diagnostics version 7, the expected media identity, and the pinned payload
lengths and load addresses. Check `sha256.txt` and compare both host `cksum`
outputs with `posix-cksum.txt` and the pin:

```sh
sha256sum -c sha256.txt
cksum nslu2-usb-inspection-initramfs.cpio nslu2-usb-inspection-kernel.bin
```

Stop on a mismatch. If the artifact expires, verify and pin a new green build
before using it. Stage only this matched pair in the TFTP root. The
[TFTP setup](../docs/tftp-boot.md) describes the host network setup. Use the
payloads and checksums in this plan for the diagnostic boot.

## Gate A — boot and prove the RAM session

1. On a Linux host with automount disabled, inspect one expendable 8 GB
   SanDisk Cruzer. Use `lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,SERIAL,MOUNTPOINTS`
   and `blkid` to record one disk and one unmounted ext4 partition. Require
   the exact `expected_usb.serial`, `expected_usb.label` and
   `expected_usb.uuid` in the verified `manifest.json`, and a partition
   larger than 8 MiB. Use only the approved spare. Never copy the observed
   identity into the expected fields to make a different key pass.
   A different UUID calls for investigation. Keep the original Debian key
   detached throughout. For independent media evidence, take the same
   whole-device SHA-256 on the host before and after the run, with automount
   disabled and the disk and partition verified block-read-only on the host.
2. With both USB ports empty, capture receive-only serial at 115200 8N1
   with flow control **None**. Power on and [catch OEM RedBoot](../docs/network-redboot.md).
   Record `version`, the MAC, and the load transcript. A missed catch can
   start the installed firmware. Keep the ports empty while retrying. Use
   TFTP from `192.168.0.2` on the isolated or trusted test segment. Run only
   the RAM transfer, checksum and execution commands below. Flash and
   configuration commands, including `fis`, `fconfig` and `upgrade`, are
   out of scope.
3. Enter the following in RedBoot. The CPIO goes first. Confirm **both**
   POSIX checksum and decimal byte count for each file before `exec`.

   ```text
   load -r -b 0x01d00000 -h 192.168.0.2 nslu2-usb-inspection-initramfs.cpio
   cksum -b 0x01d00000 -l 0x000b878c
   load -r -b 0x01000000 -h 192.168.0.2 nslu2-usb-inspection-kernel.bin
   cksum -b 0x01000000 -l 0x002fee6b
   ```

   Require `1247531511 755596` and
   `1754742716 3141227`, then run `exec 0x01000000`.
4. Capture the serial kernel command line, boot-time `Memory:` line,
   button backend and `NSLU2_BUTTON_ARMED`. Require the factory MAC to
   match RedBoot and observe `NSLU2_NET_DHCP_BOUND` followed by
   `NSLU2_NET_DHCP_OK` on the router lease. A successful static fallback
   can still pass the RAM suite, so it does not satisfy the DHCP gate.
   Wait for `NSLU2_NET_CRNG_READY`, `NSLU2_NET_LISTENING` and
   `NSLU2_TEST_ATTESTATION_READY: schema=1 status=pass`. The TCP listener
   may appear before the attestation. Allow several minutes for the
   CRNG on the first boot.
5. From a trusted host, connect to port `2323`. Try an incorrect dummy
   token first and record denial with no shell. Reconnect with the actual
   token and record `NSLU2_NET_LOGIN_ACCEPTED`. Keep one authenticated
   session. Redact the real token from serial output, heartbeats and the
   terminal transcript before sharing.
6. In that shell, run `cat /proc/cmdline /proc/mounts` and
   `cat /proc/sys/kernel/random/boot_id`. Require the pinned kernel command
   line, RAM-backed `/`, no disk mounted, and the same boot ID as a PASS
   from automatic RAM suite v2. Save `/tmp/nslu2-ram-tests.log` and
   `/tmp/nslu2-ram-attestation`. A passive MTD flag warning may block
   persistent-image promotion while leaving this RAM/USB test usable.
   Begin Gate B only after these checks pass.

### Memory snapshots

Run the following in the existing session after login and before USB insertion,
immediately after the campaign unmounts, and again after five idle minutes.
Keep the host timestamps and target uptime, the USB helper's before-read,
after-read and after-unmount memory markers, and the final kernel log.

```sh
cat /proc/uptime
grep -E '^(MemTotal|MemFree|MemAvailable|Buffers|Cached|Slab|SReclaimable|SUnreclaim|Dirty|Writeback|SwapTotal|SwapFree):' /proc/meminfo
grep -E '^(pgmajfault|oom_kill|allocstall[^ ]*) ' /proc/vmstat
```

A disk read can grow reclaimable cache. Look for sustained loss of available
memory together with rising unreclaimable slab, new OOM events, or allocation
failures. Record values rather than applying the later 8 MiB service reserve
as a diagnostic pass threshold. Use one shell and one campaign for this
baseline and leave swap, services and stress workloads for later runs.

## Gate B — inspect the single spare and prove zero writes

After Gate A, insert only the checked key into one recorded USB port. Keep it
in that port until physical power-off. Record enumeration as `sda` and `sda1`.
Before invoking the guard, confirm the detected serial belongs to the USB
device that backs `sda`. At the prompt, enter the expected serial from the
verified build manifest. Keep device identifiers and transcripts private.

```sh
(
    echo 'Enter expected_usb.serial from the verified manifest'
    IFS= read -r expected_serial || exit 1
    [ -n "$expected_serial" ] || exit 1
    for serial_file in /sys/bus/usb/devices/*/serial; do
        [ -f "$serial_file" ] || continue
        [ "$(cat "$serial_file")" = "$expected_serial" ] || continue
        readlink -f "${serial_file%/serial}"
    done
    readlink -f /sys/class/block/sda/device
    cat /sys/class/block/sda/ro /sys/class/block/sda1/ro
    cat /sys/class/block/sda/stat /sys/class/block/sda1/stat
    cat /proc/mounts
)
```

Require one matching USB directory and an `sda` device path underneath that
directory with a slash at the boundary. Require no mount on this disk and zero
completed writes and written sectors (fields 5 and 7 in each `stat` line).
Stop if the disk or partition identity is ambiguous.

Run the guarded campaign once:

```sh
/sbin/nslu2-test campaign --confirm-readonly
```

The disk helper writes its transcript to RAM and replays it when the command
finishes. Silence at the shell during hashing is expected. Watch the serial
log while it runs. Require the following evidence:

| Gate | Evidence |
| --- | --- |
| Same-boot RAM result | `NSLU2_TEST_REUSE: suite=ram` with the attestation boot ID and RAM log hash |
| Enumeration and media match | `NSLU2_USB_TOPOLOGY`, `NSLU2_USB_SERIAL_BOUND`, `NSLU2_USB_PARTITION_MAP_OK`, `NSLU2_USB_GEOMETRY_OK` and `NSLU2_USB_ID_OK` match the observed USB ancestry and spare |
| Protection before read | `NSLU2_USB_BLOCK_RO_OK`, then `128+0 records in` and `128+0 records out` from the actual `dd` report (8,388,608 bytes) and `NSLU2_USB_READ_SAMPLE_OK` |
| Protected ext4 inspection | `NSLU2_USB_MOUNT_RO_OK` and `NSLU2_USB_MOUNT_POLICY_OK` with `ro` and `norecovery`, followed by the OpenWrt ABI, init, network, pristine configuration, all 24 hash checks and free-space checks |
| Cleanup and campaign | `NSLU2_USB_ZERO_WRITES_OK`, `NSLU2_USB_FINAL_KERNEL_ERRORS_OK`, `NSLU2_USB_UNMOUNT_OK`, `NSLU2_USB_HANDOFF_READY: schema=4 mode=readonly-preflight`, disk PASS and `NSLU2_CAMPAIGN_SUMMARY: schema=1 status=PASS` |

After completion, take the second memory snapshot and capture:

```sh
cat /sys/class/block/sda/ro
cat /sys/class/block/sda1/ro
cat /sys/class/block/sda/stat /sys/class/block/sda1/stat
cat /proc/mounts
dmesg
```

The helper still sets both block devices read-only with `blockdev --setro`.
It reads both sysfs flags before the sample, after mount and after unmount.
The dispatcher checks both again. A failed read or any value other than
`1` fails the check. Do not substitute the v6 BusyBox readback or use a
manual mount to work around a failure.

Require both read-only results to be `1`, identical write counters to the
pre-campaign reading and an empty USB mount state. Review serial and the final
`dmesg` through the end of file hashing and unmount. Fail the gate on any USB
reset or disconnect, I/O error, ext4 error, `orphan cleanup on readonly fs`, OOM
event or page allocation failure. `write access unavailable, skipping orphan
cleanup` is acceptable. A partial read or a missing record count cannot certify
the bounded read. If the guard aborts, confirm the mount state before any
power action and collect the failure log. Keep manual mounts, filesystem
repairs and swapping out of this run.

After the five-minute snapshot, save these four files to the host through
the terminal capture before pressing the button:

```sh
for report in /tmp/nslu2-ram-tests.log /tmp/nslu2-ram-attestation \
    /tmp/nslu2-disk-tests.log /tmp/nslu2-campaign-summary; do
    sha256sum "$report"
    cat "$report"
done
```

Check the boot ID and the RAM and disk log hashes against the attestation
and campaign summary.

## Gate C — physical front-button power-off

With logs captured and the key unmounted, briefly press and release the
**front Power button** once. Keep serial capture running. Require
`NSLU2_BUTTON_POWER_REQUEST`, `NSLU2_SHUTDOWN_BEGIN: poweroff`,
`NSLU2_SHUTDOWN_SYNCED: poweroff`, and observed physical power-off. Any
`NSLU2_SHUTDOWN_FAILED` or `NSLU2_SHUTDOWN_ABORTED` is a failure. Record LEDs
and serial rather than inferring power state from a lost shell. Remove the
spare after verified shutdown. If you took a host pre-run image hash,
repeat that read-only measurement and require the same digest.

## Optional second-port run

After the first port passes, qualify the other connector on Unit A with the
same pinned pair and the same expendable key. Label the physical ports
`nearest the DC jack` and `farther from the DC jack`. Record any chassis
labels alongside those descriptions.

1. After Gate C proves power-off, remove the key. Start the second RAM boot
   with both ports empty and repeat Gate A, including the payload checksums.
2. Insert the same key into the other connector after the RAM root and
   attestation are verified. Repeat Gate B and Gate C. The current helper
   requires `sda` and `sda1`. If enumeration differs or the link resets,
   stop and capture the logs and mount state.
3. Save a separate record for each boot. Compare the physical port labels,
   resolved USB paths and negotiated USB speed. USB device numbers can change
   between boots.

| Physical port | Boot ID and log | USB path and devpath | USB speed | Block RO, unchanged write counters and clean unmount | Result |
| --- | --- | --- | --- | --- | --- |
| Nearest the DC jack | | | | | |
| Farther from the DC jack | | | | | |

A pass on each boot qualifies both physical connectors individually.
[Issue #46](https://github.com/fantuz/NSLU2-revival/issues/46) tracks switching
ports within one boot. That needs serial-based device rediscovery, a fresh
read-only guard and error reporting scoped to each insertion.

## Separate USB-free reboot check

Make another checksum-verified RAM boot with both USB ports empty.
After proving it is in RAM, issue `reboot`. Require
`NSLU2_SHUTDOWN_BEGIN: reboot`, `NSLU2_SHUTDOWN_SYNCED: reboot` and a fresh
OEM RedBoot banner. Keep USB disconnected through the firmware restart.
To qualify manual `halt` or `poweroff`, use separate USB-free boots and
capture the corresponding action and observed hardware result.

## Result record

Create one copy of the [combined hardware result template](combined-hardware-result-template.md)
for each RAM boot. In the private copy, record unit/MAC and USB port, artifact identity and both RedBoot checks,
boot ID and command line, DHCP and token outcomes, the three memory
snapshots and timed read, ordered USB markers and dmesg, old/new write
counters, both read-only flags, final mount table, button and reboot
results, and the locations of the redacted logs. This gate prepares the
later [guarded USB-root handoff](../docs/openwrt-switchroot-handoff.md).
Publish only the sanitized outcomes. Keep the device details and raw logs local.
