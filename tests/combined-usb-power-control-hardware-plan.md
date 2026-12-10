# Combined USB and power-control hardware validation

**Status:** planned. Keep the NSLU2 powered off until a green, audited artifact
has been published and the artifact table below has been completed.

The preceding run does not establish the block-device read-only state: the unit
was shut down before `blockdev --getro` could be recorded. No `poweroff` command
was attempted. Record that run as **inconclusive**, not as a pass or failure of
the hardened USB guard or the new power-control path.

## Artifact under test

Complete this table from the accepted CI artifact before touching hardware.
Never reuse sizes or checksums from an older build.

| Field | Accepted value |
| --- | --- |
| GitHub Actions `RUN_ID` | `48456912308` |
| Artifact ID and ZIP SHA-256 | `16359122671`; `7988ae13f121b81a3b5228fe0396760af0f3f241d279afe0e4a2d6c46b61667e` |
| Source commit | `34735eb96f79e39962c1d7e12aa40d530268de96` |
| Initramfs SHA-256 / POSIX checksum / byte count / hex length | `508de3521e87828c1f6b976f81deb2e79b950201fae0f64b046e8e545ed53801`; `3904251570 706500`; `706500`; `0x000ac7c4` |
| Kernel SHA-256 / POSIX checksum / byte count / hex length | `48e9490ca731720a8dbe1282dd10a01a15744e50fa5025376507ec4f872afc5c`; `4151045073 3141223`; `3141223`; `0x002fee67` |

The unpacked artifact must contain `manifest.json`, `manifest.txt`,
`posix-cksum.txt`, `sha256.txt`,
`nslu2-usb-inspection-initramfs.cpio`, and
`nslu2-usb-inspection-kernel.bin`. Verify both hash files locally. The manifest
must identify:

- the Cruzer serial `4C530599950804111501`, label `NSLU2ROOT`, and UUID
  `832aa223-f21c-49bc-aa9a-d960e51333be`;
- manual `halt`, `poweroff`, and `reboot` commands;
- front power button GPIO 5 and hardware power-off GPIO 8; and
- `rear_reset_button_touched: false`.

## Safety and setup

- Use only the expendable 8 GB Cruzer named above. Keep the original Debian
  key detached.
- Do not run any RedBoot `fis`, `fconfig`, `upgrade`, flash erase, or flash
  write command. This test loads only RAM through TFTP.
- Use the front Power button only when a step explicitly requests it. The rear
  Reset button is not a shutdown control.
- Capture serial output at 115200 8N1 with flow control **None**. Copy the
  artifact's two boot files into the TFTP root on `192.168.0.2`.

Catch and halt RedBoot, then insert the tested Cruzer. Load the cpio first and
the kernel last, substituting the exact hex lengths from the accepted
`manifest.txt`:

```text
load -r -b 0x01d00000 -h 192.168.0.2 nslu2-usb-inspection-initramfs.cpio
cksum -b 0x01d00000 -l <INITRAMFS_HEX_LENGTH>
load -r -b 0x01000000 -h 192.168.0.2 nslu2-usb-inspection-kernel.bin
cksum -b 0x01000000 -l <KERNEL_HEX_LENGTH>
```

Both RedBoot checksums and byte counts must exactly match `posix-cksum.txt`.
Stop without `exec` on any mismatch. Otherwise run:

```text
exec 0x01000000
```

## Gate A — boot, batched RAM tests, button listener, and network shell

Require these serial markers before pressing a button:

```text
NSLU2_BUTTOND_STARTED: pid=<number>
NSLU2_BUTTON_BACKEND: gpio-sysfs gpio=5
NSLU2_BUTTON_ARMED
NSLU2_NET_DHCP_OK: <leased-address>
NSLU2_NET_LISTENING: <leased-address>:2323
NSLU2_TEST_BEGIN: suite=ram version=1 boot_id=<uuid>
NSLU2_TEST_RESULT: suite=ram status=PASS passed=<number> failed=0 warned=<number>
NSLU2_TEST_COMPLETE: suite=ram
NSLU2_TEST_BOOT_STATUS: ram=pass log=/tmp/nslu2-ram-tests.log
```

`NSLU2_BUTTON_BACKEND: evdev` is also acceptable if a future kernel enables the
GPIO-key input driver. `NSLU2_BUTTON_UNAVAILABLE` is a failure. Log in through
port 2323 with the one-boot token printed on serial; never publish that token.

The RAM suite is passive and automatic. It checks mounted pseudo-filesystems,
device-tree identity, memory accounting, NPE firmware, factory MAC, Ethernet
state and address, listener/button processes, CRNG readiness, USB root hubs,
and records process, route, neighbour, socket, USB, RTC, and MTD metadata. A
failure must not close Telnet. After login, collect the complete report with:

```sh
cat /tmp/nslu2-ram-tests.log
```

## Gate B — guarded, block-read-only USB inspection

From the authenticated network shell run the manual disk suite. The explicit
argument acknowledges that the suite will set the selected expendable disk and
partition read-only at the block layer:

```sh
/sbin/nslu2-test disk --confirm-readonly
blockdev --getro /dev/sda
blockdev --getro /dev/sda1
grep -E '^/dev/sda(1)? | /mnt/usb ' /proc/mounts || echo NSLU2_USB_NOT_MOUNTED
```

The helper must emit these markers in order:

```text
NSLU2_USB_ENUM_OK
NSLU2_USB_ID_OK
NSLU2_USB_BLOCK_RO_OK
NSLU2_USB_MOUNT_RO_OK
NSLU2_USB_FILES_OK
NSLU2_USB_UNMOUNT_OK
NSLU2_USB_INSPECTION_COMPLETE
NSLU2_TEST_PASS: disk.guarded-helper
NSLU2_TEST_PASS: disk.block-readonly disk=1 partition=1
NSLU2_TEST_PASS: disk.clean-unmount
NSLU2_TEST_RESULT: suite=disk status=PASS failed=0
NSLU2_TEST_COMPLETE: suite=disk
```

Both `blockdev --getro` commands must print `1`, and the final mount check must
print `NSLU2_USB_NOT_MOUNTED`. Do not manually mount the filesystem. In the
serial kernel log, `write access unavailable, skipping orphan cleanup` is
acceptable; `orphan cleanup on readonly fs` after the new block-read-only
marker is a failure that must be investigated before another mount.

To repeat every userspace diagnostic in one authenticated command, use
`/sbin/nslu2-test all --confirm-readonly`. The combined mode runs RAM first and
refuses to start the disk suite if any mandatory RAM check fails.

## Gate C — front-button power-off

After Gate B passes and the shell is idle, briefly press and release the
**front Power button** once. Do not press Reset. Require:

```text
NSLU2_BUTTON_POWER_REQUEST
NSLU2_SHUTDOWN_BEGIN: poweroff
NSLU2_SHUTDOWN_SYNCED: poweroff
```

`NSLU2_SHUTDOWN_USB_UNMOUNTED` is required only if `/mnt/usb` was still mounted;
after a successful Gate B it normally is not. The unit should physically power
off through GPIO 8. Any `NSLU2_SHUTDOWN_FAILED` or `NSLU2_SHUTDOWN_ABORTED`
marker is a failure; leave the unit running and collect the full log rather
than pulling power immediately.

This first combined run proves the safety-critical path: inspected media is
unmounted, synced, and powered down by the front button.

## Follow-up command matrix

Each successful action ends the current RAM boot, so test the remaining BusyBox
commands in separate RAM/TFTP boots. Re-run the artifact checksum gate every
time; Gate B need not be repeated after it has passed once.

| Boot | Shell command | Required serial result | Hardware result |
| --- | --- | --- | --- |
| 2 | `halt` | `NSLU2_SHUTDOWN_BEGIN: halt`, then `NSLU2_SHUTDOWN_SYNCED: halt` | kernel halts; physical power may remain on |
| 3 | `reboot` | `NSLU2_SHUTDOWN_BEGIN: reboot`, then `NSLU2_SHUTDOWN_SYNCED: reboot` | OEM RedBoot starts again; RAM image is gone |
| 4 | `poweroff` | `NSLU2_SHUTDOWN_BEGIN: poweroff`, then `NSLU2_SHUTDOWN_SYNCED: poweroff` | unit physically powers off |

For every boot, fail the test if `/mnt/usb` remains mounted, cleanup reports an
error, the final syscall returns, or the kernel panics. After a `reboot`, halt
RedBoot before it starts the old flash/USB boot path.

## Result record

Record the unit MAC, physical USB port, CI `RUN_ID`, artifact ID, source commit,
all RedBoot load ranges and checksums, DHCP lease, serial log filename, ordered
USB markers, `blockdev` results, power markers, LED behavior, and final power
state. Mark each gate `PASS`, `FAIL`, or `INCONCLUSIVE`; never infer a pass from
network silence or from the unit merely appearing powered off.
